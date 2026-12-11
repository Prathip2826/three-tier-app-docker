import os
from psycopg_pool import ConnectionPool

pool = None

def _dsn():
    return (
        f"host={os.environ['DB_HOST']} port={os.getenv('DB_PORT', '5432')} "
        f"dbname={os.environ['POSTGRES_DB']} user={os.environ['POSTGRES_USER']} "
        f"password={os.environ['POSTGRES_PASSWORD']}"
    )

def init_pool():
    global pool
    if pool is None:
        pool = ConnectionPool(_dsn(), min_size=1, max_size=5, open=True)
    return pool
