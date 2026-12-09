"""Persistent tenant-scoped identities and revocable opaque sessions."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from atlas.domains import DOMAINS

ROLES = frozenset({'reader', 'ingest', 'admin'})

class Accounts:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS users(tenant TEXT,user TEXT,salt TEXT,password TEXT,domains TEXT,roles TEXT,active INTEGER,PRIMARY KEY(tenant,user));
            CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,tenant TEXT,user TEXT,expires REAL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at REAL,tenant TEXT,user TEXT,action TEXT,outcome TEXT);''')

    @contextmanager
    def db(self):
        c = sqlite3.connect(self.path, timeout=10)
        try:
            with c:
                yield c
        finally:
            c.close()

    @staticmethod
    def digest(password, salt):
        return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()

    def create(self, tenant, user, password, domains, roles):
        if not tenant or not user or len(password)<12 or len(password)>256 or not domains or not set(domains)<=DOMAINS or not roles or not set(roles)<=ROLES:
            raise ValueError('Invalid account')
        salt=secrets.token_hex(16)
        with self.db() as c:
            try:
                c.execute('INSERT INTO users VALUES (?,?,?,?,?,?,1)',(tenant,user,salt,self.digest(password,salt),','.join(sorted(set(domains))),','.join(sorted(set(roles)))))
            except sqlite3.IntegrityError as exc:
                raise ValueError('Account exists') from exc

    def login(self, tenant, user, password):
        if len(password)>256: raise PermissionError('Invalid credentials')
        with self.db() as c:
            row=c.execute('SELECT salt,password,active FROM users WHERE tenant=? AND user=?',(tenant,user)).fetchone()
            digest=self.digest(password,row[0] if row else '0'*32)
            if not row or not secrets.compare_digest(digest,row[1]) or not row[2]: raise PermissionError('Invalid credentials')
            token=secrets.token_urlsafe(32)
            c.execute('DELETE FROM sessions WHERE expires<=?',(time.time(),))
            c.execute('INSERT INTO sessions VALUES (?,?,?,?)',(self.token_hash(token),tenant,user,time.time()+3600))
            return token

    @staticmethod
    def token_hash(token): return hashlib.sha256(token.encode()).hexdigest()

    def resolve(self, token):
        with self.db() as c:
            row=c.execute('SELECT u.tenant,u.user,u.domains,u.roles FROM sessions s JOIN users u ON u.tenant=s.tenant AND u.user=s.user WHERE s.token=? AND s.expires>? AND u.active=1',(self.token_hash(token),time.time())).fetchone()
        if not row: raise PermissionError('Invalid session')
        return row[0],row[1],frozenset(row[2].split(',')),frozenset(row[3].split(','))

    def principal(self, tenant, user):
        with self.db() as c:
            row = c.execute('SELECT domains,roles FROM users WHERE tenant=? AND user=? AND active=1', (tenant,user)).fetchone()
        if not row:
            raise PermissionError('Inactive or unknown identity')
        return tenant,user,frozenset(row[0].split(',')),frozenset(row[1].split(','))

    def revoke(self, token):
        with self.db() as c: c.execute('DELETE FROM sessions WHERE token=?',(self.token_hash(token),))

    def disable(self, tenant, user):
        with self.db() as c:
            c.execute('UPDATE users SET active=0 WHERE tenant=? AND user=?',(tenant,user))
            c.execute('DELETE FROM sessions WHERE tenant=? AND user=?',(tenant,user))

    def users(self, tenant):
        with self.db() as c:
            return [dict(user=u,domains=d.split(','),roles=r.split(','),active=bool(a)) for u,d,r,a in c.execute('SELECT user,domains,roles,active FROM users WHERE tenant=? ORDER BY user',(tenant,))]

    def record(self, tenant, user, action, outcome):
        with self.db() as c: c.execute('INSERT INTO audit(at,tenant,user,action,outcome) VALUES (?,?,?,?,?)',(time.time(),tenant,user,action,outcome))

    def events(self, tenant):
        with self.db() as c:
            return [dict(at=a,user=u,action=b,outcome=o) for a,u,b,o in c.execute('SELECT at,user,action,outcome FROM audit WHERE tenant=? ORDER BY id DESC LIMIT 100',(tenant,))]
