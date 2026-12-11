"""Transactional keyed audit chain, with externally retained head verification."""
import json
import time
from .hardening090 import audit_mac, verify_chain

class AuditedAccounts:
    def __init__(self, store, key):
        if not isinstance(key, bytes) or len(key) < 32: raise ValueError('Audit key must contain at least 32 bytes')
        self.store, self.key = store, key
        with store.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS audit_chain (seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, signature TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS audit_head (id INTEGER PRIMARY KEY, seq INTEGER NOT NULL, signature TEXT NOT NULL)')
            c.execute("INSERT INTO audit_head VALUES (1,0,'') ON CONFLICT(id) DO NOTHING")
    def __getattr__(self, name): return getattr(self.store, name)
    def record(self, tenant, user, action, outcome):
        event = dict(at=time.time(), tenant=tenant, user=user, action=action, outcome=outcome)
        with self.store.db() as c:
            c.execute('UPDATE audit_head SET seq=seq WHERE id=1')
            seq, previous = c.execute('SELECT seq,signature FROM audit_head WHERE id=1').fetchone()
            event['seq'] = seq+1
            signature = audit_mac(self.key, previous, event)
            c.execute('INSERT INTO audit_chain VALUES (?,?,?)',(seq+1,json.dumps(event),signature))
            c.execute('UPDATE audit_head SET seq=?,signature=? WHERE id=1',(seq+1,signature))
            c.execute('INSERT INTO audit(at,tenant,user,action,outcome) VALUES (?,?,?,?,?)',(event['at'],tenant,user,action,outcome))
    def verify(self, expected_head=None):
        head = ""

        if expected_head is not None and not isinstance(expected_head, str):
            return False, head

        try:
            with self.store.db() as c:
                c.execute(
                    'UPDATE audit_head SET seq=seq WHERE id=1'
                )

                state = c.execute(
                    'SELECT seq,signature FROM audit_head WHERE id=1'
                ).fetchone()

                if state is None:
                    return False, head

                seq, head = state

                rows = c.execute(
                    'SELECT seq,payload,signature '
                    'FROM audit_chain ORDER BY seq'
                ).fetchall()

            if not isinstance(head, str) or len(rows) != seq:
                return False, head

            events = []

            for index, (row_seq, payload, signature) in enumerate(rows, 1):
                event = json.loads(payload)

                if (
                    not isinstance(event, dict)
                    or row_seq != index
                    or event.get("seq") != index
                    or not isinstance(signature, str)
                ):
                    return False, head

                events.append((event, signature))

            valid = verify_chain(self.key, events, head)

            if expected_head is not None:
                valid = valid and head == expected_head

            return valid, head

        except (ValueError, TypeError, KeyError):
            return False, head
