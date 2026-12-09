"""0.7 API; server-side identities, no client-controlled tenant or role."""
import json
import os
import secrets
from dataclasses import dataclass
from fastapi import FastAPI, Header, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from atlas.__main__ import build_atlas
from atlas.knowledge.enterprise import Principal, OllamaEmbeddings, CrossEncoderReranker
from atlas.knowledge.multidomain import MultiDomainKnowledge, QdrantVectors
from atlas.models.runtime import ModelRuntimeError
from atlas.security.hardening090 import CircuitOpen
from starlette.concurrency import run_in_threadpool

@dataclass(frozen=True)
class UserPrincipal(Principal):
    user: str

class Question(BaseModel):
    domain: str='auto'
    question: str=Field(min_length=1,max_length=8000)

def create_app(engine=None,core=None,accounts=None, resolver=None):
    app=FastAPI(title='Atlas Multi-Domain',version='0.7.0')
    accounts=accounts if accounts is not None else json.loads(os.getenv('ATLAS_ACCOUNTS','{}'))
    if engine is None:
        vectors=QdrantVectors(os.environ['ATLAS_QDRANT']) if os.getenv('ATLAS_QDRANT') else None
        reranker=CrossEncoderReranker(os.environ['ATLAS_RERANKER_PATH']) if os.getenv('ATLAS_RERANKER_PATH') else None
        engine=MultiDomainKnowledge(os.getenv('ATLAS_KNOWLEDGE_DB','data/enterprise070/knowledge.db'),OllamaEmbeddings(os.getenv('OLLAMA_URL','http://127.0.0.1:11434')),reranker,vectors,os.getenv('ATLAS_OCR')=='1')
    def principal(auth):
        if auth and auth.startswith('Bearer '):
            if resolver is not None:
                try: return resolver(auth[7:])
                except PermissionError: raise HTTPException(401,'Unauthorized')
            for token,r in accounts.items():
                if token and secrets.compare_digest(token,auth[7:]) and r.get('user') and r.get('tenant'):
                    return UserPrincipal(r['tenant'],frozenset(r['domains']),frozenset(r['roles']),r['user'])
        raise HTTPException(401,'Unauthorized')
    def call(fn,*args):
        try:return fn(*args)
        except PermissionError:raise HTTPException(403,'Forbidden')
        except ValueError:raise HTTPException(422,'Invalid request or document; check domain and format')
        except (OSError,ModelRuntimeError,CircuitOpen):raise HTTPException(503,'Local service unavailable')
    @app.get('/health')
    def health():return {'status':'alive'}
    @app.get('/api/domains')
    def domains(authorization:str|None=Header(None)):
        return sorted(principal(authorization).domains)
    @app.get('/api/documents/{domain}')
    def documents(domain:str,authorization:str|None=Header(None)):
        return call(engine.documents,principal(authorization),domain)
    @app.delete('/api/documents/{domain}/{doc}')
    def delete(domain:str,doc:str,authorization:str|None=Header(None)):
        call(engine.delete,principal(authorization),domain,doc);return {'deleted':True}
    @app.post('/api/knowledge/ingest')
    async def ingest(domain:str=Form(...),roles:str=Form(...),users:str=Form(''),file:UploadFile=File(...),authorization:str|None=Header(None)):
        p=principal(authorization);data=await file.read(10*1024*1024+1)
        if len(data)>10*1024*1024:raise HTTPException(413,'File too large')
        return {'chunks':await run_in_threadpool(call,engine.ingest,p,domain,file.filename or 'file',data,roles.split(','),users.split(',') if users else [])}
    @app.post('/api/chat')
    def chat(q:Question,authorization:str|None=Header(None)):
        return call(engine.answer,principal(authorization),q.domain,q.question,core or build_atlas())
    return app
