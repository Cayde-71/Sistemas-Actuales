import json
import os
import socket
import sys

SERVIDORES = {
	"servidor1": ("servidor1", 5080),
	"servidor2": ("servidor2", 5081),
	"servidor3": ("servidor3", 5082),
	"servidor4": ("servidor4", 5083),
	"servidor5": ("servidor5", 5084),
}


def obtener_lider(host, puerto):
	with socket.create_connection((host, puerto), timeout=2) as conexion:
		conexion.sendall(b"GET_LIDER\n")
		respuesta = conexion.makefile("r", encoding="utf-8").readline().strip()

	if not respuesta.startswith("LIDER:"):
		raise RuntimeError(f"Respuesta inesperada del servidor: {respuesta!r}")
	lider = respuesta.split(":", 1)[1]
	if lider == "NONE":
		raise RuntimeError("El clúster todavía no tiene un líder.")

	destinos = dict(SERVIDORES)
	if os.environ.get("SERVER_HOSTS"):
		destinos.update(json.loads(os.environ["SERVER_HOSTS"]))
	return destinos.get(lider, (lider, puerto))


def proxy(servidor_inicial, puerto_inicial):
	print("Escribe operaciones en formato \"<operacion> <arg1> <arg2>\". Pulsa Ctrl+D para salir.", file=sys.stderr)
	for operacion in sys.stdin:
		operacion = operacion.strip()
		if not operacion:
			continue

		try:
			lider_host, lider_puerto = obtener_lider(servidor_inicial, puerto_inicial)
			with socket.create_connection((lider_host, lider_puerto), timeout=2) as conexion:
				conexion.sendall(f"{operacion}\n".encode("utf-8"))
				conexion.shutdown(socket.SHUT_WR)
				respuesta = b""
				while True:
					datos = conexion.recv(4096)
					if not datos:
						break
					respuesta += datos
			print(respuesta.decode("utf-8").strip())
		except (OSError, ValueError, RuntimeError) as error:
			print(f"Error: {error}", file=sys.stderr)


def main():
	if len(sys.argv) != 3:
		print(f"Uso: {sys.argv[0]} <servidor_inicial> <puerto>", file=sys.stderr)
		return 2
	try:
		servidor_inicial = sys.argv[1]
		puerto_inicial = int(sys.argv[2])
		proxy(servidor_inicial, puerto_inicial)
	except ValueError as error:
		print(f"Error: {error}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
