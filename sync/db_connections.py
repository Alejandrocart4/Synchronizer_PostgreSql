import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg2
import mysql.connector
from mysql.connector import Error as MariaDBError


def load_environment() -> None:
    """
    Carga las variables del archivo .env ubicado en la carpeta config.
    """
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent
    env_path = project_root / "config" / ".env"

    if not env_path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo .env en la ruta: {env_path}"
        )

    load_dotenv(dotenv_path=env_path)


def get_postgres_connection():
    """
    Retorna una conexión activa a PostgreSQL (MASTER).
    """
    load_environment()

    required_vars = [
        "PG_HOST",
        "PG_PORT",
        "PG_DATABASE",
        "PG_USER",
        "PG_PASSWORD",
    ]

    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        raise ValueError(
            f"Faltan variables de entorno para PostgreSQL: {', '.join(missing_vars)}"
        )

    try:
        connection = psycopg2.connect(
            host=os.getenv("PG_HOST"),
            port=int(os.getenv("PG_PORT")),
            database=os.getenv("PG_DATABASE"),
            user=os.getenv("PG_USER"),
            password=os.getenv("PG_PASSWORD"),
        )
        return connection
    except psycopg2.Error as exc:
        raise ConnectionError(
            f"No fue posible conectar a PostgreSQL: {exc}"
        ) from exc


def get_mariadb_connection():
    """
    Retorna una conexión activa a MariaDB (SLAVE).
    """
    load_environment()

    required_vars = [
        "MDB_HOST",
        "MDB_PORT",
        "MDB_DATABASE",
        "MDB_USER",
        "MDB_PASSWORD",
    ]

    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        raise ValueError(
            f"Faltan variables de entorno para MariaDB: {', '.join(missing_vars)}"
        )

    try:
        connection = mysql.connector.connect(
            host=os.getenv("MDB_HOST"),
            port=int(os.getenv("MDB_PORT")),
            database=os.getenv("MDB_DATABASE"),
            user=os.getenv("MDB_USER"),
            password=os.getenv("MDB_PASSWORD"),
        )
        return connection
    except MariaDBError as exc:
        raise ConnectionError(
            f"No fue posible conectar a MariaDB: {exc}"
        ) from exc


def test_connections() -> None:
    """
    Prueba ambas conexiones e imprime el resultado.
    """
    postgres_conn = None
    mariadb_conn = None

    try:
        postgres_conn = get_postgres_connection()
        print("Conexión a PostgreSQL establecida correctamente.")

        mariadb_conn = get_mariadb_connection()
        print("Conexión a MariaDB establecida correctamente.")

    finally:
        if postgres_conn is not None and not postgres_conn.closed:
            postgres_conn.close()
            print("Conexión a PostgreSQL cerrada.")

        if mariadb_conn is not None and mariadb_conn.is_connected():
            mariadb_conn.close()
            print("Conexión a MariaDB cerrada.")


if __name__ == "__main__":
    test_connections()