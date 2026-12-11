"""Rebuild the current pipeline's Chroma collection from raw inputs that are already stored.

Nothing is downloaded again: every RSS item and PDF that earlier runs saved under runtime/raw is
passed through the current cleaning, relevance gate and chunking. Older collections are left
untouched, so earlier snapshots remain reproducible.

Usage (on the laptop that runs ASPIRE, backend stopped or running - both are fine):
  .\\.venv\\Scripts\\python.exe reprocess.py
  .\\.venv\\Scripts\\python.exe reprocess.py --from-snapshot runtime\\snapshots\\kb_pilot_v5
"""
import argparse,json,os,sys,collections
from pathlib import Path

H=Path(__file__).resolve().parents[1]
if 'DATABASE_URL' not in os.environ and (H/'.env').exists():
    env=dict(l.split('=',1) for l in (H/'.env').read_text().splitlines() if '=' in l and not l.startswith('#'))
    if env.get('POSTGRES_PASSWORD'):
        os.environ['DATABASE_URL']='postgresql+psycopg://aspire:'+env['POSTGRES_PASSWORD']+'@127.0.0.1:5433/aspire'
import app
from sqlalchemy import select
from sqlalchemy.orm import Session

ap=argparse.ArgumentParser()
ap.add_argument('--from-snapshot',help='load sources, documents and raw files from a snapshot folder')
ap.add_argument('--limit',type=int,default=0)
a=ap.parse_args()

if a.from_snapshot:
    snap=Path(a.from_snapshot);d=json.loads((snap/'database.json').read_text(encoding='utf8'))
    with Session(app.engine) as db:
        for row in d['data_source']:
            if not db.get(app.Source,row['id']):db.add(app.Source(id=row['id'],data=row['data']))
        db.commit()
    docs=[(x['source_id'],x['digest'],x['data'] or {}) for x in d['market_document']];raw_root=snap/'raw'
else:
    with Session(app.engine) as db:docs=[(x.source_id,x.digest,x.data or {}) for x in db.scalars(select(app.Document))]
    raw_root=app.STATE/'raw'

with Session(app.engine) as db:sources={s.id:dict(s.data) for s in db.scalars(select(app.Source))}
tally=collections.Counter();reasons=collections.Counter();seen=set();added=[]
for sid,dg,data in docs:
    if data.get('pipeline_version')==app.PIPELINE_VERSION or dg in seen:continue
    seen.add(dg);raw=raw_root/dg[:2]/(dg+'.bin')
    if not raw.exists():tally['skipped_not_text_or_missing']+=1;continue   # tables are stored as .csv and are not re-embedded
    s=sources.get(sid)
    try:
        if not s:raise ValueError('unregistered source')
        app.eligible(s)
    except ValueError as e:tally['skipped_not_eligible']+=1;continue
    b=raw.read_bytes()
    try:
        r=app.process_pdf(s,b) if b.startswith(b'%PDF') else app.process_item(s,json.loads(b))
    except Exception as e:tally['failed']+=1;print('FAILED',sid,dg[:12],e);continue
    if r.get('added'):tally['added']+=1;added.append(r.get('document_id'))
    elif r.get('duplicate'):tally['duplicate']+=1
    elif r.get('rejected'):tally['rejected']+=1;reasons[r['reason']]+=1
    if a.limit and sum(tally.values())>=a.limit:break

report={'pipeline_version':app.PIPELINE_VERSION,'collection':app.COLLECTION,'chunks_in_collection':app.collection().count(),**tally,'rejected_reasons':dict(reasons)}
(app.STATE/'reprocess_report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
print('Rejected items are listed in',app.STATE/'rejected')
