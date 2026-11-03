import os
import socket
import socketserver
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import random as rnd

import calculadora
import time

class MiServidor(socketserver.ThreadingTCPServer):

    heartbeat_interval = 5  # Intervalo de latido en segundos
    timeout = 15  # Tiempo de espera para recibir un latido en segundos
    puertos = [5080, 5081, 5082, 5083, 5084]  # Lista de puertos para los servidores
    servicios = {
        5080: "servidor1",
        5081: "servidor2",
        5082: "servidor3",
        5083: "servidor4",
        5084: "servidor5",
    }
    expiration_time = 30  # Tiempo de expiración para el liderazgo en segundos

    def __init__(self, server_address, RequestHandlerClass):
        super().__init__(server_address, RequestHandlerClass)
        self.puerto = server_address[1]  # Guardar el puerto del servidor
        self.id = os.environ.get("SERVER_ID", socket.gethostname())
        self.lider = None
        self.active_connections = 0
        self.last_heartbeat = 0.0
        self.lock = threading.Lock()
        self.calculadora = calculadora.calculadora
        self.mi_heartbeat = threading.Timer(self.heartbeat_interval+rnd.randrange(self.heartbeat_interval), self.ask)
        self.mi_heartbeat.start()

    def ask(self):
        if self.lider is None:
            self.lider = self.propuesta()
        elif self.lider != self.id and time.monotonic() - self.last_heartbeat > self.timeout:
            print(datetime.now(), f"[Info] Lider {self.lider} no responde. Iniciando propuesta de liderazgo.")
            self.lider = self.propuesta()

        if self.lider == self.id:
            self.last_heartbeat = time.monotonic()
            self.mi_heartbeat.cancel()
            self.mi_heartbeat = threading.Timer(self.heartbeat_interval+rnd.randrange(self.heartbeat_interval), self.enviar_heartbeat)
            self.mi_heartbeat.start()  # Reiniciar el temporizador para el próximo latido

            self.mi_expiration_timer = threading.Timer(self.expiration_time, self.dormir)
            self.mi_expiration_timer.start()  # Iniciar el temporizador de expiración
        else: 
            # Si no es el lider, inicia un temporizador para lanzar una propuesta si el lider no responde
            self.mi_heartbeat.cancel()
            self.mi_heartbeat = threading.Timer(self.timeout+rnd.randrange(self.heartbeat_interval), self.ask)
            self.mi_heartbeat.start()  # Reiniciar el temporizador para el próximo latido

    #Solo un servidor que se considere lider puede enviar heartbeats a los demás servidores.
    def enviar_heartbeat(self):
        if self.lider != self.id:
            return

        puertos_destino = [puerto for puerto in self.puertos if puerto != self.puerto]
        for puerto in puertos_destino:
            try:
                with socket.create_connection((self.servicios[puerto], puerto), timeout=2) as sock:
                    sock.sendall(f"HEARTBEAT:{self.id}\n".encode("utf-8"))
            except OSError as exc:
                print(datetime.now(), f"[Error] No se pudo enviar el heartbeat al puerto {puerto}: {exc}")
                
        self.mi_heartbeat = threading.Timer(self.heartbeat_interval+rnd.randrange(self.heartbeat_interval), self.enviar_heartbeat)
        self.mi_heartbeat.start()  # Reiniciar el temporizador para el próximo latido

    def propuesta(self):
        # Propuesta de liderazgo
        print(datetime.now(), f"[Info] Propuesta de liderazgo desde {self.id}")
        puertos_destino = [puerto for puerto in self.puertos if puerto != self.puerto]
        votos_aceptados = 1  # Contar el voto propio
        lider_rechazante = None

        with ThreadPoolExecutor(max_workers=len(puertos_destino)) as executor:
            tareas = {
                executor.submit(self._enviar_propuesta, puerto): puerto
                for puerto in puertos_destino
            }

            for tarea in as_completed(tareas):
                puerto, response = tarea.result()
                if response is None:
                    continue
                if response.startswith("ACEPTADO"):
                    print(datetime.now(), f"[Info] Liderazgo aceptado por {puerto}")
                    votos_aceptados += 1
                elif response.startswith("RECHAZADO"):
                    print(datetime.now(), f"[Info] Liderazgo rechazado por {puerto}")
                    partes = response.split(":", 1)
                    lider_rechazante = partes[1]

        # Ponemos 4 votos como mínimo porque habra un servidor que no respondera
        if votos_aceptados >= 4:
            return self.id
        if lider_rechazante is not None:
            return lider_rechazante
        else:
            return None

    def dormir(self):
        self.mi_heartbeat.cancel()
        if self.lider == self.id:
            self.lider = None
            self.last_heartbeat = 0.0
        # Dejar tiempo a los seguidores para elegir un nuevo líder antes de volver a participar.
        self.mi_heartbeat = threading.Timer(2*self.timeout, self.ask)
        self.mi_heartbeat.start()  # Reiniciar el temporizador para el próximo latido

    def _enviar_propuesta(self, puerto):
        try:
            with socket.create_connection((self.servicios[puerto], puerto), timeout=2) as sock:
                sock.sendall(f"PROPUESTA:{self.id}\n".encode("utf-8"))
                response = sock.makefile("r", encoding="utf-8").readline().strip()
                return puerto, response
        except OSError as exc:
            print(datetime.now(), f"[Error] No se pudo conectar al puerto {puerto}: {exc}")
            return puerto, None

    def repartir_peticion(self, mensaje):
        puertos_destino = [puerto for puerto in self.puertos if puerto != self.puerto]
        intentos = 0
        # Escogemos un servidor aleatoriamente. Existe la posibilidad de escoger todas las veces al mismo aunque es improbable
        while intentos < len(puertos_destino):
            eleccion = rnd.randrange(len(puertos_destino))
            puerto = puertos_destino[eleccion]
            try:
                with socket.create_connection((self.servicios[puerto], puerto), timeout=2) as sock:
                    sock.sendall(f"{mensaje}\n".encode("utf-8"))
                    return sock.makefile("r", encoding="utf-8").readline().strip()
            except OSError as exc:
                print(datetime.now(), f"[Error] No se pudo enviar la petición al puerto {puerto}: {exc}")
                intentos += 1
        
        print(datetime.now(), f"[Error] Ningún servidor respondió a la petición.")
        return "No se pudo procesar la petición."

    def add_connection(self):
        with self.lock:
            self.active_connections += 1
            print(datetime.now(), f"[Info] Conexiones activas: {self.active_connections}")

    def remove_connection(self):
        with self.lock:
            self.active_connections -= 1
            print(datetime.now(), f"[Info] Conexiones activas: {self.active_connections}")

    def get_lider(self):
        return self.lider

# nc localhost 5080
# nc -v localhost 5080


if __name__ == "__main__":
    puerto = int(os.environ.get("SERVER_PORT", "5080"))
    nombre = os.environ.get("SERVER_ID", socket.gethostname())
    with MiServidor(("0.0.0.0", puerto), calculadora.calculadora) as servidor:
        print(
            datetime.now(),
            f"[Info] Iniciando servidor {nombre} en 0.0.0.0:{puerto}",
            flush=True,
        )
        servidor.serve_forever()