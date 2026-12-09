"""Enterprise API with local accounts, scoped administration and telemetry."""
import os
import time
from collections import Counter
from threading import Lock
from fastapi import Header, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from atlas.interfaces.multidomain_web import create_app as create_legacy, UserPrincipal
from atlas.security.enterprise_accounts import Accounts

class Login(BaseModel):
    tenant: str = Field(min_length=1,max_length=100)
    user: str = Field(min_length=1,max_length=100)
    password: str = Field(min_length=1,max_length=256)

class NewUser(Login):
    domains: list[str]
    roles: list[str]

def create_app(engine=None,core=None,store=None,oidc=None):
    if store is None and os.getenv("ATLAS_POSTGRES_DSN"):
        from atlas.security.postgres090 import PostgresAccounts
        store=PostgresAccounts(os.environ["ATLAS_POSTGRES_DSN"])
    store=store or Accounts(os.getenv('ATLAS_ACCOUNT_DB','data/platform080/accounts.db'))
    if os.getenv("ATLAS_AUDIT_KEY_FILE"):
        from pathlib import Path
        from atlas.security.audit_release import AuditedAccounts
        store = AuditedAccounts(store, Path(os.environ["ATLAS_AUDIT_KEY_FILE"]).read_bytes())
    if oidc is None:
        from atlas.security.release_identity import configured_oidc
        oidc = configured_oidc(store)
    def resolve(token):
        if oidc is not None and token.count(".")==2:
            t,u,d,r=oidc(token)
        else:
            t,u,d,r=store.resolve(token)
        return UserPrincipal(t,d,r,u)
    app=create_legacy(engine,core,accounts={},resolver=resolve)
    app.title='Atlas Enterprise Platform';app.version='1.0.0-rc.1'
    metrics=Counter();lock=Lock(); attempts={}
    def identity(auth,admin=False):
        try:
            if not auth or not auth.startswith('Bearer '): raise PermissionError()
            p=resolve(auth[7:])
        except PermissionError: raise HTTPException(401,'Unauthorized')
        if admin and 'admin' not in p.roles: raise HTTPException(403,'Forbidden')
        return p
    @app.middleware('http')
    async def observe(request:Request,call_next):
        start=time.monotonic();status=500
        try:
            response=await call_next(request);status=response.status_code
            return response
        finally:
            with lock:
                metrics[('requests',str(status))]+=1
                metrics[('seconds','all')]+=time.monotonic()-start
            auth=request.headers.get('authorization','')
            if auth.startswith('Bearer ') and request.url.path.startswith('/api/'):
                try:p=resolve(auth[7:])
                except PermissionError:pass
                else:
                    route=request.scope.get('route')
                    store.record(p.tenant,p.user,request.method+' '+getattr(route,'path','unknown'),str(status))
    @app.post('/api/auth/login')
    def login(q:Login,request:Request):
        # Bounded per-process rate limit; use gateway limits for multi-worker deployment.
        key=request.client.host if request.client else 'unknown';now=time.monotonic()
        with lock:
            for k in list(attempts):
                if now-attempts[k][0]>=60:del attempts[k]
            if key not in attempts and len(attempts)>=4096:raise HTTPException(429,'Try later')
            ts,n=attempts.get(key,(now,0))
            if n>=10:raise HTTPException(429,'Try later')
            attempts[key]=(ts,n+1)
        try:token=store.login(q.tenant,q.user,q.password)
        except PermissionError:raise HTTPException(401,'Unauthorized')
        store.record(q.tenant,q.user,'login','200')
        return {'access_token':token,'token_type':'bearer','expires_in':3600}
    @app.post('/api/auth/logout')
    def logout(authorization:str|None=Header(None)):
        p=identity(authorization)
        if oidc is not None and authorization[7:].count('.')==2:
            raise HTTPException(409,'End OIDC session at identity provider')
        store.revoke(authorization[7:]);store.record(p.tenant,p.user,'logout','200');return {'ok':True}
    @app.get('/api/admin/users')
    def users(authorization:str|None=Header(None)):
        return store.users(identity(authorization,True).tenant)
    @app.post('/api/admin/users',status_code=201)
    def create(q:NewUser,authorization:str|None=Header(None)):
        p=identity(authorization,True)
        if q.tenant!=p.tenant or not set(q.domains)<=p.domains or not set(q.roles)<=p.roles:raise HTTPException(403,'Forbidden')
        try:store.create(p.tenant,q.user,q.password,q.domains,q.roles)
        except ValueError:raise HTTPException(422,'Invalid account')
        return {'created':True}
    @app.delete('/api/admin/users/{user}')
    def disable(user:str,authorization:str|None=Header(None)):
        p=identity(authorization,True)
        if user==p.user:raise HTTPException(422,'Cannot disable own account')
        store.disable(p.tenant,user);return {'disabled':True}
    @app.get('/api/admin/audit')
    def audit(authorization:str|None=Header(None)):
        return store.events(identity(authorization,True).tenant)
    @app.get('/metrics',response_class=PlainTextResponse)
    def prometheus():
        with lock:
            return '# TYPE atlas_http_requests_total counter\n'+''.join(f'atlas_http_requests_total{{status="{s}"}} {v}\n' for (k,s),v in sorted(metrics.items()) if k=='requests')+f'# TYPE atlas_http_request_duration_seconds_sum counter\natlas_http_request_duration_seconds_sum {metrics[("seconds","all")]}\n'
    return app
