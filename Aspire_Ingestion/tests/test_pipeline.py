import os,tempfile,json
os.environ['STATE_ROOT']=tempfile.mkdtemp(prefix='aspire-tests-');os.environ['DATABASE_URL']='sqlite:///'+os.environ['STATE_ROOT'].replace('\\','/')+'/test.db';os.environ['ASPIRE_API_KEY']='unit-test-key'
import app
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
client=TestClient(app.app);headers={'X-API-Key':'unit-test-key'}
def test_auth_required():assert client.post('/api/registry/sync').status_code==401
def test_registry_sync_idempotent():
 a=client.post('/api/registry/sync',headers=headers);b=client.post('/api/registry/sync',headers=headers);assert a.status_code==200;assert a.json()==b.json()
def test_unverified_blocked_synthetic_flagged(isolated_queue):
 # Unverified sources never enter; synthetic datasets may be indexed but are excluded from evidence by default (search).
 with Session(app.engine) as db:
  db.merge(app.Source(id='unverified',data={'source_id':'unverified','enabled':True,'evidence_category':'unverified','license_status':'academic_pilot'}))
  db.merge(app.Source(id='synthetic',data={'source_id':'synthetic','enabled':True,'evidence_category':'synthetic','license_status':'academic_pilot'}));db.commit()
 assert client.post('/api/ingest',headers=headers,json={'source_id':'unverified'}).status_code==422
 assert client.post('/api/ingest',headers=headers,json={'source_id':'synthetic','items':[]}).status_code==202
def test_path_traversal_rejected():
 try:app.local_file({'local_path':'../ASPIRE_Ingestion/.env'})
 except ValueError:return
 assert False,'Traversal was accepted'
def test_date_and_dedup_rules():
 assert app.parse_date('4/1/2023')=='2023-04';assert app.parse_date('January 2024')=='2024-01';assert app.canonical('https://example.org/x?utm_source=a&year=2026')=='https://example.org/x?year=2026'
def test_durable_job_failure():
 with Session(app.engine) as db:db.merge(app.Source(id='missing',data={'source_id':'missing','enabled':True,'evidence_category':'real','license_status':'academic_pilot','local_path':'missing.pdf'}));db.commit()
 response=client.post('/api/ingest',headers=headers,json={'source_id':'missing','mode':'file'});assert response.status_code==202
 assert app.work_once();result=client.get('/api/jobs/'+response.json()['job_id'],headers=headers).json();assert result['status']=='failed';assert 'missing' in result['result']['error']
def test_invalid_snapshot_name():assert client.post('/api/snapshots/invalid.name',headers=headers).status_code==422
def test_provisional_numbers_are_opt_in():
 with Session(app.engine) as db:db.merge(app.Observation(id='test-zero',document_id='review',metric='Test raw value',value=0,unit='unknown',period='2023-01',geography='Unknown',data={'mapping_status':'provisional_requires_PBS_reconciliation'}));db.commit()
 assert client.get('/api/observations',headers=headers,params={'metric':'Test raw value'}).json()==[]
 r=client.get('/api/observations',headers=headers,params={'metric':'Test raw value','include_provisional':'true'}).json();assert r[0]['value']==0
def test_snapshot_rejects_pending_jobs():
 with Session(app.engine) as db:db.add(app.Job(id='pending-for-snapshot',source_id='test',status='queued',payload={},created=app.now()));db.commit()
 assert client.post('/api/snapshots/pending-test',headers=headers).status_code==409
