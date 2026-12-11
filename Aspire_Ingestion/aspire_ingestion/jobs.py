"""Durable ingestion queue and background worker lifecycle."""
from . import context as state
from .context import Session, asynccontextmanager, logging, select, threading


def execute_job(j):
 s=state.source(j.source_id);state.eligible(s);payload=j.payload;results=[]
 if payload.get('mode')=='file':
  p=state.local_file(s);ext=p.suffix.lower()
  if ext=='.pdf':results.append(state.process_pdf(s,p.read_bytes()))
  elif ext in state.TEXT_EXT:results.append(state.process_textfile(s,p))
  elif s.get('parser_hint')=='pbs_prices':results.append(state.ingest_table(s,p))
  else:results.append(state.profile_table(s,p))
 elif payload.get('mode')=='html':
  for item in payload.get('items',[]):results.append(state.process_html(s,item))
 elif payload.get('mode')=='feed':
  for item in payload.get('items',[]):
   for entry in state.feed_items(item.get('xml') or '')[:state.max_items(s)]:results.append(state.process_item(s,entry))
 elif payload.get('mode')=='api':
  for item in payload.get('items',[]):results.extend(state.process_api(s,item))
 elif payload.get('mode')=='remote_file':
  for item in payload.get('items',[]):results.append(state.process_remote_file(s,item))
 elif payload.get('mode')=='bulk':
  for item in payload.get('items',[]):results.append(state.process_bulk(s,item))
 else:
  for item in payload.get('items',[]):results.append(state.process_item(s,item))
 reasons={}
 for r in results:
  if r.get('rejected'):reasons[r['reason']]=reasons.get(r['reason'],0)+1
 return {'items':len(results),'added':sum(r.get('added',0) for r in results),'duplicates':sum(r.get('duplicate',0) for r in results),'rejected':sum(r.get('rejected',0) for r in results),'rejected_reasons':reasons,'details':results}

state.execute_job = execute_job


def work_once():
 with state.gate,Session(state.engine) as db:
  j=db.scalar(select(state.Job).where(state.Job.status=='queued').order_by(state.Job.created))
  if not j:return False
  j.status='running';db.commit();jid=j.id
  from types import SimpleNamespace
  j=SimpleNamespace(source_id=j.source_id,payload=j.payload)
 try:
  result=state.execute_job(j);status='completed'
 except Exception as e:logging.exception('Job %s failed',jid);result={'error':str(e)};status='failed'
 with Session(state.engine) as db:
  target=db.get(state.Job,jid);target.status=status;target.result=result;target.finished=state.now();s=db.get(state.Source,target.source_id)
  if s:s.data={**s.data,'last_job_status':status,**({'last_ingested':state.now()} if status=='completed' else {})}
  db.commit()
 return True

state.work_once = work_once


def worker():
 while not state.stop.is_set():
  if not state.work_once():state.stop.wait(1)

state.worker = worker


@asynccontextmanager
async def lifespan(app):
 with Session(state.engine) as db:
  for j in db.scalars(select(state.Job).where(state.Job.status=='running')):j.status='queued'
  db.commit()
 state.stop.clear();t=threading.Thread(target=state.worker,daemon=True);t.start();yield;state.stop.set();t.join(timeout=10)

state.lifespan = lifespan
