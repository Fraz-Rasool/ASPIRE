"""Evidence relevance, deduplication and document persistence."""
from . import context as state
from .context import Q, Session, X, datetime, json, pd, re, select, timezone


def prototype_vectors():
 if state._prototypes is None:
  protos=Q.prototypes();state._prototypes=(protos,state.embed([desc for _,_,desc in protos]))
 return state._prototypes

state.prototype_vectors = prototype_vectors


def relevance(s,title,text):
 """Decide whether an item is business evidence for its domain. Returns a dict with keep/reason
 and the chosen domain, subdomain and score. Domain-specific feeds keep their domain; cross-domain
 feeds (e.g. Dawn Business) are assigned the best-matching domain."""
 src_domain=Q.norm_domain(s.get('domain'));fixed=src_domain in Q.SUBDOMAINS
 combined=(title+'. '+text)[:2000];head=(title+'. '+text[:400])
 protos,vectors=state.prototype_vectors();v=state.embed([combined])[0]
 kw=Q.keyword_scores(combined,src_domain if fixed else None)
 best=None
 for (d,sub,_),pv in zip(protos,vectors):
  if fixed and d!=src_domain:continue
  sim=sum(a*b for a,b in zip(v,pv));hits=kw.get((d,sub),0);score=sim+0.04*min(hits,4)
  if best is None or score>best['rank']:best={'domain':d,'subdomain':sub,'similarity':round(sim,4),'keyword_hits':hits,'rank':score}
 domain_hits=sum(n for (d,_),n in kw.items() if d==best['domain']);off=Q.is_off_topic(head)
 best['domain_keyword_hits']=domain_hits;best['off_topic_hits']=off
 sim=best['similarity'];kind='cross_domain' if not fixed else 'search_feed' if 'news.google.' in str(s.get('source_url','')) else 'trade_feed'
 best['feed_kind']=kind
 if off and domain_hits<2:keep,reason=False,'off_topic'
 elif sim>=state.GATE['alone']:keep,reason=True,'similarity'
 elif kind=='trade_feed' and (sim>=state.GATE['trade_alone'] or (domain_hits and sim>=state.GATE['trade_keywords']) or (domain_hits>=5 and sim>=state.GATE['trade_strong'])):keep,reason=True,'trade_feed'
 elif kind=='search_feed' and domain_hits and sim>=state.GATE['search_keywords']:keep,reason=True,'keywords+similarity'
 elif kind=='cross_domain' and ((domain_hits and sim>=state.GATE['cross_keywords']) or (domain_hits>=3 and sim>=state.GATE['cross_strong'])):keep,reason=True,'keywords+similarity'
 elif not domain_hits:keep,reason=False,'no_domain_keywords'
 else:keep,reason=False,'low_similarity'
 best.pop('rank');best.update(keep=keep,reason=reason);return best

state.relevance = relevance


def log_rejection(s,title,url,decision):
 d=state.STATE/'rejected';d.mkdir(exist_ok=True)
 with (d/(datetime.now(timezone.utc).strftime('%Y-%m-%d')+'.jsonl')).open('a',encoding='utf8') as f:
  f.write(json.dumps({'at':state.now(),'source_id':s.get('source_id'),'title':title,'url':url,**decision},ensure_ascii=False)+'\n')

state.log_rejection = log_rejection


def save_raw(b,suffix):
 h=state.digest(b);p=state.STATE/'raw'/h[:2]/(h+suffix);p.parent.mkdir(parents=True,exist_ok=True)
 if not p.exists():p.write_bytes(b)
 return h

state.save_raw = save_raw


def is_duplicate(did,content_hash):
 with Session(state.engine) as db:
  if db.get(state.Document,did):return True
  stmt=select(state.Document.id).where(state.Document.data['content_hash'].as_string()==content_hash,state.Document.data['pipeline_version'].as_string()==state.PIPELINE_VERSION).limit(1)
  return db.scalar(stmt) is not None

state.is_duplicate = is_duplicate


def title_key(title):return sorted({w for w in re.findall(r'[a-z0-9]+',title.lower()) if len(w)>2 and w not in state.STOPWORDS})

state.title_key = title_key


def near_duplicate(title,published):
 """Same story republished (Google News repeats, FoodNavigator vs FoodNavigator-Asia): headline token
 overlap >= 0.8 with an already stored item from the last 14 days."""
 key=set(state.title_key(title))
 if len(key)<4:return None
 with Session(state.engine) as db:
  stmt=select(state.Document).where(state.Document.data['pipeline_version'].as_string()==state.PIPELINE_VERSION,state.Document.data['content_kind'].as_string()!='report')
  for d in db.scalars(stmt):
   other=set(d.data.get('title_key') or [])
   if len(other)>=4 and len(key&other)/len(key|other)>=0.8:
    try:
     if published and d.data.get('published_at') and abs((pd.to_datetime(published)-pd.to_datetime(d.data['published_at'])).days)>14:continue
    except Exception:pass
    return d.id
 return None

state.near_duplicate = near_duplicate


def add_document(s,title,url,units,raw,published='',background=False,extra=None):
 """units: [{'page','section','text','kind'}] already chunked. extra: metadata added to every chunk."""
 extra=extra or {}
 h=state.save_raw(raw,'.bin');content_hash=state.digest((title+'\n'+'\n'.join(u['text'] for u in units)).encode());did=state.digest((s['source_id']+h+state.MODEL+state.PIPELINE_VERSION).encode());texts=[];metas=[];ids=[];dropped=0
 if state.is_duplicate(did,content_hash):return {'added':0,'duplicate':1}
 geo=extra.get('evidence_geography',s.get('geography','Unknown')) or 'Unknown'
 base={'source_id':s['source_id'],'document_id':did,'domain':Q.norm_domain(s['domain']),'geography':geo,'source_url':url,'title':title,'published_at':published or 'unknown','background':bool(background),'evidence_category':s['evidence_category'],'pipeline_version':state.PIPELINE_VERSION,**{k:v for k,v in extra.items() if isinstance(v,(str,int,float,bool))}}
 for i,u in enumerate(units):
  if u.get('kind','text')=='text' and u.get('page') and Q.chunk_is_noise(u['text']):dropped+=1;continue  # contents pages, reference lists, number grids
  meta={**base,'page':u.get('page',0),'section':u.get('section',''),'chunk_kind':u.get('kind','text')}
  ids.append(f'{did}-p{meta["page"]}-c{i}');texts.append(X.context_header(meta)+' '+title[:90]+'\n'+u['text']);metas.append(meta)
 if not texts:raise ValueError('No extractable text; OCR/manual review required')
 c=state.collection()
 for i in range(0,len(ids),32):c.upsert(ids=ids[i:i+32],documents=texts[i:i+32],embeddings=state.embed(texts[i:i+32]),metadatas=metas[i:i+32])
 with Session(state.engine) as db:
  db.add(state.Document(id=did,source_id=s['source_id'],digest=h,url=state.canonical(url),data={'title':title,'title_key':state.title_key(title),'content_hash':content_hash,'pipeline_version':state.PIPELINE_VERSION,'published_at':published,'background':background,'chunks':len(ids),'noise_chunks_dropped':dropped,'created':state.now(),'embedding_model':state.MODEL,**{k:v for k,v in extra.items() if isinstance(v,(str,int,float,bool,list))}}));db.commit()
 return {'added':1,'chunks':len(ids),'noise_chunks_dropped':dropped,'document_id':did,'duplicate':0}

state.add_document = add_document
