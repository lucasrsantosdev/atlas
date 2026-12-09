from types import SimpleNamespace
from fastapi.testclient import TestClient
from atlas.interfaces.mvp_web import create_app
from atlas.security.enterprise_accounts import Accounts
from atlas.knowledge.multidomain import MultiDomainKnowledge

class Embeddings:
    model='test-only'
    def embed(self,texts): return [[1.,0.] for _ in texts]

def test_mvp_flow(tmp_path):
    store=Accounts(tmp_path/'accounts.db')
    store.create('demo','admin','test-password-123',['industrial'],['reader','ingest','admin'])
    engine=MultiDomainKnowledge(tmp_path/'knowledge.db',Embeddings())
    core=SimpleNamespace(model_router=SimpleNamespace(generate_request=lambda req: SimpleNamespace(response='500 horas [1]')))
    with TestClient(create_app(engine,core,store)) as client:
        assert 'ATLAS IA' in client.get('/').text
        assert client.get('/api/domains').status_code==401
        login=client.post('/api/auth/login',json={'tenant':'demo','user':'admin','password':'test-password-123'})
        headers={'Authorization':'Bearer '+login.json()['access_token']}
        assert client.get('/api/domains',headers=headers).json()==['industrial']
        assert client.post('/api/knowledge/ingest',headers=headers,data={'domain':'industrial','roles':'reader'},files={'file':('manual.txt',b'Filtro: 500 horas')}).status_code==200
        assert len(client.get('/api/documents/industrial',headers=headers).json())==1
        answer=client.post('/api/chat',headers=headers,json={'domain':'industrial','question':'Filtro?'})
        assert answer.json()['citations'][0]['content']=='Filtro: 500 horas'
        assert client.post('/api/auth/logout',headers=headers).status_code==200
        assert client.get('/api/domains',headers=headers).status_code==401
