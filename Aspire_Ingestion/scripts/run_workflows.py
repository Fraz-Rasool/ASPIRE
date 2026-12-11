"""Run every Phase 3 n8n workflow once (n8n CLI) and wait for the backend jobs they queue."""
from pathlib import Path
import subprocess,json,time,datetime
import httpx

HOME=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(HOME));from scripts.setup_n8n import docker_exe
# --container NAME for an n8n container started outside this folder's compose.yaml
CONTAINER=sys.argv[sys.argv.index('--container')+1] if '--container' in sys.argv else ''
DOCKER=[docker_exe(),'exec','-i'] if CONTAINER else [docker_exe(),'compose','exec','-T']
N8N=[CONTAINER] if CONTAINER else ['n8n']
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
OUT=HOME/'runtime'/'workflow_runs'/stamp;OUT.mkdir(parents=True)
config=dict(line.split('=',1) for line in (HOME/'.env').read_text().splitlines() if '=' in line)
api=httpx.Client(base_url='http://127.0.0.1:8000',headers={'X-API-Key':config['ASPIRE_API_KEY']},timeout=180)
def get_jobs():
 r=api.get('/api/jobs');r.raise_for_status();return r.json()
health=api.get('/health');health.raise_for_status()
baseline={j['job_id'] for j in get_jobs()}
# Phase 3 workflows have fixed IDs (n8n/build_workflows.py). Collectors only pick sources that are due, so a
# second run soon after the first collects nothing new: that is expected.
ids={'WF-0 Registry Sync':'AspireWF00Regist','WF-2 Local Files':'AspireWF02LocalF','WF-1A RSS Collector':'AspireWF1ARssCol',
     'WF-1B API Collector':'AspireWF1BApiCol','WF-1C Remote Files':'AspireWF1CRemote','WF-1D Web Pages':'AspireWF1DWebPag',
     'WF-4 Source Health':'AspireWF04Health','WF-5 Daily Report':'AspireWF05Report'}
names=list(ids)
report={'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'workflows':[]}
for name in names:
 print('Running '+name,flush=True)
 command=DOCKER+['-e','N8N_RUNNERS_BROKER_PORT=5684']+N8N+['n8n','execute','--id='+ids[name],'--rawOutput']
 run=subprocess.run(command,cwd=HOME,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=240)
 log=run.stdout+'\n'+run.stderr;(OUT/(name+'.log')).write_text(log,encoding='utf8')
 execution=None
 statuses=__import__('re').findall(r'"status":\s*"(\w+)"',run.stdout)   # last one is the execution's own status
 status=statuses[-1] if statuses else 'unverified'
 entry={'name':name,'workflow_id':ids[name],'status':status,'exit_code':run.returncode}
 report['workflows'].append(entry)
 print(name+': '+str(status),flush=True)
 if run.returncode or status!='success':
  (OUT/'report.json').write_text(json.dumps(report,indent=2));raise RuntimeError('Workflow failed; inspect local log: '+name)
deadline=time.monotonic()+600
while True:
 jobs=[j for j in get_jobs() if j['job_id'] not in baseline]
 pending=[j for j in jobs if j['status'] in ['queued','running']]
 if not pending:break
 if time.monotonic()>deadline:print('Still '+str(len(pending))+' backend jobs running; they continue in the background. Check: Use-ASPIRE.ps1 -Action Report');break
 print('Waiting for '+str(len(pending))+' backend jobs',flush=True);time.sleep(5)
report['jobs']=jobs
report['totals']={'jobs':len(jobs),'completed':sum(j['status']=='completed' for j in jobs),'failed':sum(j['status']=='failed' for j in jobs),'documents_added':sum((j.get('result') or {}).get('added',0) for j in jobs),'duplicates_skipped':sum((j.get('result') or {}).get('duplicates',0) for j in jobs)}
report['finished_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
(HOME/'runtime'/'latest_workflow_run.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('RESULT '+json.dumps(report['totals']),flush=True)
print('REPORT '+str(OUT/'report.json'),flush=True)
if report['totals']['failed']:raise RuntimeError('One or more backend jobs failed')
