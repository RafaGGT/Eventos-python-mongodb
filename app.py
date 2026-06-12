from pymongo import MongoClient, ASCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError, ConnectionFailure

from pathlib import Path
from typing import Dict, Any
import json

import re

# ---------------------------------- Conexión a MongoDB y configuración de la base de datos -----------------------------------

MONGO_URI = "mongodb://localhost:27017/"
DB_NAME = "gestor_db"
COL_EVENTOS = "eventos"
COL_INVITADOS = "invitados"

def conectar_mongodb(uri: str = MONGO_URI, db_name: str = DB_NAME) -> Database:
    try:
        cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
        cliente.admin.command('ping')
        return cliente[db_name]
    except ConnectionFailure as e:
        raise RuntimeError(f"Error al conectar a MongoDB {e}") from e

def cargar_json(ruta: str) -> list[Dict[str, Any]]:
    archivo = Path(ruta)
    if not archivo.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {ruta}")
    with archivo.open("r", encoding="utf-8") as f:
        datos = json.load(f)
    if not isinstance(datos, list):
        raise ValueError(f"El archivo JSON debe contener una lista de objetos: {ruta}")
    return datos

def inicializar_db(db: Database):
    try:
        eventos = cargar_json("eventos.json")
        invitados = cargar_json("invitados.json")
        db[COL_EVENTOS].delete_many({})
        db[COL_INVITADOS].delete_many({})
        db[COL_EVENTOS].insert_many(eventos)
        db[COL_INVITADOS].insert_many(invitados)
        print("Base de datos inicializada con éxito.")
    except PyMongoError as e:
        print(f"Error al inicializar la base de datos: {e}")
        raise

# ---------------------------------- Funciones para mostrar y filtrar eventos e invitados ----------------------------------
def listar_eventos(db: Database):
    try:
        eventos = list(db[COL_EVENTOS].find().sort("fecha", ASCENDING))
    except PyMongoError as e:
        print(f"Error al consultar eventos: {e}")
        return

    if not eventos:
        print("No hay eventos disponibles.")
        return
    print("\n--------------------------------- Eventos disponibles ---------------------------------")
    for evento in eventos:
        fecha = evento["fecha"].replace("T", " - Hora: ").replace("Z", "")
        print(f"Nombre: {evento['nombre']} - Codigo: {evento['codigo']} - Fecha: {fecha}")
        print(f"Lugar: {evento['lugar']} - Categoria: {evento['categoria']}")
        print("")

def filtrar_eventos(db: Database):
    while True:
        print("\n--------------------------------- Filtrar eventos ---------------------------------")
        print("1. Eventos por fecha")
        print("2. Eventos por categoría")
        print("3. Eventos por lugar")
        print("\n0. Volver al menú principal")
        opcion = input("Selecciona una opción: ")
        busqueda = {}
        if opcion == "1":
            fecha = input("Ingresa la fecha (YYYY-MM-DD): ")
            fecha_segura = re.escape(fecha)                          
            busqueda["fecha"] = {"$regex": f"^{fecha_segura}T"}     
            break
        elif opcion == "2":
            categoria = input("Ingresa la categoría (Conferencia, Taller, Seminario): ")
            busqueda["categoria"] = categoria
            break
        elif opcion == "3":
            lugar = input("Ingresa el lugar: ")
            busqueda["lugar"] = lugar
            break
        elif opcion == "0":
            return
        else:
            print("Opción no válida. Por favor, intenta de nuevo.")
    try:
        eventos = list(db[COL_EVENTOS].find(busqueda))
    except PyMongoError as e:
        print(f"Error al filtrar eventos: {e}")
        return
    if not eventos:
        print("Evento no encontrado.")
        return
    print("\n--------------------------------- Eventos ---------------------------------")
    for evento in eventos:
        fecha = evento["fecha"].replace("T", " - Hora: ").replace("Z", "")
        print(f"Nombre: {evento['nombre']} - Codigo: {evento['codigo']} - Fecha: {fecha}")
        print(f"Lugar: {evento['lugar']} - Categoria: {evento['categoria']}")
        print("")

def filtrar_invitados(db: Database):
    while True:
        print("\n--------------------------------- Filtrar invitados ---------------------------------")
        print("1. Invitados por nombre (case-insensitive)")
        print("2. Invitados por dominio de correo")
        print("\n0. Volver al menú principal")
        opcion = input("Selecciona una opción: ")
        busqueda = {}
        if opcion == "1":
            nombre = input("Ingresa el nombre del invitado: ")
            nombre_seguro = re.escape(nombre)
            busqueda["nombre"] = {"$regex": nombre_seguro, "$options": "i"}
            break
        elif opcion == "2":
            dominio = input("Ingresa dominio sin arroba (ej: empresa.cl): ")
            dominio_seguro = re.escape(dominio)                       
            busqueda["correo"] = {"$regex": f"@{dominio_seguro}$"}    
            break
        elif opcion == "0":
            return
        else:
            print("Opción no válida. Por favor, intenta de nuevo.")
    try:
        invitados = list(db[COL_INVITADOS].find(busqueda))
    except PyMongoError as e:
        print(f"Error al filtrar invitados: {e}")
        return
    if not invitados:
        print("Invitado no encontrado.")
        return
    print("\n--------------------------------- Invitados ---------------------------------")
    for invitado in invitados:
        print(f"Nombre: {invitado['nombre']} - Rut: {invitado['rut']} - Correo: {invitado['correo']} - Empresa: {invitado['empresa']}")
        print("")

def verificar_acceso(db: Database):
    rut = input("Ingresa el RUT del invitado: ")
    if not re.fullmatch(r"\d{2}\.\d{3}\.\d{3}-[\dkK]", rut):
        print("RUT inválido. Formato esperado: 12.345.678-9")
        return
    pipeline = [
            { "$unwind": "$invitados" },
            { "$match": { "invitados.rut": rut } },
            { "$project": {
                "nombre": 1, "fecha": 1, "lugar": 1,
                "estado_invitado": "$invitados.estado"
            }}
        ]
    try:
        eventos = list(db[COL_EVENTOS].aggregate(pipeline))
    except PyMongoError as e:
        print(f"Error al verificar acceso: {e}")
        return

    if not eventos:
        print(f"El invitado {rut} no está asignado a ningún evento.")
        return

    print(f"\nEventos del invitado {rut}:")
    for evento in eventos:
        fecha = evento["fecha"].replace("T", " ").replace("Z", "")
        print(f"- {evento['nombre']} | {fecha} | {evento['lugar']} | Estado: {evento['estado_invitado']}")

def top3_eventos(db: Database):
    pipeline = [
        # Separamos en arrays los invitados para contar cada uno por separado
        { "$unwind": "$invitados" },
        # Filtramos solo los invitados confirmados
        { "$match": { "invitados.estado": "confirmado" } },
        # Agrupamos por código de evento y contamos los confirmados
        { "$group": { 
            "_id": "$codigo", 
            "nombre": { "$first": "$nombre" }, 
            "confirmados": { "$sum": 1 } 
        }},
        # Ordenamos de mayor a menor por cantidad de confirmados
        { "$sort": { "confirmados": -1 } },
        { "$limit": 3 }
    ]

    try:
        resultados = list(db[COL_EVENTOS].aggregate(pipeline))
    except PyMongoError as e:
        print(f"Error al obtener top 3: {e}")
        return

    if not resultados:
        print("No hay eventos con invitados confirmados.")
        return

    print("\n--- Top 3 Eventos con más confirmados ---")
    for i, evento in enumerate(resultados, start=1):
        print(f"{i}. {evento['nombre']} ({evento['_id']}) - {evento['confirmados']} confirmados")

def validar_acceso(db: Database):
    rut = input("Ingresa el RUT del invitado: ")
    if not re.fullmatch(r"\d{2}\.\d{3}\.\d{3}-[\dkK]", rut):
        print("RUT inválido. Formato esperado: 12.345.678-9")
        return

    codigo_evento = input("Ingresa el código del evento: ")
    if not re.fullmatch(r"[A-Z0-9\-]{3,20}", codigo_evento):
        print("Código de evento inválido.")
        return

    pipeline = [
        { "$match": { "invitados.rut": rut, "codigo": codigo_evento } },
        { "$lookup": {
            "from": COL_INVITADOS,
            "localField": "invitados.rut",
            "foreignField": "rut",
            "as": "detalle_invitado"
        }},
        { "$unwind": "$detalle_invitado" },
        { "$match": { "detalle_invitado.rut": rut } }
    ]

    try:
        resultados = list(db[COL_EVENTOS].aggregate(pipeline))
    except PyMongoError as e:
        print(f"Error al validar acceso: {e}")
        return

    print("\n---------- Estado del invitado para el evento ----------")
    if not resultados:
        print(f"El invitado con RUT {rut} no tiene acceso al evento {codigo_evento}.")
        return
    print(f"El invitado {resultados[0]['detalle_invitado']['nombre']} (RUT: {rut}) se encuentra en estado {resultados[0]['detalle_invitado']['estado']} para el evento.")

# ----------------------------------------------- Menu principal del programa -----------------------------------------------

def menu():
    try:
        conexion = conectar_mongodb()
        inicializar_db(conexion)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(f"Error: {e}")
        return
    while True:
        print("\n================================================")
        print("   GESTOR DE EVENTOS E INVITADOS — MongoDB")
        print("================================================")
        print("1. Mostrar eventos")
        print("2. Filtrar por eventos")
        print("3. Filtrar por invitados")
        print("4. Verificar asignacion de invitados a eventos")
        print("5. Ver Top 3 eventos con más confirmados")
        print("6. Validar acceso de un invitado a un evento ($lookup)")

        print("\n0. Salir")
        print("------------------------------------------------")
        opcion = input("Selecciona una opción: ")
        if opcion == "1":
            listar_eventos(conexion)
        elif opcion == "2":
            filtrar_eventos(conexion)
        elif opcion == "3":
            filtrar_invitados(conexion)
        elif opcion == "4":
            verificar_acceso(conexion)
        elif opcion == "5":
            top3_eventos(conexion)
        elif opcion == "6":
            validar_acceso(conexion)
        elif opcion == "0":
            print("Saliendo del programa. ¡Hasta luego!")
            break
        else:
            print("Opción no válida. Por favor, intenta de nuevo.")

if __name__ == "__main__":
    menu()