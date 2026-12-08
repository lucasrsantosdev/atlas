"""Authenticated stateless API; tenant/roles derived from server-side tokens."""
import os, json, secrets
from fastapi import FastAPI, Header, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from atlas.__main__ import build_atlas
from atlas.knowledge.enterprise import EnterpriseKnowledge, OllamaEmbeddings, Principal, CrossEncoderReranker
from atlas.models.runtime import ModelRuntimeError

def create_app(engine=None,core=None,accounts=None):
    app=FastAPI(title='Atlas Enterprise',version='0.6.0')
    accounts=accounts if accounts is not None else json.loads(os.getenv('ATLAS_ACCOUNTS','{}'))
    engine=engine or EnterpriseKnowledge('data/enterprise/knowledge.db',OllamaEmbeddings(os.getenv('OLLAMA_URL','http://127.0.0.1:11434')), CrossEncoderReranker(os.environ['ATLAS_RERANKER_PATH']) if os.getenv('ATLAS_RERANKER_PATH') else None)
    def principal(auth):
        if auth and auth.startswith('Bearer '):
            for token,record in accounts.items():
                if token and secrets.compare_digest(token,auth[7:]): return Principal(record['tenant'],frozenset(record['domains']),frozenset(record['roles']))
        raise HTTPException(401,'Unauthorized')
    class Question(BaseModel):
        domain:str
        question:str=Field(min_length=1,max_length=8000)
    @app.get('/health')
    def health(): return {'status':'alive'}
    @app.post('/api/knowledge/ingest')
    async def ingest(domain:str=Form(...),roles:str=Form(...),file:UploadFile=File(...),authorization:str|None=Header(None)):
        p=principal(authorization); data=await file.read(10*1024*1024+1)
        if len(data)>10*1024*1024: raise HTTPException(413,'File too large')
        try: return {'chunks':engine.ingest(p,domain,file.filename or 'file',data,roles.split(','))}
        except PermissionError: raise HTTPException(403,'Forbidden')
        except ValueError as e: raise HTTPException(422,str(e))
    @app.post('/api/chat')
    def chat(q:Question,authorization:str|None=Header(None)):
        p=principal(authorization)
        try: return engine.answer(p,q.domain,q.question,core or build_atlas())
        except PermissionError: raise HTTPException(403,'Forbidden')
        except (ModelRuntimeError,OSError): raise HTTPException(503,'Local model unavailable')
    return app
