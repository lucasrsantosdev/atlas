"""PostgreSQL account backend; existing SQLite account API remains compatible."""
from contextlib import contextmanager
from .enterprise_accounts import Accounts

class Connection:
    def __init__(self,c): self.c=c
    def execute(self,sql,args=()):
        import psycopg
        import sqlite3
        try: return self.c.execute(sql.replace('?', '%s'),args)
        except psycopg.errors.UniqueViolation as exc: raise sqlite3.IntegrityError('duplicate') from exc

class PostgresAccounts(Accounts):
    def __init__(self,dsn):
        self.dsn=dsn
        with self.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS users(tenant TEXT,user TEXT,salt TEXT,password TEXT,domains TEXT,roles TEXT,active INTEGER,PRIMARY KEY(tenant,user))'.replace('user TEXT','"user" TEXT').replace('tenant,user','tenant,"user"'))
            c.execute('CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,tenant TEXT,"user" TEXT,expires DOUBLE PRECISION)')
            c.execute('CREATE TABLE IF NOT EXISTS audit(id BIGSERIAL PRIMARY KEY,at DOUBLE PRECISION,tenant TEXT,"user" TEXT,action TEXT,outcome TEXT)')
    @contextmanager
    def db(self):
        import psycopg
        with psycopg.connect(self.dsn,connect_timeout=5) as c:
            yield QuotedConnection(c)

class QuotedConnection(Connection):
    def execute(self,sql,args=()):
        import re
        return super().execute(re.sub(r'(?<!["\w])user(?!["\w])','"user"',sql),args)
