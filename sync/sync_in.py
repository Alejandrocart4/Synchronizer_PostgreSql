import json
from pathlib import Path
from typing import Any

from db_connections import get_postgres_connection, get_mariadb_connection


def load_mapping() -> dict:
    """
    Carga el archivo mapping.json desde la carpeta config.
    """
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent
    mapping_path = project_root / "config" / "mapping.json"

    if not mapping_path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo mapping.json en la ruta: {mapping_path}"
        )

    with open(mapping_path, "r", encoding="utf-8") as file:
        return json.load(file)


def get_table_columns_postgres(pg_cursor, schema: str, table_name: str) -> list[str]:
    """
    Obtiene la lista de columnas de una tabla en PostgreSQL.
    """
    query = """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
        ORDER BY ordinal_position
    """
    pg_cursor.execute(query, (schema, table_name))
    return [row[0] for row in pg_cursor.fetchall()]


def get_table_columns_mariadb(maria_cursor, table_name: str) -> list[str]:
    """
    Obtiene la lista de columnas de una tabla en MariaDB.
    """
    query = """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name = %s
        ORDER BY ordinal_position
    """
    maria_cursor.execute(query, (table_name,))
    return [row[0] for row in maria_cursor.fetchall()]


def get_common_columns(
    pg_cursor,
    maria_cursor,
    schema: str,
    master_table: str,
    slave_table: str
) -> list[str]:
    """
    Obtiene solo las columnas comunes entre PostgreSQL y MariaDB.
    Así se evitan errores por columnas que existen solo en el MASTER,
    como fulltext en film.
    """
    postgres_columns = get_table_columns_postgres(pg_cursor, schema, master_table)
    mariadb_columns = get_table_columns_mariadb(maria_cursor, slave_table)

    common_columns = [column for column in postgres_columns if column in mariadb_columns]

    if not common_columns:
        raise ValueError(
            f"No hay columnas comunes entre {schema}.{master_table} y {slave_table}"
        )

    ignored_columns = [column for column in postgres_columns if column not in mariadb_columns]
    if ignored_columns:
        print(
            f"[WARN] Columnas ignoradas en {master_table} porque no existen en MariaDB: "
            f"{', '.join(ignored_columns)}"
        )

    return common_columns


def fetch_table_data(pg_cursor, schema: str, table_name: str, columns: list[str]) -> list[tuple]:
    """
    Obtiene todos los registros de una tabla del MASTER usando solo las columnas indicadas.
    """
    columns_sql = ", ".join(columns)
    query = f"SELECT {columns_sql} FROM {schema}.{table_name}"
    pg_cursor.execute(query)
    return pg_cursor.fetchall()


def build_upsert_query_mariadb(table_name: str, columns: list[str]) -> str:
    """
    Construye un INSERT ... ON DUPLICATE KEY UPDATE para MariaDB.
    """
    columns_sql = ", ".join(f"`{column}`" for column in columns)
    placeholders_sql = ", ".join(["%s"] * len(columns))

    update_columns = ", ".join(
        [f"`{column}` = VALUES(`{column}`)" for column in columns]
    )

    query = f"""
        INSERT INTO `{table_name}` ({columns_sql})
        VALUES ({placeholders_sql})
        ON DUPLICATE KEY UPDATE
        {update_columns}
    """
    return query


def normalize_value(value: Any):
    """
    Convierte valores de PostgreSQL a formatos compatibles con MariaDB.
    """
    if isinstance(value, memoryview):
        return value.tobytes()

    if isinstance(value, list):
        return ", ".join(str(item) for item in value)

    return value


def sync_table_in(
    pg_cursor,
    maria_cursor,
    maria_connection,
    schema: str,
    master_table: str,
    slave_table: str
) -> int:
    """
    Sincroniza una sola tabla desde PostgreSQL hacia MariaDB.
    Retorna la cantidad de registros procesados.
    """
    common_columns = get_common_columns(
        pg_cursor,
        maria_cursor,
        schema,
        master_table,
        slave_table
    )

    rows = fetch_table_data(pg_cursor, schema, master_table, common_columns)

    if not rows:
        print(f"[INFO] La tabla {master_table} no tiene registros para sincronizar.")
        return 0

    upsert_query = build_upsert_query_mariadb(slave_table, common_columns)

    for row in rows:
        processed_row = tuple(normalize_value(value) for value in row)
        maria_cursor.execute(upsert_query, processed_row)

    maria_connection.commit()
    print(
        f"[OK] Tabla sincronizada: {master_table} -> {slave_table} | "
        f"Columnas: {len(common_columns)} | Registros: {len(rows)}"
    )
    return len(rows)


def sync_in() -> None:
    """
    Ejecuta la sincronización IN completa desde PostgreSQL (MASTER)
    hacia MariaDB (SLAVE).
    """
    mapping = load_mapping()
    schema = mapping["master"].get("schema", "public")
    tables_in = mapping.get("tables_in", [])

    postgres_conn = None
    mariadb_conn = None

    try:
        postgres_conn = get_postgres_connection()
        mariadb_conn = get_mariadb_connection()

        pg_cursor = postgres_conn.cursor()
        maria_cursor = mariadb_conn.cursor()

        total_tables = 0
        total_rows = 0

        for table_map in tables_in:
            master_table = table_map["master_table"]
            slave_table = table_map["slave_table"]

            print(f"[SYNC-IN] Iniciando sincronización de {master_table} ...")
            rows_count = sync_table_in(
                pg_cursor,
                maria_cursor,
                mariadb_conn,
                schema,
                master_table,
                slave_table
            )
            total_tables += 1
            total_rows += rows_count

        print("\nResumen Sync-IN")
        print(f"Tablas procesadas: {total_tables}")
        print(f"Total de registros sincronizados: {total_rows}")

    except Exception as exc:
        if mariadb_conn is not None:
            mariadb_conn.rollback()
        print(f"[ERROR] Falló la sincronización IN: {exc}")
        raise

    finally:
        if postgres_conn is not None and not postgres_conn.closed:
            postgres_conn.close()

        if mariadb_conn is not None and mariadb_conn.is_connected():
            mariadb_conn.close()


if __name__ == "__main__":
    sync_in()