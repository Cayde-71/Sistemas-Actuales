import socketserver
from datetime import datetime

import time
import random as rnd
import threading

#Semantica:

#sumar: + a b
#restar: - a b
#multiplicar: * a b
#dividir: / a b
#Potencia: ^ a b
#Media: m a b

conexiones = 0 #Contador de conexiones activas

class calculadora(socketserver.StreamRequestHandler):

    def handle(self):
        mensaje = self.rfile.readline().decode("utf-8").strip()
        if mensaje == "GET_LIDER":
            lider = self.server.get_lider()
            response = f"LIDER:{lider or 'NONE'}\n"
            self.wfile.write(response.encode("utf-8"))
            return

        # En caso de ser el lider, se enviara la petición a otro servidor
        if mensaje.startswith("PROPUESTA:"):
            candidato = mensaje.split(":", 1)[1]
            lider_actual = self.server.lider
            lider_vigente = (
                lider_actual == self.server.id
                or (
                    lider_actual is not None
                    and time.monotonic() - self.server.last_heartbeat <= self.server.timeout
                )
            )
            if lider_vigente:
                response = f"RECHAZADO:{lider_actual}\n"
            else:
                # La propuesta también inicia la ventana de espera del nuevo líder.
                self.server.lider = candidato
                self.server.last_heartbeat = time.monotonic()
                response = f"ACEPTADO:{candidato}\n"
            self.wfile.write(response.encode("utf-8"))
            return
        elif mensaje.startswith("HEARTBEAT"):
            lider_recibido = mensaje.split(":", 1)[1]
            lider_actual = self.server.lider
            lider_vigente = (
                lider_actual == self.server.id
                or (
                    lider_actual is not None
                    and time.monotonic() - self.server.last_heartbeat <= self.server.timeout
                )
            )
            if lider_actual != lider_recibido and lider_vigente:
                response = f"RECHAZADO:{lider_actual}\n"
                self.wfile.write(response.encode("utf-8"))
                return

            self.server.lider = lider_recibido
            self.server.last_heartbeat = time.monotonic()
            self.server.mi_heartbeat.cancel()  # Cancelar el temporizador de timeout que marca que el lider no responde
            self.server.mi_heartbeat = threading.Timer(self.server.timeout+rnd.randrange(self.server.heartbeat_interval), self.server.ask)
            self.server.mi_heartbeat.start()  # Reiniciar el temporizador
            return
        elif mensaje.startswith("RECHAZADO:"):
            self.server.lider = mensaje.split(":")[1]
            expiration_timer = getattr(self.server, "mi_expiration_timer", None)
            if expiration_timer is not None:
                expiration_timer.cancel()
            # Iniciar el temporizador de timeout que marca que el lider no responde
            self.server.mi_heartbeat.cancel()  # Cancelar el temporizador de timeout que marca que el lider no responde
            self.server.mi_heartbeat = threading.Timer(self.server.timeout+rnd.randrange(self.server.heartbeat_interval), self.server.ask)
            self.server.mi_heartbeat.start()  # Reiniciar el temporizador
            return

        if self.server.lider == self.server.id:
            resultado = self.server.repartir_peticion(mensaje)
            self.wfile.write(resultado.encode("utf-8"))
        else:
            self.server.add_connection()  # Incrementar el contador de conexiones activas
            try:
                if not mensaje:
                    return

                solicitude = self.parser(mensaje)
                if len(solicitude) != 3:
                    print(datetime.now(), "[Error] Numero incorrecto de argumentos: ", mensaje)
                    self.wfile.write(b"Error: Numero incorrecto de argumentos")
                    return

                response = str(self.calcular(solicitude))
                print(datetime.now(), '[Info] Operacion Completada.', mensaje, '-->', response)
                self.wfile.write(response.encode("utf-8"))
            except ConnectionResetError:
                print(datetime.now(), "[Error] Conexion cerrada por el cliente.")
            finally:
                self.server.remove_connection() 

    def parser(self, mensaje:str):
        return mensaje.split()

    def calcular(self, op):
        match op[0]:
            case '+':
                return self.sumar(int(op[1]),int(op[2]))
            case '-':
                return self.restar(int(op[1]),int(op[2]))
            case '*':
                return self.multiplicar(int(op[1]),int(op[2]))
            case '/':
                return self.dividir(int(op[1]),int(op[2]))
            case '^':
                return self.potencia(int(op[1]),int(op[2]))
            case 'm':
                return self.media(int(op[1]),int(op[2]))
            case _:
                return "Error: Operacion no soportada"

    def sumar(self, a:int,b:int):
        return a+b

    def restar(self, a:int,b:int ):
        return a-b

    def multiplicar(self, a:int,b:int):
        return a*b

    def dividir(self, a:int,b:int):
        if b == 0:
            return "Error: Division por cero"
        return a/b

    def potencia(self, a:int,b:int):
        return a**b

    def media(self, a:int,b:int):
        return (a+b)/2