import tempfile, threading, time, re, math, socket
from pathlib import Path
from types import SimpleNamespace
import uvicorn
from playwright.sync_api import sync_playwright, expect
from atlas.interfaces.mvp_web import create_app
from atlas.security.enterprise_accounts import Accounts
from atlas.knowledge.multidomain import MultiDomainKnowledge
from sklearn.feature_extraction.text import HashingVectorizer
class Embeddings:
    model='simulation-hashing'
    def embed(self,texts): return HashingVectorizer(n_features=256,alternate_sign=False).transform(texts).toarray().tolist()
def generate(req):
    q,ctx=req.prompt.split('\nDocumentos:\n',1)
    words={'inspeção':'inspeção visual a cada (\\d+ horas)','filtro':'filtro demonstrativo a cada (\\d+ horas)','formulário':'formulário fictício (FM-01)'}
    for key,pattern in words.items():
        if key in q.lower():
            m=re.search(pattern,ctx,re.I)
            if m:return SimpleNamespace(response=m.group(1)+' [1]')
    return SimpleNamespace(response='Evidência documental insuficiente.')
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as d:
    store=Accounts(Path(d)/'accounts.db');store.create('demo','admin','test-password-123',['industrial'],['reader','ingest','admin'])
    engine=MultiDomainKnowledge(Path(d)/'knowledge.db',Embeddings())
    core=SimpleNamespace(model_router=SimpleNamespace(generate_request=generate))
    with TestClient(create_app(engine,core,store)) as c:
        assert c.get('/').status_code==200
        assert c.get('/api/domains').status_code==401
        login=c.post('/api/auth/login',json={'tenant':'demo','user':'admin','password':'test-password-123'});assert login.status_code==200
        h={'Authorization':'Bearer '+login.json()['access_token']};print('PASS login e acesso protegido')
        doc=Path('demo/manual-ficticio.txt').read_bytes()
        r=c.post('/api/knowledge/ingest',headers=h,data={'domain':'industrial','roles':'reader'},files={'file':('manual-ficticio.txt',doc)});assert r.status_code==200,r.text;print('PASS upload e indexacao hashing',r.json())
        for q,a in [('Qual intervalo de inspeção?','40 horas'),('Quando substituir o filtro?','500 horas'),('Qual formulário?','FM-01'),('Qual potência?','insuficiente')]:
            r=c.post('/api/chat',headers=h,json={'domain':'industrial','question':q});assert r.status_code==200,r.text;v=r.json();assert a in v['answer'],v
            if a!='insuficiente':assert a in v['citations'][0]['content'] and 'manual-ficticio.txt' in v['citations'][0]['source']
            else:assert not v['citations']
            print('PASS simulacao:',q,'=>',v['answer'])
        assert c.post('/api/auth/logout',headers=h).status_code==200;assert c.get('/api/domains',headers=h).status_code==401;print('PASS logout e revogacao')
