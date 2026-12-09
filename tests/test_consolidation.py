import pytest
from atlas.security.audit_release import AuditedAccounts
from atlas.security.enterprise_accounts import Accounts
from atlas.knowledge.multidomain import MultiDomainKnowledge, PROFILES
from atlas.interfaces.multidomain_web import UserPrincipal

class Emb:
    model='test'
    def embed(self,texts): return [[1., 0.] for _ in texts]

@pytest.mark.parametrize('domain', sorted(PROFILES))
def test_domain_isolation(tmp_path,domain):
    engine=MultiDomainKnowledge(tmp_path/'knowledge.db',Emb())
    p=UserPrincipal('tenant-a',frozenset({domain}),frozenset({'reader','ingest'}),'alice')
    q=UserPrincipal('tenant-b',p.domains,p.roles,'alice')
    engine.ingest(p,domain,'fixture.txt',b'fixture evidence 42',['reader'])
    assert engine.search(p,domain,'fixture')
    assert not engine.search(q,domain,'fixture')
    assert not engine.documents(q,domain)

def test_audit_persistence_and_tampering(tmp_path):
    store=Accounts(tmp_path/'accounts.db'); key=b'x'*32
    audit=AuditedAccounts(store,key)
    audit.record('a','alice','read','200'); audit.record('b','bob','read','200')
    valid,head=audit.verify(); assert valid
    assert AuditedAccounts(store,key).verify(head)==(True,head)
    with store.db() as c: c.execute("UPDATE audit_chain SET payload='{}' WHERE seq=1")
    assert not audit.verify()[0]
