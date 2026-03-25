import json
import sys
from pathlib import Path

from db_connections import get_postgres_connection, get_mariadb_connection

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


def log_info(msg):
    print(f"[INFO] {msg}")


def log_ok(msg):
    print(f"[OK] {msg}")


def log_warn(msg):
    print(f"[WARN] {msg}")


def log_error(msg):
    print(f"[ERROR] {msg}")


def load_mapping() -> dict:
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent
    mapping_path = project_root / "config" / "mapping.json"

    if not mapping_path.exists():
        raise FileNotFoundError(f"No se encontró mapping.json: {mapping_path}")

    with open(mapping_path, "r", encoding="utf-8") as file:
        return json.load(file)


def fetch_pending_logs(maria_cursor, log_table: str):
    query = f"""
        SELECT log_id, operation_type, payload
        FROM {log_table}
        WHERE synced = 0
        ORDER BY log_id
    """
    maria_cursor.execute(query)
    return maria_cursor.fetchall()


def record_exists_postgres(pg_cursor, table_name, primary_keys, payload):
    where = " AND ".join([f"{pk} = %s" for pk in primary_keys])
    values = tuple(payload[pk] for pk in primary_keys)

    query = f"""
        SELECT 1
        FROM public.{table_name}
        WHERE {where}
        LIMIT 1
    """
    pg_cursor.execute(query, values)
    return pg_cursor.fetchone() is not None


def process_insert(pg_cursor, table, payload, pk):
    columns = list(payload.keys())

    if record_exists_postgres(pg_cursor, table, pk, payload):
        process_update(pg_cursor, table, payload, pk)
        return

    values = tuple(payload[col] for col in columns)
    cols = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))

    query = f"""
        INSERT INTO public.{table} ({cols})
        VALUES ({placeholders})
    """
    pg_cursor.execute(query, values)


def process_update(pg_cursor, table, payload, pk):
    cols = list(payload.keys())
    set_cols = [c for c in cols if c not in pk]

    if not set_cols:
        return

    set_clause = ", ".join([f"{c} = %s" for c in set_cols])
    where = " AND ".join([f"{k} = %s" for k in pk])

    values = [payload[c] for c in set_cols] + [payload[k] for k in pk]

    query = f"""
        UPDATE public.{table}
        SET {set_clause}
        WHERE {where}
    """
    pg_cursor.execute(query, tuple(values))


def process_delete(pg_cursor, table, payload, pk):
    where = " AND ".join([f"{k} = %s" for k in pk])
    values = tuple(payload[k] for k in pk)

    query = f"""
        DELETE FROM public.{table}
        WHERE {where}
    """
    pg_cursor.execute(query, values)


def mark_synced(cursor, table, log_id):
    query = f"""
        UPDATE {table}
        SET synced = 1
        WHERE log_id = %s
    """
    cursor.execute(query, (log_id,))


def cleanup_synced_logs(maria_cursor, maria_conn, log_tables):
    total_deleted = 0

    for log_table in log_tables:
        count_query = f"""
            SELECT COUNT(*)
            FROM {log_table}
            WHERE synced = 1
        """
        maria_cursor.execute(count_query)
        rows_to_delete = maria_cursor.fetchone()[0]

        delete_query = f"""
            DELETE FROM {log_table}
            WHERE synced = 1
        """
        maria_cursor.execute(delete_query)

        if rows_to_delete > 0:
            log_ok(f"{log_table}: {rows_to_delete} registros eliminados.")
        else:
            log_info(f"{log_table}: no había registros sincronizados para eliminar.")

        total_deleted += rows_to_delete

    maria_conn.commit()

    print("\nResumen limpieza de logs")
    print(f"Total de registros eliminados: {total_deleted}")


def sync_out_table(pg_cursor, pg_conn, maria_cursor, maria_conn, table, log_table, pk):
    logs = fetch_pending_logs(maria_cursor, log_table)

    if not logs:
        log_info(f"No hay registros pendientes en {log_table}.")
        return 0

    count = 0

    for log_id, op, payload in logs:
        payload = json.loads(payload) if isinstance(payload, str) else payload

        if op == "INSERT":
            process_insert(pg_cursor, table, payload, pk)

        elif op == "UPDATE":
            payload.pop("old_customer_id", None)
            payload.pop("old_rental_id", None)
            payload.pop("old_payment_id", None)
            process_update(pg_cursor, table, payload, pk)

        elif op == "DELETE":
            process_delete(pg_cursor, table, payload, pk)

        else:
            log_warn(f"Operación desconocida en {log_table}: {op}")
            continue

        pg_conn.commit()
        mark_synced(maria_cursor, log_table, log_id)
        maria_conn.commit()
        count += 1

    log_ok(f"{log_table} -> {table} | Registros: {count}")
    return count


def sync_out():
    mapping = load_mapping()
    tables = mapping.get("tables_out", [])

    pg_conn = None
    maria_conn = None

    try:
        pg_conn = get_postgres_connection()
        maria_conn = get_mariadb_connection()

        pg_cursor = pg_conn.cursor()
        maria_cursor = maria_conn.cursor()

        total_tables = 0
        total_rows = 0
        log_tables = []

        for t in tables:
            slave = t["slave_table"]
            master = t["master_table"]
            log_table = t["log_table"]
            pk = t["primary_key"]

            log_tables.append(log_table)

            print(f"[SYNC-OUT] {slave}")

            rows = sync_out_table(
                pg_cursor,
                pg_conn,
                maria_cursor,
                maria_conn,
                master,
                log_table,
                pk
            )

            total_tables += 1
            total_rows += rows

        print("\nResumen Sync-OUT")
        print(f"Tablas procesadas: {total_tables}")
        print(f"Total de registros sincronizados: {total_rows}")

        print("\n[LIMPIEZA-LOGS] Iniciando limpieza de logs sincronizados...")
        cleanup_synced_logs(maria_cursor, maria_conn, log_tables)

    except Exception as e:
        if pg_conn:
            pg_conn.rollback()
        if maria_conn:
            maria_conn.rollback()

        log_error(f"Fallo en Sync-OUT: {e}")
        raise

    finally:
        if pg_conn and not pg_conn.closed:
            pg_conn.close()
        if maria_conn and maria_conn.is_connected():
            maria_conn.close()


if __name__ == "__main__":
    sync_out()