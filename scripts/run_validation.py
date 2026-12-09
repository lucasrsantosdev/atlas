"""Ingestão opcional e avaliação lexical; revisão humana obrigatória."""
import argparse, getpass, json, time, re, unicodedata
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[2]/'docs/homologacao'
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
def main():
    p=argparse.ArgumentParser(); p.add_argument('--domain',default='all'); p.add_argument('--tenant',default='homologacao'); p.add_argument('--user',default='admin'); p.add_argument('--url',default='http://127.0.0.1:8000'); p.add_argument('--ingest',action='store_true'); p.add_argument('--ingest-only',action='store_true'); p.add_argument('--output',type=Path,default=Path.home()/'atlas-homologacao.json'); a=p.parse_args()
    if a.output.exists(): p.error('Escolha um arquivo de saída novo.')
    configs=[json.loads(f.read_text()) for f in sorted(ROOT.glob('*/perguntas.json'))]; configs=[c for c in configs if a.domain in ('all',c['domain'])]
    if not configs: p.error('Domínio inválido')
    if not a.url.startswith(('http://127.0.0.1:','http://localhost:','https://')): p.error('Use loopback ou HTTPS')
    password=getpass.getpass('Senha: '); results=[]; expires=0
    with httpx.Client(base_url=a.url,timeout=600,trust_env=False) as client:
        def login():
            nonlocal expires
            r=client.post('/api/auth/login',json=dict(tenant=a.tenant,user=a.user,password=password)); r.raise_for_status(); data=r.json(); client.headers['Authorization']='Bearer '+data['access_token']; expires=time.monotonic()+data['expires_in']-60
        def request(method,path,**kw):
            if time.monotonic()>=expires: login()
            r=client.request(method,path,**kw)
            if r.status_code==401: login(); r=client.request(method,path,**kw)
            r.raise_for_status(); return r.json()
        def save():
            tmp=a.output.with_suffix(a.output.suffix+'.tmp'); tmp.write_text(json.dumps(results,ensure_ascii=False,indent=2)); tmp.replace(a.output)
        try:
            allowed=request('GET','/api/domains')
            for c in configs:
                d=c['domain']; name=c['manual']
                if d not in allowed: raise RuntimeError(f'Domínio não autorizado: {d}')
                if a.ingest or a.ingest_only:
                    with (ROOT/d/name).open('rb') as f:
                        print(d,request('POST','/api/knowledge/ingest',data={'domain':d,'roles':'admin,reader,ingest'},files={'file':(name,f,'text/plain')}),flush=True)
                if a.ingest_only: continue
                for case in c['cases']:
                    start=time.monotonic(); row=dict(domain=d,**case)
                    try:
                        data=request('POST','/api/chat',json={'domain':d,'question':case['question']}); answer=data['answer']; citations=data['citations']; text=norm(answer)
                        matched=all(re.search(r'(?<!\w)'+re.escape(norm(t))+r'(?!\w)',text) for t in case['required']); sources=bool(citations) and all(str(x.get('source','')).startswith(name+'#') for x in citations)
                        ok=(text.strip()=='evidencia documental insuficiente.' and not citations) if case['abstain'] else matched and sources
                        row.update(answer=answer,citations=citations,triage='revisar_semantica' if ok else 'divergencia_lexical')
                    except (httpx.HTTPError,KeyError,ValueError) as exc: row.update(triage='erro',error=type(exc).__name__,http_status=exc.response.status_code if isinstance(exc,httpx.HTTPStatusError) else None)
                    row['seconds']=round(time.monotonic()-start,2); results.append(row); save(); print(case['id'],row['triage'],row['seconds'],flush=True)
        finally:
            if 'Authorization' in client.headers:
                try: client.post('/api/auth/logout')
                except httpx.HTTPError: pass
    print('Relatório:',a.output if results else 'somente ingestão')
if __name__=='__main__': main()
