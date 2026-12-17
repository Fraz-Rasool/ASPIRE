"""BM25, vector fusion and evidence reranking."""
from . import context as state
from .evidence_depth import body_word_count
from .context import Q, datetime, math, re, timedelta, timezone


def tokenize(t):return [w for w in re.findall(r'[a-z0-9]+',str(t).lower()) if len(w)>1 and w not in state.STOPWORDS]

state.tokenize = tokenize


def bm25_index(c):
 key=(c.name,c.count())
 if state._bm25['key']!=key:
  data=c.get(include=['documents','metadatas']);toks=[state.tokenize(d) for d in data['documents']];df={}
  for t in toks:
   for w in set(t):df[w]=df.get(w,0)+1
  state._bm25.update(key=key,ids=data['ids'],docs=data['documents'],metas=data['metadatas'],tf=[{w:t.count(w) for w in set(t)} for t in toks],lens=[len(t) for t in toks],df=df,avg=(sum(len(t) for t in toks)/max(len(toks),1)) or 1)
 return state._bm25

state.bm25_index = bm25_index


def matches(meta,where):return all(meta.get(k)==v for k,v in where.items())

state.matches = matches


def bm25_search(c,query,where,n,k1=1.5,b=0.75,keep=None,keep_text=None):
 ix=state.bm25_index(c);N=len(ix['ids']);terms=set(state.tokenize(query));scored=[]
 for i in range(N):
  if where and not state.matches(ix['metas'][i],where):continue
  if keep and not keep(ix['metas'][i]):continue
  tf=ix['tf'][i];s=0.0
  for w in terms:
   f=tf.get(w)
   if f:idf=math.log(1+(N-ix['df'][w]+.5)/(ix['df'][w]+.5));s+=idf*f*(k1+1)/(f+k1*(1-b+b*ix['lens'][i]/ix['avg']))
  if s>0 and (not keep_text or keep_text(ix['docs'][i],ix['metas'][i])):scored.append((s,i))
 scored.sort(reverse=True);return [(ix['ids'][i],ix['docs'][i],ix['metas'][i],s) for s,i in scored[:n]]

state.bm25_search = bm25_search


def search(q:state.Query,collection=None,as_of=None,days=365,allowed_sources=None):
 c=collection if collection is not None else state.collection()
 if c.count()==0:return {'evidence':[],'relevant_chunks':0,'distinct_documents':0,'distinct_publishers':0,'local_documents':0,'limited_evidence':True,'limited_local_evidence':True,'confidence_cap':.6,'retrieval':{'mode':'empty'}}
 where={}
 if q.domain:where['domain']=Q.norm_domain(q.domain)
 if q.geography:where['geography']=q.geography
 as_of=as_of or datetime.now(timezone.utc)
 cutoff=(as_of-timedelta(days=days)).isoformat()
 def recent(m):
  if allowed_sources is not None and m.get('source_id') not in allowed_sources:return False
  if m.get('published_at','unknown')!='unknown' and m['published_at']>as_of.isoformat():return False
  if m.get('evidence_category')=='synthetic' and not q.include_synthetic:return False
  return (q.include_background and m.get('background')) or (m.get('published_at','unknown')!='unknown' and m['published_at']>=cutoff)
 # Filter BEFORE taking the top-n: otherwise thousands of background chunks (PDFs, dataset profiles) fill the
 # candidate pool and are only removed afterwards, leaving dated evidence out (bug found in the final evaluation).
 vw=dict(where)
 if not q.include_background:vw['background']=False
 chroma_where={'$and':[{k:v} for k,v in vw.items()]} if len(vw)>1 else vw or None
 min_body=getattr(q,'min_body_words',0)
 excluded=set()
 lengths={}
 def enough_text(text,meta):
  key=(text,meta.get('title',''))
  if key not in lengths:lengths[key]=body_word_count(*key)
  if lengths[key]>=min_body:return True
  excluded.add((meta.get('document_id'),text))
  return False
 n=min(c.count(),300 if min_body else 150)
 r=c.query(query_embeddings=state.embed_query(q.text),n_results=n,**({'where':chroma_where} if chroma_where else {}))
 vec=[(i,t,m,1-d) for i,t,m,d in zip(r['ids'][0],r['documents'][0],r['metadatas'][0],r['distances'][0])]
 if min_body:vec=[(i,t,m,s) for i,t,m,s in vec if recent(m) and enough_text(t,m)]
 lex=state.bm25_search(c,q.text,where,n,keep=recent,**({'keep_text':enough_text} if min_body else {}))
 # Reciprocal rank fusion of the two rankings.
 pool={}
 for rank,(i,t,m,sim) in enumerate(vec):pool[i]={'id':i,'text':t,'metadata':m,'similarity':sim,'vector_rank':rank+1,'bm25_rank':None,'rrf':1/(60+rank+1)}
 for rank,(i,t,m,_) in enumerate(lex):
  e=pool.setdefault(i,{'id':i,'text':t,'metadata':m,'similarity':None,'vector_rank':None,'rrf':0});e['bm25_rank']=rank+1;e['rrf']+=1/(60+rank+1)
 cands=sorted((e for e in pool.values() if recent(e['metadata'])),key=lambda e:-e['rrf'])[:40]
 # Each business question receives its own BM25 shortlist. Reuse indexed
 # text and rerank the extra candidates against the question that found them.
 aspects={}
 for sub in dict.fromkeys(getattr(q,'subqueries',[])):
  if not sub.strip():continue
  ranked=state.bm25_search(c,sub[:300],where,3,keep=recent,keep_text=enough_text)
  for pos,(i,t,m,_) in enumerate(ranked):
   if min_body and not enough_text(t,m):continue
   e=pool.get(i) or dict(id=i,text=t,metadata=m,similarity=None,vector_rank=None,bm25_rank=pos+1)
   if not any(x['id']==i for x in cands):cands.append(e)
   aspects.setdefault(i,[]).append(sub[:300])
 ce=state.reranker()
 if ce and cands:
  scores=ce.predict([(q.text,e['text']) for e in cands])
  head=q.text.split(':',1)[0].strip()
  if ':' in q.text and len(head.split())>=3 and not aspects:
   scores=[max(a,b) for a,b in zip(scores,ce.predict([(head,e['text']) for e in cands]))]   # reranker scores long lists poorly; also score the main clause
  pairs=[(j,sub) for j,e in enumerate(cands) for sub in aspects.get(e['id'],[])][:32]
  if pairs:
   for (j,_),sc in zip(pairs,ce.predict([(sub,cands[j]['text']) for j,sub in pairs])): scores[j]=max(scores[j],sc)
  for e,sc in zip(cands,scores):e['rerank_score']=round(1/(1+math.exp(-float(sc))),4);e['relevant']=e['rerank_score']>=q.min_relevance
  cands.sort(key=lambda e:-e['rerank_score']);mode='hybrid+rerank'
 else:
  for e in cands:e['rerank_score']=None;e['relevant']=(e['similarity'] or 0)>=q.min_similarity
  mode='hybrid'
 out=[];per_document={}
 for e in cands:
  if not e['relevant'] and not q.include_below_threshold:continue
  did=e['metadata']['document_id']
  if per_document.get(did,0)>=2:continue
  per_document[did]=per_document.get(did,0)+1
  out.append({'text':e['text'],'metadata':e['metadata'],'similarity':None if e['similarity'] is None else round(e['similarity'],4),'bm25_rank':e['bm25_rank'],'vector_rank':e['vector_rank'],'rerank_score':e['rerank_score'],'relevant':e['relevant'], 'body_words':body_word_count(e['text'],e['metadata'].get('title',''))})
  if len(out)>=q.top_k:break
 rel=[x for x in out if x['relevant']]
 distinct=len({x['metadata']['document_id'] for x in rel})
 publishers=len({x['metadata'].get('publisher') or x['metadata']['source_id'] for x in rel})
 local=len({x['metadata']['document_id'] for x in rel if x['metadata'].get('geography')=='Pakistan'})
 limited=len(rel)<3;local_limited=(q.geography=='Pakistan' or 'pakistan' in q.text.lower()) and local<3
 return {'evidence':out,'relevant_chunks':len(rel),'distinct_documents':distinct,'distinct_publishers':publishers,'local_documents':local,
         'limited_evidence':limited,'limited_local_evidence':local_limited,'confidence_cap':.6 if limited or local_limited else None,
         'background_included':q.include_background,'excluded_short_candidates':len(excluded),'retrieval':{'mode':mode,'reranker':state.RERANKER if ce else None,'threshold':q.min_relevance if ce else q.min_similarity}}

state.search = search
