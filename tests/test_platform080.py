from types import SimpleNamespace
from fastapi.testclient import TestClient
from atlas.security.enterprise_accounts import Accounts
from atlas.interfaces.platform_web import create_app
from atlas.knowledge.multidomain import MultiDomainKnowledge

class Emb:
    model='test'
    def embed(self,texts):return [[1.,1.] for _ in texts]

def test_platform(tmp_path):
    store=Accounts(tmp_path/'accounts.db')
    for tenant in ('a','b'):store.create(tenant,'root','long-password-123',['industrial'],['admin','reader','ingest'])
    engine=MultiDomainKnowledge(tmp_path/'knowledge.db',Emb())
    core=SimpleNamespace(model_router=SimpleNamespace(generate_request=lambda req:SimpleNamespace(response='42 [1]')))
    c=TestClient(create_app(engine,core,store))
    def login(t,u='root'):
        r=c.post('/api/auth/login',json=dict(tenant=t,user=u,password='long-password-123'));assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['access_token']}
    a=login('a');b=login('b')
    assert c.get('/api/admin/users').status_code==401
    q=dict(tenant='b',user='reader',password='long-password-123',domains=['industrial'],roles=['reader'])
    assert c.post('/api/admin/users',json=q,headers=a).status_code==403
    q['tenant']='a';assert c.post('/api/admin/users',json=q,headers=a).status_code==201
    reader=login('a','reader')
    assert c.get('/api/admin/users',headers=reader).status_code==403
    assert len(c.get('/api/admin/users',headers=b).json())==1
    assert c.post('/api/knowledge/ingest',headers=a,data={'domain':'industrial','roles':'reader'},files={'file':('manual.txt',b'motor 42')}).status_code==200
    assert c.get('/api/documents/industrial',headers=reader).json()
    assert not c.get('/api/documents/industrial',headers=b).json()
    assert c.get('/api/admin/audit',headers=a).json()
    assert 'atlas_http_requests_total' in c.get('/metrics').text
    assert c.delete('/api/admin/users/reader',headers=a).status_code==200
    assert c.get('/api/domains',headers=reader).status_code==401
    assert c.post('/api/auth/logout',headers=a).status_code==200
    assert c.get('/api/domains',headers=a).status_code==401
