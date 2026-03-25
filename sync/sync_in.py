import json
import sys
from pathlib import Path
from typing import Any

from db_connections import get_postgres_connection, get_mariadb_connection

# UTF-8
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


def load_mapping():
    current = Path(__file__).resolve()
    root = current.parent.parent
    path = root / "config" / "mapping.json"

    if not path.exists():
        raise FileNotFoundError(f"No se encontró mapping.json: {path}")

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize(value: Any):
    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return value


def sync_table(pg_cursor, maria_cursor, maria_conn,
               schema, master, slave):

    # columnas comunes
    pg_cursor.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
    """, (schema, master))
    pg_cols = [r[0] for r in pg_cursor.fetchall()]

    maria_cursor.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
        AND table_name = %s
    """, (slave,))
    maria_cols = [r[0] for r in maria_cursor.fetchall()]

    cols = [c for c in pg_cols if c in maria_cols]

    if not cols:
        raise ValueError(f"No hay columnas comunes en {master}")

    ignored = [c for c in pg_cols if c not in maria_cols]
    if ignored:
        log_warn(f"{master} ignora columnas: {', '.join(ignored)}")

    # data
    cols_sql = ", ".join(cols)
    pg_cursor.execute(f"SELECT {cols_sql} FROM {schema}.{master}")
    rows = pg_cursor.fetchall()

    if not rows:
        log_info(f"{master} sin datos.")
        return 0

    insert = f"""
        INSERT INTO `{slave}` ({', '.join(cols)})
        VALUES ({', '.join(['%s']*len(cols))})
        ON DUPLICATE KEY UPDATE
        {', '.join([f'{c}=VALUES({c})' for c in cols])}
    """

    for r in rows:
        r = tuple(normalize(v) for v in r)
        maria_cursor.execute(insert, r)

    maria_conn.commit()

    log_ok(f"{master} -> {slave} | Registros: {len(rows)}")
    return len(rows)


def sync_in():
    mapping = load_mapping()
    schema = mapping["master"].get("schema", "public")
    tables = mapping.get("tables_in", [])

    pg_conn = None
    maria_conn = None

    try:
        pg_conn = get_postgres_connection()
        maria_conn = get_mariadb_connection()

        pg_cursor = pg_conn.cursor()
        maria_cursor = maria_conn.cursor()

        total_tables = 0
        total_rows = 0

        for t in tables:
            master = t["master_table"]
            slave = t["slave_table"]

            print(f"[SYNC-IN] {master}")

            rows = sync_table(
                pg_cursor,
                maria_cursor,
                maria_conn,
                schema,
                master,
                slave
            )

            total_tables += 1
            total_rows += rows

        print("\nResumen Sync-IN")
        print(f"Tablas procesadas: {total_tables}")
        print(f"Total de registros sincronizados: {total_rows}")

    except Exception as e:
        if maria_conn:
            maria_conn.rollback()

        log_error(f"Fallo en Sync-IN: {e}")
        raise

    finally:
        if pg_conn and not pg_conn.closed:
            pg_conn.close()
        if maria_conn and maria_conn.is_connected():
            maria_conn.close()


if __name__ == "__main__":
    sync_in()