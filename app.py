from pymongo import MongoClient, ASCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError, ConnectionFailure

from pathlib import Path
from typing import Dict, Any
import json

# Conexión a MongoDB y configuración de la base de datos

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
    eventos = cargar_json("eventos.json")
    invitados = cargar_json("invitados.json")
    db[COL_EVENTOS].delete_many({})
    db[COL_INVITADOS].delete_many({})
    db[COL_EVENTOS].insert_many(eventos)
    db[COL_INVITADOS].insert_many(invitados)
    print("Base de datos inicializada con éxito.")

# Funciones para mostrar y filtrar eventos e invitados
def listar_eventos(db: Database):
    eventos = list(db[COL_EVENTOS].find().sort("fecha", ASCENDING))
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
            busqueda["fecha"] = {"$regex": f"^{fecha}T"}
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
    eventos = list(db[COL_EVENTOS].find(busqueda))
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
            busqueda["nombre"] = {"$regex": f"{nombre}", "$options": "i"}
            break
        elif opcion == "2":
            dominio = input("Ingresa dominio sin arroba (ej: empresa.cl): ")
            busqueda["correo"] = {"$regex": f"@{dominio}$"}
            break
        elif opcion == "0":
            return
        else:
            print("Opción no válida. Por favor, intenta de nuevo.")
    invitados = list(db[COL_INVITADOS].find(busqueda))
    if not invitados:
        print("Invitado no encontrado.")
        return
    print("\n--------------------------------- Invitados ---------------------------------")
    for invitado in invitados:
        print(f"Nombre: {invitado['nombre']} - Rut: {invitado['rut']} - Correo: {invitado['correo']} - Empresa: {invitado['empresa']}")
        print("")

def verificar_acceso(db: Database):
    rut = input("Ingresa el RUT del invitado: ")
    
    eventos = list(db[COL_EVENTOS].find({
        "invitados.rut": rut,
        "invitados.estado": "confirmado"
    }))
    
    if not eventos:
        print(f"El invitado {rut} no está asignado o no está confirmado en ningún evento.")
        return
    
    print(f"\nEl invitado {rut} está confirmado en los siguientes eventos:")
    for evento in eventos:
        fecha = evento["fecha"].replace("T", " ").replace("Z", "")
        print(f"- {evento['nombre']} | {fecha} | {evento['lugar']}")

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

    resultados = list(db[COL_EVENTOS].aggregate(pipeline))

    if not resultados:
        print("No hay eventos con invitados confirmados.")
        return

    print("\n--- Top 3 Eventos con más confirmados ---")
    for i, evento in enumerate(resultados, start=1):
        print(f"{i}. {evento['nombre']} ({evento['_id']}) - {evento['confirmados']} confirmados")

def validar_acceso(db: Database):
    rut = input("Ingresa el RUT del invitado: ")

    pipeline = [
        { "$match": { "invitados.rut": rut } },
        { "$lookup": {
            "from": COL_INVITADOS,
            "localField": "invitados.rut",
            "foreignField": "rut",
            "as": "detalle_invitado"
        }},
        { "$unwind": "$detalle_invitado" },
        { "$match": { "detalle_invitado.rut": rut } }
    ]

    resultados = list(db[COL_EVENTOS].aggregate(pipeline))

    if not resultados:
        print(f"El invitado con RUT {rut} no tiene acceso a ningún evento.")
        return

    print(f"\n--- Acceso validado para {resultados[0]['detalle_invitado']['nombre']} ---")
    for r in resultados:
        fecha = r["fecha"].replace("T", " ").replace("Z", "")
        estado = next(i["estado"] for i in r["invitados"] if i["rut"] == rut)
        print(f"- {r['nombre']} | {fecha} | {r['lugar']} | Estado: {estado}")

# Menu principal del programa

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