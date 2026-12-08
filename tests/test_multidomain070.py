import pytest
from types import SimpleNamespace
from fastapi.testclient import TestClient
from atlas.knowledge.multidomain import MultiDomainKnowledge,route_domain,PROFILES
from atlas.interfaces.multidomain_web import UserPrincipal,create_app
from atlas.domains import DOMAINS
class Emb:
    model='test'
    def embed(self,texts):return [[1.,float('motor' in t)] for t in texts]
@pytest.fixture
def setup(tmp_path):
    e=MultiDomainKnowledge(tmp_path/'db',Emb());p=UserPrincipal('a',frozenset({'industrial','legal'}),frozenset({'reader','ingest'}),'alice');return e,p

def test_route(setup):
    _,p=setup;assert set(PROFILES)==DOMAINS
    assert route_domain(p,'motor')=='industrial'
    with pytest.raises(ValueError):route_domain(p,'xyz')
    with pytest.raises(PermissionError):route_domain(p,'exame','healthcare')

def test_catalog(setup):
    e,p=setup;e.ingest(p,'industrial','manual.txt',b'motor 42',['reader'],['alice'])
    doc=e.documents(p,'industrial')[0];assert e.search(p,'auto','motor')[0]['document_id']==doc['id']
    for other in [UserPrincipal('b',p.domains,p.roles,'alice'),UserPrincipal('a',p.domains,p.roles,'bob'),UserPrincipal('a',p.domains,frozenset({'other'}),'alice')]:
        assert not e.documents(other,'industrial');assert not e.search(other,'industrial','motor')
        with pytest.raises(PermissionError):e.delete(other,'industrial',doc['id'])
    assert not e.search(p,'legal','motor');e.delete(p,'industrial',doc['id']);assert not e.documents(p,'industrial')

def test_api(setup):
    e,p=setup;router=SimpleNamespace(generate_request=lambda req:SimpleNamespace(response='42 [1]'));core=SimpleNamespace(model_router=router)
    c=TestClient(create_app(e,core,{'token':dict(user='alice',tenant='a',domains=['industrial'],roles=['reader','ingest'])}));h={'Authorization':'Bearer token'}
    assert c.get('/api/domains').status_code==401
    assert c.get('/api/domains',headers=h).json()==['industrial']
    assert c.post('/api/knowledge/ingest',headers=h,data={'domain':'industrial','roles':'reader'},files={'file':('manual.txt',b'motor 42')}).status_code==200
    r=c.post('/api/chat',headers=h,json={'question':'motor'}).json();assert r['citations'][0]['checksum'];assert r['domain']=='industrial'
    router.generate_request=lambda req:SimpleNamespace(response='42 [99]');assert not c.post('/api/chat',headers=h,json={'question':'motor'}).json()['citations']
    doc=c.get('/api/documents/industrial',headers=h).json()[0]['id'];assert c.delete('/api/documents/industrial/'+doc,headers=h).status_code==200
    assert c.post('/api/chat',headers=h,json={'question':'motor'}).json()['citations']==[]
