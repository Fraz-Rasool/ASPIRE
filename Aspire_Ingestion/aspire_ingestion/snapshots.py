"""Versioned evidence exports and implementation manifests."""
from . import context as state
from .context import Depends, HTTPException, Path, Session, json, re, select, shutil


@state.app.post('/api/snapshots/{name}',dependencies=[Depends(state.auth)])
def snapshot(name:str):
 if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}',name):raise HTTPException(422,'Invalid snapshot name')
 with state.gate:
  with Session(state.engine) as db:
   if db.scalar(select(state.Job).where(state.Job.status.in_(['queued','running']))):raise HTTPException(409,'Wait for all jobs to finish')
   target=state.STATE/'snapshots'/name
   if target.exists():raise HTTPException(409,'Snapshot already exists')
   target.mkdir(parents=True);tables={m.__tablename__:[{col.name:getattr(o,col.name) for col in m.__table__.columns} for o in db.scalars(select(m))] for m in [state.Source,state.Job,state.Document,state.Observation]}
  (target/'database.json').write_text(json.dumps(tables,default=str));c=state.collection();data=c.get(include=['documents','metadatas','embeddings']);data['embeddings']=data['embeddings'].tolist() if hasattr(data['embeddings'],'tolist') else data['embeddings'];(target/'vectors.json').write_text(json.dumps(data,default=str));shutil.copy2(state.REGISTRY,target/'registry.xlsx')
  if (state.STATE/'raw').exists():shutil.copytree(state.STATE/'raw',target/'raw')
  manifest={'name':name,'created':state.now(),'embedding_model':state.MODEL,'pipeline_version':state.PIPELINE_VERSION,'collection':state.COLLECTION,'chunk_tokens':state.CHUNK_TOKENS,'overlap_tokens':state.OVERLAP_TOKENS,'evidence_cutoff':state.now(),'purpose':'ingestion_pilot_not_final_evaluation','files':{str(p.relative_to(target)):state.digest(p.read_bytes()) for p in target.rglob('*') if p.is_file()}}
  manifest['implementation_sha256']=state.digest(Path((state.HOME / 'app.py')).read_bytes());manifest['quality_sha256']=state.digest((state.HOME/'quality.py').read_bytes())
  manifest['relevance_gate']=state.GATE
  manifest['retrieval']={'mode':'vector+bm25 (RRF) then cross-encoder rerank','reranker':state.RERANKER or None,'rerank_min':state.RERANK_MIN,'max_chunks_per_document':2,'vector_only_min_similarity':.55,'recency_days':365};manifest['embedding_dimensions']=state.embedding_dimensions();manifest['embedding_provider']=state.PROVIDER;manifest['query_prefix']=state.QUERY_PREFIX
  shutil.copy2(Path((state.HOME / 'app.py')),target/'app.py');shutil.copy2(state.HOME/'quality.py',target/'quality.py');shutil.copy2(state.HOME/'extract.py',target/'extract.py');manifest['files']['extract.py']=state.digest((state.HOME/'extract.py').read_bytes());shutil.copy2(state.HOME/'api_adapters.py',target/'api_adapters.py');manifest['files']['api_adapters.py']=state.digest((state.HOME/'api_adapters.py').read_bytes());manifest['files']['app.py']=manifest['implementation_sha256'];manifest['files']['quality.py']=manifest['quality_sha256']
  # Include the modular implementation as well as the compatible entry points.
  # Existing snapshots are left intact. Every new snapshot remains self-contained.
  package = state.HOME / 'aspire_ingestion'
  for implementation in package.glob('*.py'):
   relative = Path('aspire_ingestion') / implementation.name
   destination = target / relative
   destination.parent.mkdir(parents=True, exist_ok=True)
   shutil.copy2(implementation, destination)
   manifest['files'][str(relative)] = state.digest(destination.read_bytes())
  manifest['quality_module_sha256'] = state.digest((package / 'quality.py').read_bytes())
  manifest['implementation_package_sha256'] = state.digest(json.dumps(
   {key: value for key, value in manifest['files'].items() if key.startswith('aspire_ingestion')},
   sort_keys=True,
  ).encode())
  (target/'manifest.json').write_text(json.dumps(manifest,indent=2));return manifest

state.snapshot = snapshot
