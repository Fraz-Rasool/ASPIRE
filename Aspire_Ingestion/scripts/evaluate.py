"""Run the evidence review set and export results for human judgement.

  python evaluate.py                    run every question against the running backend (http://127.0.0.1:8000)
  python evaluate.py --inprocess        run inside this process (no backend needed; same database and Chroma)
  python evaluate.py --score FILE.csv   score a CSV after the team has filled the 'relevant' column (y/n)

Outputs review/runs/<timestamp>.csv (one row per retrieved chunk, with empty judgement columns)
and review/runs/<timestamp>_summary.json.

'on_topic_auto' is a keyword check only, useful to compare pipeline versions quickly.
The real measure is the team's y/n in the 'relevant' column (SRS target: evidence relevance >= 80%).
"""
import argparse,csv,json,os,re,sys,datetime
from pathlib import Path

H=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--inprocess',action='store_true')
ap.add_argument('--url',default='http://127.0.0.1:8000')
ap.add_argument('--top-k',type=int,default=8)
ap.add_argument('--background',action='store_true',help='include undated background reports (PDFs)')
ap.add_argument('--score')
ap.add_argument('--label',default='')
a=ap.parse_args()

def score(path):
    rows=list(csv.DictReader(open(path,encoding='utf8')))
    judged=[r for r in rows if r.get('relevant','').strip().lower() in ('y','n')]
    if not judged:sys.exit('No rows have y/n in the relevant column yet.')
    by={}
    for r in judged:by.setdefault(r['question_id'],[]).append(r['relevant'].strip().lower()=='y')
    out={q:{'judged':len(v),'precision':round(sum(v)/len(v),3)} for q,v in by.items()}
    total=sum(sum(v) for v in by.values())/sum(len(v) for v in by.values())
    print(json.dumps({'per_question':out,'overall_precision':round(total,3),'srs_target':0.8,'meets_target':total>=0.8},indent=2))

if a.score:score(a.score);sys.exit()

questions=json.loads((H/'review'/'review_set.json').read_text(encoding='utf8'))['questions']
if a.inprocess:
    import app
    def ask(body):return app.search(app.Query(**body))
else:
    import httpx
    env=dict(l.split('=',1) for l in (H/'.env').read_text().splitlines() if '=' in l and not l.startswith('#'))
    cl=httpx.Client(base_url=a.url,headers={'X-API-Key':env['ASPIRE_API_KEY']},timeout=300)
    def ask(body):
        r=cl.post('/api/retrieve',json=body);r.raise_for_status();return r.json()

stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+('_'+a.label if a.label else '')
out=H/'review'/'runs';out.mkdir(parents=True,exist_ok=True)
rows=[];summary=[]
for q in questions:
    r=ask({'text':q['text'],'domain':q.get('domain',''),'top_k':a.top_k,'include_background':a.background})
    ev=r.get('evidence',[]);pat=re.compile(q['on_topic'],re.I)
    on=[bool(pat.search(e['text'])) for e in ev]
    for rank,(e,o) in enumerate(zip(ev,on),1):
        m=e['metadata']
        rows.append({'question_id':q['id'],'question':q['text'],'rank':rank,'title':m.get('title',''),'publisher':m.get('publisher',''),
                     'evidence_geography':m.get('geography',''),'published_at':str(m.get('published_at',''))[:10],'page':m.get('page',''),
                     'subdomain':m.get('subdomain',''),'data_type':m.get('data_type',''),'content_kind':m.get('content_kind',''),
                     'rerank_score':e.get('rerank_score',''),'similarity':e.get('similarity',''),'on_topic_auto':'y' if o else 'n',
                     'source_url':m.get('source_url',''),'text':e['text'][:400].replace('\n',' '),
                     'relevant':'','correct_source':'','recent_enough':'','geography_ok':'','notes':''})
    item={'id':q['id'],'scenario':q.get('scenario',''),'returned':len(ev),'on_topic_auto':sum(on),
          'on_topic_rate':round(sum(on)/len(ev),3) if ev else None,'local_documents':r.get('local_documents'),
          'distinct_documents':r.get('distinct_documents'),'limited_evidence':r.get('limited_evidence'),
          'limited_local_evidence':r.get('limited_local_evidence'),'confidence_cap':r.get('confidence_cap')}
    if 'expect_limited' in q:item['limited_flag_correct']=bool(r.get('limited_evidence') or r.get('limited_local_evidence'))==q['expect_limited']
    summary.append(item)
    print(f"{q['id']:3} returned {len(ev):2}  on-topic {sum(on):2}  local {r.get('local_documents')}  limited {r.get('limited_evidence')}/{r.get('limited_local_evidence')}  | {q['text'][:60]}")

fields=list(rows[0].keys()) if rows else ['question_id']
with open(out/(stamp+'.csv'),'w',newline='',encoding='utf8') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
tot=sum(s['returned'] for s in summary);on=sum(s['on_topic_auto'] for s in summary)
overall={'run':stamp,'questions':len(summary),'chunks_returned':tot,'on_topic_auto_rate':round(on/tot,3) if tot else None,'per_question':summary}
(out/(stamp+'_summary.json')).write_text(json.dumps(overall,indent=2))
print('\nAuto on-topic rate:',overall['on_topic_auto_rate'],' |  CSV for team review:',out/(stamp+'.csv'))
