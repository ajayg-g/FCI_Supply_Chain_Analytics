"""DA-02: read-only MySQL readiness check; no database changes."""
import getpass
import json
import sys
from pathlib import Path
import mysql.connector

DB = 'da02_india_fci_intelligence'

def main():
    host = input('MySQL host [127.0.0.1]: ').strip() or '127.0.0.1'
    port = int(input('MySQL port [3306]: ').strip() or '3306')
    user = input('MySQL username [root]: ').strip() or 'root'
    password = getpass.getpass('MySQL password (hidden): ')
    conn = mysql.connector.connect(host=host, port=port, user=user, password=password, connection_timeout=10)
    try:
        cur = conn.cursor()
        cur.execute('SELECT VERSION(), @@character_set_server, @@sql_mode, @@port')
        version, charset, mode, actual_port = cur.fetchone()
        cur.execute('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s', (DB,))
        exists = bool(cur.fetchone()[0])
        cur.close()
        result = {'status':'MYSQL_CONNECTION_PASS','server_version':version,'server_character_set':charset,'sql_mode':mode,'server_port':actual_port,'connector_version':mysql.connector.__version__,'target_database':DB,'target_database_visible':exists,'database_changes_made':False}
        report = (Path(__file__).resolve().parent.parent if Path(__file__).resolve().parent.name.lower()=='02_python' else Path(__file__).resolve().parent) / '06_Reports' / '06_mysql_readiness.json'
        report.parent.mkdir(exist_ok=True)
        report.write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result,indent=2))
    finally:
        conn.close()

if __name__ == '__main__':
    try:
        main()
    except (mysql.connector.Error, ValueError, OSError) as exc:
        print(json.dumps({'status':'MYSQL_READINESS_FAIL','error':str(exc)},indent=2))
        sys.exit(1)
