import argparse,csv,json
from pathlib import Path
from collections import Counter
p=argparse.ArgumentParser(); p.add_argument('input',type=Path); a=p.parse_args(); rows=json.loads(a.input.read_text()); base=a.input.with_suffix(''); csvpath=base.with_suffix('.csv'); mdpath=base.with_suffix('.md')
with csvpath.open('x',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['domain','id','question','expected','answer','triage','seconds'],extrasaction='ignore'); w.writeheader(); w.writerows(rows)
with mdpath.open('x',encoding='utf-8') as f:
    f.write('# Triagem de homologação\n\nNão representa aprovação semântica.\n\n| Domínio | Total | Revisar | Divergências | Erros |\n|---|---:|---:|---:|---:|\n')
    for d in sorted({r['domain'] for r in rows}):
        c=Counter(r['triage'] for r in rows if r['domain']==d); f.write(f'| {d} | {sum(c.values())} | {c["revisar_semantica"]} | {c["divergencia_lexical"]} | {c["erro"]} |\n')
print(csvpath,mdpath)
