"""HTTP routes retaining the existing API contract."""
from . import context as state
from .context import Depends, HTTPException, Session, X, datetime, httpx, json, logging, select, timedelta, timezone, urlsplit, uuid


@state.app.get('/health')
def health():return {'status':'ok','embedding_provider':state.PROVIDER,'embedding_model':state.MODEL,'chunk_tokens':state.CHUNK_TOKENS,'reranker':state.RERANKER or None,'pipeline_version':state.PIPELINE_VERSION,'collection':state.COLLECTION,'database':state.engine.dialect.name}

state.health = health


@state.app.post('/api/registry/sync',dependencies=[Depends(state.auth)])
def sync():
 with state.gate:return state.sync_registry()

state.sync = sync


@state.app.get('/api/sources',dependencies=[Depends(state.auth)])
def sources(kind:str='',enabled:bool=True):
 with Session(state.engine) as db:return [s.data for s in db.scalars(select(state.Source)) if (not kind or s.data.get('source_kind')==kind) and (not enabled or s.data.get('enabled'))]

state.sources = sources


@state.app.post('/api/ingest',status_code=202,dependencies=[Depends(state.auth)])
def ingest(body:state.Ingest):
 try:state.eligible(state.source(body.source_id))
 except ValueError as e:raise HTTPException(422,str(e))
 if body.mode not in state.MODES:raise HTTPException(422,'Unknown mode')
 if body.mode!='file' and not body.items:
  state.mark_collected(body.source_id,'nothing_new');return {'job_id':None,'status':'nothing_new'}
 jid=str(uuid.uuid4());payload=body.model_dump()
 for item in payload['items']:
  if isinstance(item,dict) and item.get('url'):item['url']=state.redact(item['url'])   # never store API keys
 with state.gate,Session(state.engine) as db:db.add(state.Job(id=jid,source_id=body.source_id,status='queued',payload=payload,created=state.now()));db.commit()
 state.mark_collected(body.source_id,'queued',len(body.items))
 return {'job_id':jid,'status':'queued'}

state.ingest = ingest


@state.app.get('/api/sources/due',dependencies=[Depends(state.auth)])
def sources_due(kind:str,force:bool=False,limit:int=50,bulk:bool=False):
 """What n8n should collect now, for one source_kind. Disabled/unapproved sources never appear.
 bulk=true (REMOTE_FILE only): large data files with a 'bulk_csv' mapping, which the backend streams itself (mode=bulk)."""
 if kind not in state.KIND_MODE or kind=='LOCAL_FILE':raise HTTPException(422,'kind must be LIVE_RSS, LIVE_API, REMOTE_FILE or LIVE_WEB')
 at=datetime.now(timezone.utc);out=[];skipped={};bulk_ids=set()
 with Session(state.engine) as db:rows=[dict(s.data) for s in db.scalars(select(state.Source)) if s.data.get('source_kind')==kind and s.data.get('enabled')]
 for s in rows:
  try:state.eligible(s)
  except ValueError:skipped[s['source_id']]='not_approved';continue
  url,why=state.resolve_url(s)
  if why:skipped[s['source_id']]=why;continue
  if kind in ('LIVE_WEB','REMOTE_FILE') and s.get('local_path') and (state.DATA/str(s['local_path'])).is_file():
   skipped[s['source_id']]='covered_by_local_copy';continue      # the same file is in the dataset folder (ingested by WF-2)
  is_bulk=kind in ('LIVE_WEB','REMOTE_FILE') and bool(state.BULK_RE.search(url.lower()))
  if is_bulk:bulk_ids.add(s['source_id'])
  if is_bulk and (kind!='REMOTE_FILE' or state.bulk_filter(s) is None):skipped[s['source_id']]='needs_mapping (bulk data file)';continue
  if not force and not state.is_due(s,at):continue
  if is_bulk!=bulk:continue
  if kind in ('LIVE_WEB','REMOTE_FILE') and not X.allowed_by_robots(url):skipped[s['source_id']]='robots_disallow';continue
  out.append({'source_id':s['source_id'],'name':s.get('name',''),'source_kind':kind,'mode':'bulk' if is_bulk else state.KIND_MODE[kind],'url':url,'domain':s.get('domain',''),
              'link_pattern':str(s.get('link_pattern','') or ''),'max_links':int(float(s.get('max_links') or 15)),'refresh_hours':s.get('refresh_hours','')})
 with state.gate,Session(state.engine) as db:   # remember why a source is not collected (shown by /api/report); clear it once fixed
  for s in rows:
   if bulk and s['source_id'] not in bulk_ids:continue   # the bulk call only speaks for bulk files
   if not bulk and s['source_id'] in bulk_ids and s['source_id'] not in skipped:continue   # ...and the normal call leaves those alone
   src=db.get(state.Source,s['source_id']);why=skipped.get(s['source_id'],'')
   if src.data.get('collect_skip_reason','')!=why:src.data={**src.data,'collect_skip_reason':why}
  db.commit()
 return out[:max(1,min(limit,200))]

state.sources_due = sources_due


@state.app.post('/api/collect-log',dependencies=[Depends(state.auth)])
def collect_log(body:state.CollectLog):
 state.mark_collected(body.source_id,body.status,body.items,body.error);return {'ok':True}

state.collect_log = collect_log


@state.app.post('/api/web/links',dependencies=[Depends(state.auth)])
def web_links(body:state.Links):
 """Article links found by n8n on a listing page: keep same-site links that robots.txt allows and that are not stored yet."""
 try:s=state.source(body.source_id);state.eligible(s)
 except ValueError as e:raise HTTPException(422,str(e))
 site=urlsplit(state.resolve_url(s)[0] or '').netloc.lower().removeprefix('www.');out=[];seen=set()
 with Session(state.engine) as db:
  for u in body.urls:
   u=str(u).strip();c=state.canonical(u);key=c.replace('://www.','://',1)
   if not u.startswith(('http://','https://')) or key in seen or urlsplit(u).netloc.lower().removeprefix('www.')!=site:continue
   seen.add(key)
   if db.scalar(select(state.Document.id).where(state.Document.url.in_([c,key])).limit(1)):continue
   if not X.allowed_by_robots(u):continue
   out.append({'source_id':s['source_id'],'url':u})
   if len(out)>=body.max_links:break
 return out

state.web_links = web_links


@state.app.post('/api/alerts',dependencies=[Depends(state.auth)])
def add_alert(a:state.Alert):
 entry={'at':state.now(),**a.model_dump()};logging.warning('n8n alert: %s',entry)
 with (state.STATE/'alerts.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
 return {'ok':True}

state.add_alert = add_alert


@state.app.get('/api/alerts',dependencies=[Depends(state.auth)])
def alerts(limit:int=50):return state.read_alerts(min(max(limit,1),500))

state.alerts = alerts


@state.app.get('/api/report',dependencies=[Depends(state.auth)])
def report(hours:int=24):
 """Operations summary: jobs in the window per source, failing sources, documents per domain vs the SRS target."""
 since=(datetime.now(timezone.utc)-timedelta(hours=max(1,hours))).isoformat();per={}
 with Session(state.engine) as db:
  for j in db.scalars(select(state.Job).where(state.Job.created>=since)):
   r=j.result or {};e=per.setdefault(j.source_id,{'jobs':0,'completed':0,'failed':0,'queued_or_running':0,'added':0,'duplicates':0,'rejected':0})
   e['jobs']+=1;e['completed' if j.status=='completed' else 'failed' if j.status=='failed' else 'queued_or_running']+=1
   for k in ('added','duplicates','rejected'):e[k]+=int(r.get(k,0) or 0)
  srcs=[dict(s.data) for s in db.scalars(select(state.Source)) if s.data.get('enabled')]
 problems=[]
 for s in srcs:
  why=[w for w,bad in [('collect_failures>=3',int(s.get('collect_failures') or 0)>=3),('last_job_failed',s.get('last_job_status')=='failed'),
       ('health_check_failing',int(s.get('consecutive_failures') or 0)>=3),('skipped: '+str(s.get('collect_skip_reason')),bool(s.get('collect_skip_reason')) and s.get('collect_skip_reason')!='covered_by_local_copy')] if bad]
  if why:problems.append({'source_id':s['source_id'],'name':s.get('name',''),'issues':why,'last_error':s.get('last_collect_error','')})
 docs={}
 try:
  metas=state.collection().get(include=['metadatas'])['metadatas']
  for m in metas:docs.setdefault(m.get('domain','Unknown'),set()).add(m.get('document_id'))
 except Exception as e:logging.warning('coverage count failed: %s',e)
 lo,hi=state.COVERAGE_TARGET
 coverage={d:{'documents':len(ids),'target':f'{lo}-{hi}','status':'below_target' if len(ids)<lo else 'ok' if len(ids)<=hi else 'above_target'} for d,ids in sorted(docs.items())}
 return {'window_hours':hours,'since':since,'jobs_by_source':per,'totals':{k:sum(v[k] for v in per.values()) for k in ('jobs','completed','failed','added','duplicates','rejected')},
         'problem_sources':problems,'coverage':coverage,'alerts':state.read_alerts(20,since),'enabled_sources':len(srcs)}

state.report = report


@state.app.get('/api/jobs',dependencies=[Depends(state.auth)])
def jobs():
 with Session(state.engine) as db:return [{'job_id':j.id,'source_id':j.source_id,'status':j.status,'created':j.created,'result':j.result} for j in db.scalars(select(state.Job).order_by(state.Job.created.desc()).limit(100))]

state.jobs = jobs


@state.app.get('/api/jobs/{jid}',dependencies=[Depends(state.auth)])
def job(jid:str):
 with Session(state.engine) as db:
  j=db.get(state.Job,jid)
  if not j:raise HTTPException(404,'Job not found')
  return {'job_id':j.id,'status':j.status,'result':j.result}

state.job = job


@state.app.post('/api/retrieve',dependencies=[Depends(state.auth)])
def retrieve(q:state.Query):
 with state.gate:return state.search(q)

state.retrieve = retrieve


@state.app.get('/api/observations',dependencies=[Depends(state.auth)])
def observations(metric:str,period:str='',geography:str='',limit:int=100,include_provisional:bool=False):
 with Session(state.engine) as db:
  stmt=select(state.Observation).where(state.Observation.metric.ilike('%'+metric+'%'))
  if period:stmt=stmt.where(state.Observation.period==period)
  if geography:stmt=stmt.where(state.Observation.geography==geography)
  return [{'metric':o.metric,'value':o.value,'unit':o.unit,'period':o.period,'geography':o.geography,'provenance':o.data} for o in db.scalars(stmt) if include_provisional or o.data.get('mapping_status')=='validated'][:min(max(limit,1),500)]

state.observations = observations


@state.app.post('/api/health-check',dependencies=[Depends(state.auth)])
def check_sources():
 result=[]
 with Session(state.engine) as db:rows=[s.data for s in db.scalars(select(state.Source)) if s.data.get('enabled')]
 for s in rows:
  try:
   if s['source_kind']=='LOCAL_FILE':state.local_file(s);status='file_exists'
   else:
    with httpx.Client(timeout=20,follow_redirects=True) as h:
     with h.stream('GET',s['source_url']) as r:status=str(r.status_code)
   result.append({'source_id':s['source_id'],'status':status})
  except Exception as e:result.append({'source_id':s['source_id'],'status':'failed','error':str(e)})
 checked=state.now()
 with Session(state.engine) as db:
  for entry in result:
   s=db.get(state.Source,entry['source_id']);ok=entry['status']=='file_exists' or entry['status'].startswith('2');s.data={**s.data,'last_health_check':checked,'health_status':entry['status'],'consecutive_failures':0 if ok else int(s.data.get('consecutive_failures',0))+1}
  db.commit()
 with (state.STATE/'health_checks.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps({'checked':checked,'results':result})+'\n')
 return result

state.check_sources = check_sources
