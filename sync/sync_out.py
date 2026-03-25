import json
from pathlib import Path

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


def fetch_pending_logs(maria_cursor, log_table: str) -> list[tuple]:
    """
    Obtiene los registros pendientes de sincronización desde la tabla log.
    """
    query = f"""
        SELECT log_id, operation_type, payload
        FROM {log_table}
        WHERE synced = 0
        ORDER BY log_id
    """
    maria_cursor.execute(query)
    return maria_cursor.fetchall()


def build_insert_query_postgres(table_name: str, columns: list[str]) -> str:
    """
    Construye un INSERT para PostgreSQL.
    """
    columns_sql = ", ".join(columns)
    placeholders_sql = ", ".join(["%s"] * len(columns))

    query = f"""
        INSERT INTO public.{table_name} ({columns_sql})
        VALUES ({placeholders_sql})
    """
    return query


def build_update_query_postgres(table_name: str, columns: list[str], primary_keys: list[str]) -> str:
    """
    Construye un UPDATE para PostgreSQL usando las llaves primarias.
    """
    set_columns = [column for column in columns if column not in primary_keys]

    set_clause = ", ".join([f"{column} = %s" for column in set_columns])
    where_clause = " AND ".join([f"{pk} = %s" for pk in primary_keys])

    query = f"""
        UPDATE public.{table_name}
        SET {set_clause}
        WHERE {where_clause}
    """
    return query


def build_delete_query_postgres(table_name: str, primary_keys: list[str]) -> str:
    """
    Construye un DELETE para PostgreSQL usando las llaves primarias.
    """
    where_clause = " AND ".join([f"{pk} = %s" for pk in primary_keys])

    query = f"""
        DELETE FROM public.{table_name}
        WHERE {where_clause}
    """
    return query


def record_exists_postgres(pg_cursor, table_name: str, primary_keys: list[str], payload: dict) -> bool:
    """
    Verifica si un registro ya existe en PostgreSQL.
    """
    where_clause = " AND ".join([f"{pk} = %s" for pk in primary_keys])
    values = tuple(payload[pk] for pk in primary_keys)

    query = f"""
        SELECT 1
        FROM public.{table_name}
        WHERE {where_clause}
        LIMIT 1
    """
    pg_cursor.execute(query, values)
    return pg_cursor.fetchone() is not None


def process_insert(pg_cursor, table_name: str, payload: dict, primary_keys: list[str]) -> None:
    """
    Procesa un INSERT. Si el registro ya existe, lo actualiza.
    """
    columns = list(payload.keys())

    if record_exists_postgres(pg_cursor, table_name, primary_keys, payload):
        process_update(pg_cursor, table_name, payload, primary_keys)
        return

    values = tuple(payload[column] for column in columns)
    query = build_insert_query_postgres(table_name, columns)
    pg_cursor.execute(query, values)


def process_update(pg_cursor, table_name: str, payload: dict, primary_keys: list[str]) -> None:
    """
    Procesa un UPDATE.
    """
    columns = list(payload.keys())
    set_columns = [column for column in columns if column not in primary_keys]

    if not set_columns:
        return

    set_values = [payload[column] for column in set_columns]
    where_values = [payload[pk] for pk in primary_keys]

    query = build_update_query_postgres(table_name, columns, primary_keys)
    pg_cursor.execute(query, tuple(set_values + where_values))


def process_delete(pg_cursor, table_name: str, payload: dict, primary_keys: list[str]) -> None:
    """
    Procesa un DELETE.
    """
    where_values = tuple(payload[pk] for pk in primary_keys)
    query = build_delete_query_postgres(table_name, primary_keys)
    pg_cursor.execute(query, where_values)


def mark_log_as_synced(maria_cursor, maria_connection, log_table: str, log_id: int) -> None:
    """
    Marca un registro log como sincronizado.
    """
    query = f"""
        UPDATE {log_table}
        SET synced = 1
        WHERE log_id = %s
    """
    maria_cursor.execute(query, (log_id,))
    maria_connection.commit()


def sync_out_table(
    pg_cursor,
    pg_connection,
    maria_cursor,
    maria_connection,
    table_name: str,
    log_table: str,
    primary_keys: list[str]
) -> int:
    """
    Sincroniza una tabla OUT desde MariaDB hacia PostgreSQL.
    """
    pending_logs = fetch_pending_logs(maria_cursor, log_table)

    if not pending_logs:
        print(f"[INFO] No hay registros pendientes en {log_table}.")
        return 0

    processed_count = 0

    for log_id, operation_type, payload in pending_logs:
        if isinstance(payload, str):
            payload_data = json.loads(payload)
        else:
            payload_data = payload

        if operation_type == "INSERT":
            process_insert(pg_cursor, table_name, payload_data, primary_keys)

        elif operation_type == "UPDATE":
            payload_data.pop("old_customer_id", None)
            payload_data.pop("old_rental_id", None)
            payload_data.pop("old_payment_id", None)
            process_update(pg_cursor, table_name, payload_data, primary_keys)

        elif operation_type == "DELETE":
            process_delete(pg_cursor, table_name, payload_data, primary_keys)

        else:
            raise ValueError(
                f"Tipo de operación no soportado en {log_table}: {operation_type}"
            )

        pg_connection.commit()
        mark_log_as_synced(maria_cursor, maria_connection, log_table, log_id)
        processed_count += 1

    print(f"[OK] Tabla OUT sincronizada: {log_table} -> {table_name} | Registros: {processed_count}")
    return processed_count


def sync_out() -> None:
    """
    Ejecuta la sincronización OUT completa desde MariaDB (SLAVE)
    hacia PostgreSQL (MASTER).
    """
    mapping = load_mapping()
    tables_out = mapping.get("tables_out", [])

    postgres_conn = None
    mariadb_conn = None

    try:
        postgres_conn = get_postgres_connection()
        mariadb_conn = get_mariadb_connection()

        pg_cursor = postgres_conn.cursor()
        maria_cursor = mariadb_conn.cursor()

        total_tables = 0
        total_rows = 0

        for table_map in tables_out:
            slave_table = table_map["slave_table"]
            master_table = table_map["master_table"]
            log_table = table_map["log_table"]
            primary_keys = table_map["primary_key"]

            print(f"[SYNC-OUT] Iniciando sincronización de {slave_table} ...")
            rows_count = sync_out_table(
                pg_cursor,
                postgres_conn,
                maria_cursor,
                mariadb_conn,
                master_table,
                log_table,
                primary_keys
            )
            total_tables += 1
            total_rows += rows_count

        print("\nResumen Sync-OUT")
        print(f"Tablas procesadas: {total_tables}")
        print(f"Total de registros sincronizados: {total_rows}")

    except Exception as exc:
        if postgres_conn is not None:
            postgres_conn.rollback()
        if mariadb_conn is not None:
            mariadb_conn.rollback()
        print(f"[ERROR] Falló la sincronización OUT: {exc}")
        raise

    finally:
        if postgres_conn is not None and not postgres_conn.closed:
            postgres_conn.close()

        if mariadb_conn is not None and mariadb_conn.is_connected():
            mariadb_conn.close()


if __name__ == "__main__":
    sync_out()