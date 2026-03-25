from db_connections import get_mariadb_connection


LOG_TABLES = [
    "customer_log",
    "rental_log",
    "payment_log"
]


def cleanup_synced_logs() -> None:
    """
    Elimina los registros ya sincronizados de las tablas log del SLAVE.
    """
    mariadb_conn = None

    try:
        mariadb_conn = get_mariadb_connection()
        maria_cursor = mariadb_conn.cursor()

        total_deleted = 0

        for log_table in LOG_TABLES:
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
            mariadb_conn.commit()

            print(f"[OK] {log_table}: {rows_to_delete} registros eliminados.")
            total_deleted += rows_to_delete

        print("\nResumen limpieza de logs")
        print(f"Total de registros eliminados: {total_deleted}")

    except Exception as exc:
        if mariadb_conn is not None:
            mariadb_conn.rollback()
        print(f"[ERROR] Falló la limpieza de logs: {exc}")
        raise

    finally:
        if mariadb_conn is not None and mariadb_conn.is_connected():
            mariadb_conn.close()


if __name__ == "__main__":
    cleanup_synced_logs()