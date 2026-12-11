"""Approved source resolution and registry synchronization."""
from . import context as state
from .context import HTTPException, Header, Session, datetime, os, pd, select


def auth(x_api_key:str=Header(default='')):
 expected=os.environ.get('ASPIRE_API_KEY','')
 if not expected or not __import__('hmac').compare_digest(x_api_key,expected):raise HTTPException(401,'Invalid API key')

state.auth = auth


def source(sid):
 with Session(state.engine) as db:
  s=db.get(state.Source,sid)
  if not s:raise ValueError('Unregistered source')
  return dict(s.data)

state.source = source


def eligible(s):
 # Synthetic datasets may be indexed but are labelled and excluded from evidence unless a query asks for them.
 if not s.get('enabled') or s.get('evidence_category')=='unverified' or s.get('license_status') not in ['approved_summary','academic_pilot']:raise ValueError('Source is disabled, unverified, or awaiting permission review')

state.eligible = eligible


def local_file(s):
 p=(state.DATA/s['local_path']).resolve()
 if not p.is_relative_to(state.DATA) or not p.is_file():raise ValueError('Registered local path is outside dataset or missing')
 return p

state.local_file = local_file


def sync_registry():
 df=pd.read_excel(state.REGISTRY,sheet_name='Master Registry').astype(object).fillna('');seen=set()
 rows=[]
 for row in df.to_dict('records'):
  row={k:('' if pd.isna(v) else v.isoformat() if isinstance(v,datetime) else v.item() if hasattr(v,'item') else v) for k,v in row.items()};sid=str(row['source_id'])
  if sid in seen:raise ValueError('Duplicate source_id: '+sid)
  seen.add(sid);row['enabled']=str(row.get('enabled','')).lower() in ['true','1','yes'];rows.append(row)
 with state.gate,Session(state.engine) as db:
  for row in rows:
   existing=db.get(state.Source,row['source_id']);operational={k:v for k,v in existing.data.items() if k in ['last_health_check','health_status','consecutive_failures','last_ingested','last_job_status','last_collected','last_collect_attempt','last_collect_status','last_collect_items','collect_failures','last_collect_error']} if existing else {}
   db.merge(state.Source(id=row['source_id'],data={**row,**operational}))
  # Removed registry rows are disabled; their historical document records remain.
  for s in db.scalars(select(state.Source)):
   if s.id not in seen:s.data={**s.data,'enabled':False}
  db.commit()
 return {'sources':len(rows),'enabled':sum(r['enabled'] for r in rows)}

state.sync_registry = sync_registry
