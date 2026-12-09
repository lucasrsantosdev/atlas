import io, json, pytest
from atlas.knowledge.enterprise import EnterpriseKnowledge, Principal, sections, OllamaEmbeddings
from atlas.interfaces.enterprise_web import create_app
from fastapi.testclient import TestClient
from types import SimpleNamespace
class Emb:
    model='test-double'
    def embed(self,texts): return [[float('motor' in t.lower()),1.] for t in texts]
@pytest.fixture
def setup(tmp_path):
    e=EnterpriseKnowledge(tmp_path/'db',Emb(),lambda q,docs:[float('motor' in d) for d in docs]); p=Principal('a',frozenset({'industrial'}),frozenset({'reader','ingest'})); return e,p

def test_scope(setup):
    e,p=setup; assert e.ingest(p,'industrial','manual.txt',b'motor 42', ['reader'])==1
    assert e.search(p,'industrial','motor')[0]['content']=='motor 42'
    assert not e.search(Principal('b',p.domains,p.roles),'industrial','motor')
    assert not e.search(Principal('a',p.domains,frozenset({'other'})),'industrial','motor')
    with pytest.raises(PermissionError): e.search(p,'legal','motor')
    with pytest.raises(PermissionError): e.ingest(p,'industrial','x.txt',b'x',['admin'])
    with pytest.raises(ValueError): e.ingest(p,'industrial','x.txt',b' ',['reader'])

def test_formats():
    import fitz
    from docx import Document
    from openpyxl import Workbook
    d=fitz.open();d.new_page().insert_text((50,50),'motor'); assert 'motor' in sections('x.pdf',d.tobytes())[0][1];d.close()
    b=io.BytesIO();doc=Document();doc.add_paragraph('motor');doc.save(b);assert sections('x.docx',b.getvalue())[0][1]=='motor'
    b=io.BytesIO();w=Workbook();w.active.append(['motor',42]);w.save(b);w.close();assert '42' in sections('x.xlsx',b.getvalue())[0][1]
    assert sections('x.csv',b'motor,42')[0][1]=='motor | 42'
    with pytest.raises(ValueError):sections('x.exe',b'x')

def test_api(setup):
    e,p=setup; router=SimpleNamespace(generate_request=lambda req:SimpleNamespace(response='42 [1]'));core=SimpleNamespace(model_router=router)
    c=TestClient(create_app(e,core,{'token':{'tenant':'a','domains':['industrial'],'roles':['reader','ingest']}})); h={'Authorization':'Bearer token'}
    assert c.get('/health').status_code==200
    q={'domain':'industrial','question':'motor'}
    assert c.post('/api/chat',json=q).status_code==401
    assert c.post('/api/chat',json=q,headers=h).json()['citations']==[]
    assert c.post('/api/knowledge/ingest',headers=h,data={'domain':'industrial','roles':'reader'},files={'file':('manual.txt',b'motor 42')}).status_code==200
    assert c.post('/api/chat',json=q,headers=h).json()['citations'][0]['source'].startswith('manual.txt')
    assert c.post('/api/chat',json=dict(q,domain='legal'),headers=h).status_code==403
    router.generate_request=lambda req:SimpleNamespace(response='42 [99]')
    assert c.post('/api/chat',json=q,headers=h).json()['citations']==[]

def test_startup(monkeypatch,tmp_path):
    from atlas.__main__ import build_atlas
    from atlas.models.runtime import OllamaRuntime,RuntimeHealth
    monkeypatch.setattr(OllamaRuntime,'health',lambda self:RuntimeHealth(False,'ollama','offline'))
    assert build_atlas().start().version=='1.0.0-rc.1'
