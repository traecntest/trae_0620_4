"""
数据库连接工具
"""
import psycopg2
import psycopg2.pool
import psycopg2.extras
from contextlib import contextmanager
from config.settings import config


class DatabasePool:
    _instance = None
    _pool = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._init_pool()
        return cls._instance

    @classmethod
    def _init_pool(cls):
        db_config = config.DATABASE_CONFIG.copy()
        cls._pool = psycopg2.pool.SimpleConnectionPool(
            minconn=1,
            maxconn=20,
            host=db_config['host'],
            port=db_config['port'],
            database=db_config['database'],
            user=db_config['user'],
            password=db_config['password']
        )

    def get_connection(self):
        return self._pool.getconn()

    def put_connection(self, conn):
        self._pool.putconn(conn)


@contextmanager
def get_db_connection():
    pool = DatabasePool()
    conn = pool.get_connection()
    try:
        yield conn
    finally:
        pool.put_connection(conn)


def execute_query(sql, params=None, fetch=True):
    with get_db_connection() as conn:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params or ())
        if fetch:
            results = cur.fetchall()
            cur.close()
            return [dict(row) for row in results]
        else:
            conn.commit()
            cur.close()
            return None


def execute_query_pandas(sql, params=None):
    import pandas as pd
    with get_db_connection() as conn:
        df = pd.read_sql_query(sql, conn, params=params)
        return df
