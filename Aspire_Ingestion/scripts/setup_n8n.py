"""Install the ASPIRE n8n workflows into a running n8n Docker container (run from the Aspire_Ingestion folder).

  .\\.venv\\Scripts\\python.exe setup_n8n.py                    # n8n from this folder's compose.yaml (service "n8n")
  .\\.venv\\Scripts\\python.exe setup_n8n.py --container n8n    # an n8n container started some other way
  .\\.venv\\Scripts\\python.exe setup_n8n.py --no-activate

1. Creates/updates the n8n credential "ASPIRE API key" (Header Auth: X-API-Key = ASPIRE_API_KEY from .env).
   The key goes straight into n8n's encrypted credential store; it is never written into a workflow file.
2. Imports every n8n/WF-*.json (fixed workflow IDs, so re-running updates them instead of duplicating).
3. Publishes (activates) the scheduled workflows and restarts n8n so the schedules start.
"""
import subprocess,json,sys,argparse,shutil,os
from pathlib import Path

HOME=Path(__file__).resolve().parents[1]
SCHEDULED=['AspireWF00Regist','AspireWF1ARssCol','AspireWF1BApiCol','AspireWF1CRemote','AspireWF1DWebPag','AspireWF04Health','AspireWF05Report']
ERROR_WF='AspireWFEErrors0'

def docker_exe():
    exe=shutil.which('docker')
    for p in [os.path.expandvars(r'%ProgramFiles%\Docker\Docker\resources\bin\docker.exe'),os.path.expandvars(r'%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe')]:
        if not exe and Path(p).exists():exe=p
    if not exe:sys.exit('docker not found: start Docker Desktop (and add it to PATH)')
    return exe

class N8n:
    def __init__(self,container):
        self.docker=docker_exe();self.container=container
    def run(self,args,input=None,check=True):
        r=subprocess.run([self.docker,*args],cwd=HOME,input=input,capture_output=True,text=True,encoding='utf8',errors='replace')
        if check and r.returncode:sys.exit(f"Failed: docker {' '.join(args[:6])}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
        return r
    def exec(self,*args,input=None,check=True):
        target=['exec','-i',self.container] if self.container else ['compose','exec','-T','n8n']
        return self.run(target+list(args),input=input,check=check)
    def n8n(self,*args,check=True):return self.exec('n8n',*args,check=check)
    def put(self,path,text):self.exec('sh','-c',f'umask 077 && cat > {path}',input=text)
    def restart(self):self.run(['restart',self.container] if self.container else ['compose','restart','n8n'])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--no-activate',action='store_true')
    ap.add_argument('--container',default='',help='name of a running n8n container (default: compose service "n8n" in this folder)')
    a=ap.parse_args()
    env=dict(l.split('=',1) for l in (HOME/'.env').read_text(encoding='utf8').splitlines() if '=' in l and not l.lstrip().startswith('#'))
    key=env.get('ASPIRE_API_KEY','').strip()
    if not key:sys.exit('ASPIRE_API_KEY missing in .env')
    n=N8n(a.container)
    v=n.n8n('--version',check=False)
    if v.returncode:sys.exit('n8n container is not running. Start it first (docker compose up -d, or Docker Desktop).\n'+v.stderr[-500:])
    print('n8n version',v.stdout.strip().splitlines()[-1])

    cred=[{'id':'AspireApiKey0001','name':'ASPIRE API key','type':'httpHeaderAuth','data':{'name':'X-API-Key','value':key}}]
    n.put('/tmp/aspire-cred.json',json.dumps(cred))
    try:n.n8n('import:credentials','--input=/tmp/aspire-cred.json');print('credential "ASPIRE API key" ready')
    finally:n.exec('rm','-f','/tmp/aspire-cred.json',check=False)

    files=sorted((HOME/'n8n').glob('WF-*.json'),key=lambda p:(not p.name.startswith('WF-E'),p.name))   # error workflow first
    for p in files:
        n.put('/tmp/aspire-wf.json',p.read_text(encoding='utf8'))
        n.n8n('import:workflow','--input=/tmp/aspire-wf.json');print('imported',p.name)
    n.exec('rm','-f','/tmp/aspire-wf.json',check=False)

    if not a.no_activate:
        for wid in [ERROR_WF]+SCHEDULED:
            r=n.n8n('publish:workflow','--id='+wid,check=False)                              # n8n 2.x / 3.x
            if r.returncode:r=n.n8n('update:workflow','--id='+wid,'--active=true',check=False)  # n8n 1.x
            print(('activated ' if not r.returncode else 'could not activate ')+wid+('' if not r.returncode else ': '+(r.stderr or r.stdout).strip()[-300:]))
        n.restart();print('n8n restarted: schedules are live.')
    print('Done. Open n8n in the browser to see the ASPIRE workflows. Old pilot workflows can be archived there.')

if __name__=='__main__':main()
