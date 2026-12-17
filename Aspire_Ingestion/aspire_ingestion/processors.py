"""RSS, API, remote-file, PDF and table ingestion."""
from . import context as state
from .evidence_depth import body_word_count, normalized_title, MIN_BODY_WORDS
from .context import A, Q, Session, X, base64, httpx, json, os, pd, re, select, urlsplit


def process_text_item(s,title,text,url,publisher,published,raw,extra_meta=None,skip_gate=False,upgrade_document_id=None):
 """Shared path for RSS/API items and scraped pages: gate, near-duplicates, geography, type, chunking.
 skip_gate: statistics tables from an approved domain-specific API (numbers carry no topic keywords)."""
 if len(title+' '+text)<40:return {'added':0,'rejected':1,'reason':'too_short'}
 decision=state.relevance(s,title,text)
 if skip_gate and not decision['keep']:decision={**decision,'domain':Q.norm_domain(s.get('domain')) if Q.norm_domain(s.get('domain')) in Q.SUBDOMAINS else decision['domain'],'keep':True,'reason':'structured_api_table'}
 if not decision['keep']:
  state.log_rejection(s,title,url,decision);return {'added':0,'rejected':1,'reason':decision['reason']}
 dup=state.near_duplicate(title,published)
 # A reviewed, dated native excerpt can also supersede an empty RSS headline.
 reviewed=(extra_meta or {}).get('fulltext_source') in ('publisher_excerpt','abstract') and (extra_meta or {}).get('review_hash')
 if dup and not upgrade_document_id and body_word_count(text,title)>=(MIN_BODY_WORDS if reviewed else 120):
  with Session(state.engine) as db:
   prior=db.get(state.Document,dup)
   if prior and prior.data.get('content_kind')=='headline' and normalized_title(title)==normalized_title(prior.data.get('title','')) and str(published or '')[:10]==str(prior.data.get('published_at') or '')[:10]:
    upgrade_document_id=dup
 if dup and dup!=upgrade_document_id:return {'added':0,'duplicate':1,'near_duplicate_of':dup}
 geo,mentions=Q.detect_geography(title+' '+text)
 classified={**s,'domain':decision['domain']}
 extra={'subdomain':decision['subdomain'],'data_type':Q.data_type(title+' '+text),'evidence_geography':geo,'pakistan_mentions':mentions,
        'publisher':publisher,'publisher_country':Q.publisher_country(publisher,url,s),'relevance_score':decision['similarity'],
        'text_length':len(text),'content_kind':'article' if body_word_count(text,title)>=120 else 'summary' if body_word_count(text,title)>=MIN_BODY_WORDS else 'headline',**(extra_meta or {})}
 if upgrade_document_id:extra['supersedes_document_id']=upgrade_document_id
 body=(title+'. '+text) if text else title
 units=[{'page':0,'section':'','text':c,'kind':'text'} for c in state.chunks(body)] or [{'page':0,'section':'','text':body,'kind':'text'}]
 return state.add_document(classified,title,url,units,raw,published,False,extra)

state.process_text_item = process_text_item


def feed_identity(s,item):
 url=item.get('url') or item.get('link') or s.get('source_url','')
 title,publisher=Q.split_publisher(Q.html_to_text(item.get('title') or s['name']),url)
 return title,publisher or s.get('name',''),url


state.feed_identity = feed_identity


def publisher_page_allowed(source,url):
 try:
  item=urlsplit(url)
  home=urlsplit(source.get('source_url',''))
  return bool(source.get('enabled') and source.get('evidence_category') not in ('unverified','synthetic')
   and source.get('license_status')=='academic_pilot' and state._flag(source.get('fulltext_allowed'))
   and item.scheme=='https' and not (item.username or item.password or item.port)
   and home.hostname==item.hostname and item.hostname and 'google.' not in item.hostname)
 except ValueError:
  return False


state.publisher_page_allowed = publisher_page_allowed


def process_item(s,item):
 """One RSS/API item: fullest text, boilerplate removed, optional full article page, relevance gate."""
 title,publisher,url=feed_identity(s,item)
 text=Q.clean_text(Q.best_text(item))
 if publisher and text.endswith(publisher):text=text[:-len(publisher)].strip()  # Google News snippet = headline + publisher
 if text.lower().startswith(title.lower()):text=text[len(title):].strip(' .-')
 extra_meta={'fulltext_source':'feed'}
 # Full article page only where the team has confirmed the publisher's terms allow it (registry column).
 if body_word_count(text,title)<120 and publisher_page_allowed(s,url):
  try:
   page=X.html_extract(X.polite_get(url,strict=True),url)
   if page and normalized_title(page.get('title',''))==normalized_title(title):
    extracted=Q.clean_text(page['text'])
    if body_word_count(extracted,title)>body_word_count(text,title):
     text=extracted;extra_meta={'fulltext_source':'publisher_page'}
  except Exception as e:extra_meta={'fulltext_source':'feed','fulltext_error':str(e)[:120]}
 published=state.parse_published(item.get('published_at') or item.get('isoDate') or item.get('pubDate') or '')
 return state.process_text_item(s,title,text,url,publisher,published,json.dumps(item,default=str).encode(),extra_meta)

state.process_item = process_item


def process_html(s,item):
 """A web page collected by n8n (mode=html): {'url','html', optional 'title','published_at'}."""
 html=item.get('html') or '';url=item.get('url','')
 page=X.html_extract(html,url)
 if not page or len(page['text'])<200:return {'added':0,'rejected':1,'reason':'no_main_text'}
 title=Q.html_to_text(item.get('title') or page['title'] or s['name'])
 published=state.parse_published(item.get('published_at') or page['published_at'])
 if published and published<'2005':published=''   # extractor placeholder dates such as 2000-01-01
 return state.process_text_item(s,title,Q.clean_text(page['text']),url,page['publisher'] or s.get('name',''),published,html.encode('utf8',errors='replace'),{'fulltext_source':'web_page'})

state.process_html = process_html


def feed_items(xml):
 """RSS/Atom/RDF text fetched by n8n -> item dicts in the shape process_item expects (same fields as n8n's RSS node)."""
 import feedparser
 f=feedparser.parse(xml if isinstance(xml,(bytes,str)) else str(xml))
 if not f.entries and (f.bozo or not f.get('version')):raise ValueError('Not a valid RSS/Atom feed: '+str(f.get('bozo_exception','no feed elements'))[:120])
 out=[]
 for e in f.entries[:state.MAX_FEED_ITEMS]:
  content=max((c.get('value','') for c in e.get('content',[]) or []),key=len,default='')
  out.append({'title':e.get('title',''),'link':e.get('link',''),'content:encoded':content,'description':e.get('summary',''),
              'pubDate':e.get('published') or e.get('updated') or '','creator':e.get('author','')})
 return out

state.feed_items = feed_items


def max_items(s):
 """Per-source cap per collection run (registry column max_items), so a few large APIs cannot flood a domain."""
 try:return max(1,int(float(s.get('max_items'))))
 except (TypeError,ValueError):return state.MAX_ITEMS_DEFAULT.get(s.get('source_kind'),100)

state.max_items = max_items


def process_api(s,item):
 """mode=api: {'url','data'} where data is the API response (JSON object/array, or text for XML APIs)."""
 url=state.redact(item.get('url') or s.get('source_url',''));data=item.get('data')
 if isinstance(data,str):
  try:data=json.loads(data)
  except ValueError:pass
 if 'eutils.ncbi.nlm.nih.gov' in url and 'esearch' in url:   # esearch returns ids only: fetch titles (esummary)
  ids=A.pubmed_ids(data)
  if not ids:return [{'added':0,'rejected':1,'reason':'no_records'}]
  r=httpx.get('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi',params={'db':'pubmed','id':','.join(ids),'retmode':'json'},headers={'User-Agent':X.USER_AGENT},timeout=60);r.raise_for_status()
  data,url=r.json(),url
 if A.is_sdmx(data):return state.process_sdmx(s,url,data)
 name,records=A.to_records(url,data);records=records[:state.max_items(s)]
 if not records:return [{'added':0,'rejected':1,'reason':'no_records','adapter':name}]
 out=[]
 for rec in records:
  pub=state.parse_published(rec['published_at']);rec['url']=state.redact(rec['url'])
  host=urlsplit(rec['url'] or url).netloc
  res=state.process_text_item(s,rec['title'],Q.clean_text(rec['text']),rec['url'] or url,s.get('name','') or host,pub,json.dumps(rec,ensure_ascii=False).encode(),
                        {'fulltext_source':'api','api_adapter':name,'record_kind':rec['kind']},skip_gate=rec['kind']=='table')
  out.append({**res,'adapter':name})
 return out

state.process_api = process_api


def process_sdmx(s,url,text):
 """Official statistics in SDMX (PBS CPI): every value becomes a validated observation; a readable summary table is indexed."""
 series=A.parse_sdmx_cpi(text)
 if not series:return [{'added':0,'rejected':1,'reason':'no_records','adapter':'sdmx'}]
 did=state.digest((s['source_id']+state.digest(text.encode())+'sdmx-v1').encode());out=[]
 with Session(state.engine) as db:
  if not db.get(state.Document,did):
   n=0
   for se in series:
    unit=f"index ({se['base'].replace('/','-')}=100)" if se['kind']=='index' else 'CPI basket weight'
    for period,value in se['obs']:
     db.add(state.Observation(id=state.digest((did+se['indicator']+period).encode()),document_id=did,metric=('CPI index – ' if se['kind']=='index' else 'CPI weight – ')+se['group'],value=value,unit=unit,period=period,
       geography='Pakistan',data={'source_id':s['source_id'],'observation_type':'official_'+se['kind'],'mapping_status':'validated','sdmx_indicator':se['indicator'],'publisher':'Pakistan Bureau of Statistics'}));n+=1
   db.add(state.Document(id=did,source_id=s['source_id'],digest=state.digest(text.encode()),url=state.canonical(url),data={'title':'PBS CPI (SDMX)','observations':n,'pipeline_version':state.PIPELINE_VERSION,'content_kind':'official_statistics'}));db.commit()
   out.append({'added':0,'observations':n,'adapter':'sdmx'})
 for rec in A.sdmx_records(series,url):
  res=state.process_text_item(s,rec['title'],rec['text'],url,'Pakistan Bureau of Statistics',state.parse_published(rec['published_at']),json.dumps(rec).encode(),
                        {'fulltext_source':'api','api_adapter':'sdmx','record_kind':'table'},skip_gate=True)
  out.append({**res,'adapter':'sdmx'})
 return out

state.process_sdmx = process_sdmx


def bulk_filter(s):
 """parser_hint 'bulk_csv:<column>~<text>' -> (column, text): keep rows whose column contains text (case-insensitive).
 'bulk_csv' alone keeps the first PROFILE_ROWS rows. None: no bulk mapping configured."""
 m=re.match(r'bulk_csv(?::(\w+)~(.+))?$',str(s.get('parser_hint') or '').strip())
 return (m.group(1),m.group(2).strip().lower()) if m else None

state.bulk_filter = bulk_filter


def process_bulk(s,item):
 """mode=bulk: n8n queues the URL of a large CSV/TSV (optionally .gz); the backend streams it (too big for n8n),
 keeps the rows matching the registry filter, saves that subset under STATE_ROOT/bulk and profiles it like a dataset file."""
 import zlib,csv,itertools
 url=item.get('url') or s.get('source_url','');flt=state.bulk_filter(s)
 if flt is None:return {'added':0,'rejected':1,'reason':'needs_mapping'}
 col,needle=flt;TAB,NL,CR=chr(9),chr(10),chr(13)
 out_dir=state.STATE/'bulk';out_dir.mkdir(parents=True,exist_ok=True);dest=out_dir/(s['source_id']+'.tsv');part=out_dir/(s['source_id']+'.part')
 dec=zlib.decompressobj(16+zlib.MAX_WBITS) if url.lower().split('?')[0].endswith('.gz') else None
 header=None;sep=',';idx=None;kept=seen=size=0;buf=b''
 with httpx.stream('GET',url,headers={'User-Agent':X.USER_AGENT},follow_redirects=True,timeout=120) as r,open(part,'w',encoding='utf8',newline='') as f:
  r.raise_for_status()
  for chunk in itertools.chain(r.iter_bytes(1<<20),[None]):   # None = end: flush the last line
   if chunk is None:buf+=(dec.flush() if dec else b'')+NL.encode()
   else:
    size+=len(chunk)
    if size>state.BULK_MAX_BYTES:raise ValueError('bulk file larger than BULK_MAX_BYTES')
    buf+=dec.decompress(chunk) if dec else chunk
   lines=buf.split(NL.encode());buf=lines.pop()
   for raw in lines:
    line=raw.decode('utf8',errors='replace').rstrip(CR)
    if header is None:
     sep=TAB if TAB in line else ',';header=next(csv.reader([line],delimiter=sep))
     if col and col not in header:raise ValueError(f'filter column {col} not in file')
     idx=header.index(col) if col else None;f.write(TAB.join(header)+NL);continue
    seen+=1
    if needle and needle not in line.lower():continue          # cheap pre-check before parsing the row
    row=next(csv.reader([line],delimiter=sep),[])
    if idx is not None and (idx>=len(row) or needle not in row[idx].lower()):continue
    f.write(TAB.join(c.replace(TAB,' ') for c in row)+NL);kept+=1
   if not col and kept>=state.PROFILE_ROWS:break                     # no filter: a sample is enough
 if not kept:return {'added':0,'rejected':1,'reason':'no_matching_rows','rows_scanned':seen}
 os.replace(part,dest)
 label=f" (rows where {col} contains '{needle}')" if col else ' (sample)'
 geo='Pakistan' if needle=='pakistan' else s.get('geography','Unknown')
 res=state.profile_table({**s,'source_url':url,'name':str(s.get('name') or s['source_id'])+label,'geography':geo},dest)
 return {**res,'rows_scanned':seen,'rows_kept':kept,'bytes_downloaded':size,'adapter':'bulk'}

state.process_bulk = process_bulk


def process_remote_file(s,item):
 """mode=remote_file: {'url','content_b64','content_type'} downloaded by n8n. PDF or HTML; other formats need a mapping."""
 raw=base64.b64decode(item.get('content_b64') or '');url=item.get('url') or s.get('source_url','');ctype=str(item.get('content_type','')).lower()
 if not raw:return {'added':0,'rejected':1,'reason':'empty_download'}
 if len(raw)>state.MAX_REMOTE_BYTES:return {'added':0,'rejected':1,'reason':'too_large'}
 if raw.startswith(b'%PDF'):return state.process_pdf({**s,'source_url':url},raw)
 if 'html' in ctype or raw[:600].lstrip().lower().startswith((b'<!doctype html',b'<html')):
  return state.process_html(s,{'url':url,'html':raw.decode('utf8',errors='replace')})
 return {'added':0,'rejected':1,'reason':'needs_mapping','content_type':ctype}

state.process_remote_file = process_remote_file


def process_pdf(s,raw):
 if not raw.startswith(b'%PDF'):raise ValueError('Not a PDF')
 doc=X.pdf_extract(raw);tok=state.tokenizer();units=[]
 for sec in doc['sections']:
  for c in state.chunks(sec['text']):units.append({'page':sec['page_start'],'section':sec['heading_path'],'text':c,'kind':'text'})
 for t in doc['tables']:
  cap=(t['caption']+'\n') if t['caption'] else ''
  for part in X.table_chunks(t,tok,state.CHUNK_TOKENS):units.append({'page':t['page'],'section':t['heading_path'],'text':cap+part,'kind':'table'})
 if not units and doc['ocr_needed_pages']:raise ValueError(f"Scanned PDF: {len(doc['ocr_needed_pages'])} pages have no text layer; OCR required")
 geo=s.get('geography','Unknown') or 'Unknown'
 extra={'subdomain':str(s.get('subdomains','All') or 'All'),'data_type':'report','evidence_geography':geo,'publisher':s.get('name',''),
        'publisher_country':'Pakistan' if geo=='Pakistan' else 'Unknown','content_kind':'report','pages':doc['pages'],'tables_extracted':len(doc['tables']),
        'header_footer_lines_removed':doc['header_footer_lines_removed'],'ocr_needed_pages':len(doc['ocr_needed_pages'])}
 r=state.add_document(s,s['name'],s.get('source_url',''),units,raw,str(s.get('published_at','')),True,extra)
 if r.get('added'):r.update(tables=len(doc['tables']),sections=len(doc['sections']),ocr_needed_pages=doc['ocr_needed_pages'])
 return r

state.process_pdf = process_pdf


def read_tables(p):
 """Return [(sheet_name, DataFrame sample, total_rows)] for csv/tsv/dat/xlsx/parquet/json/jsonl (first PROFILE_ROWS rows)."""
 ext=p.suffix.lower()
 if ext in ('.xlsx','.xls'):
  out=[]
  for name,df in pd.read_excel(p,sheet_name=None,nrows=state.PROFILE_ROWS).items():
   if not df.dropna(how='all').empty:out.append((str(name),df,len(df)))
  return out
 if ext=='.parquet':
  import pyarrow.parquet as pq
  f=pq.ParquetFile(p);batch=next(f.iter_batches(batch_size=min(state.PROFILE_ROWS,20000)),None)
  return [('',batch.to_pandas() if batch is not None else pd.DataFrame(),f.metadata.num_rows)]
 if ext in ('.json','.jsonl'):
  try:df=pd.read_json(p,lines=ext=='.jsonl',nrows=state.PROFILE_ROWS) if ext=='.jsonl' else pd.read_json(p)
  except ValueError:df=pd.json_normalize(json.loads(p.read_text(encoding='utf8',errors='replace')))
  return [('',df.head(state.PROFILE_ROWS),len(df))]
 sep={'.tsv':'\t','.csv':','}.get(ext)          # other extensions (.dat): let pandas detect the delimiter
 for enc in ('utf-8','latin-1'):
  try:
   if sep:df=pd.read_csv(p,sep=sep,nrows=state.PROFILE_ROWS,encoding=enc,on_bad_lines='skip',low_memory=False)
   else:df=pd.read_csv(p,sep=None,engine='python',nrows=state.PROFILE_ROWS,encoding=enc,on_bad_lines='skip')
   break
  except UnicodeDecodeError:continue
 with open(p,'rb') as f:total=max(sum(1 for _ in f)-1,len(df))
 return [('',df,total)]

state.read_tables = read_tables


def is_text(col):return col.dtype==object or pd.api.types.is_string_dtype(col)

state.is_text = is_text


def pack_lines(lines,size=None):
 """Group lines into chunks by token count without re-tokenising the text (keeps numbers and case intact)."""
 size=size or state.CHUNK_TOKENS;tok=state.tokenizer();out=[];cur=[];n=0
 for l in lines:
  l=l[:3000];k=len(tok.encode(l,add_special_tokens=False))
  if cur and n+k>size:out.append('\n'.join(cur));cur=[];n=0
  cur.append(l);n+=k
 if cur:out.append('\n'.join(cur))
 return out

state.pack_lines = pack_lines


def column_profile(name,col):
 c=col.dropna();miss=round(100*(1-len(c)/max(len(col),1)),1);line=f'- {name}: '
 num=pd.to_numeric(c,errors='coerce') if state.is_text(c) else c
 if len(c) and pd.api.types.is_numeric_dtype(num) and num.notna().mean()>0.9 and not pd.api.types.is_bool_dtype(num):
  n=num.dropna();return line+f'numeric, min {n.min():,.4g}, median {n.median():,.4g}, mean {n.mean():,.4g}, max {n.max():,.4g}, missing {miss}%'
 if len(c) and state.is_text(c):
  d=pd.to_datetime(c.astype(str).head(500),errors='coerce',format='mixed')
  if d.notna().mean()>0.9 and c.astype(str).str.len().median()<=30:
   d=pd.to_datetime(c.astype(str).sample(min(len(c),5000),random_state=0),errors='coerce',format='mixed').dropna();return line+f'dates from {d.min():%Y-%m-%d} to {d.max():%Y-%m-%d}, missing {miss}%'
 s=c.astype(str);avg=s.str.len().mean() if len(s) else 0
 if avg>80:return line+f'free text (average {avg:.0f} characters), missing {miss}%'
 top=s.value_counts().head(8);return line+f'{s.nunique():,} distinct values, missing {miss}%; most common: '+', '.join(f'{k[:40]} ({v:,})' for k,v in top.items())

state.column_profile = column_profile


def profile_table(s,p):
 """Any tabular dataset file: index a profile (what it is, size, columns, value ranges, top categories, sample rows,
 sample texts) as one background 'dataset' document. Numbers become observations only with a reviewed mapping (PBS)."""
 h=state.file_sha256(p);title=str(s.get('name') or p.stem);units=[];profile={'file':p.name,'sha256':h,'tables':[]}
 for sheet,df,total in state.read_tables(p):
  for c in df.columns:                      # list/array/dict cells (parquet, json) -> text
   if df[c].dtype==object:df[c]=df[c].map(lambda v:v if v is None or isinstance(v,(str,int,float,bool)) else str(v.tolist() if hasattr(v,'tolist') else v))
  df=df.dropna(how='all').dropna(axis=1,how='all')
  if df.empty:continue
  label=f' (sheet {sheet})' if sheet else ''
  head=(f'Dataset{label}: {title}. Domain: {Q.norm_domain(s.get("domain"))}. Subdomains: {s.get("subdomains","")}. Geography: {s.get("geography","")}. '
        f'File {p.name}, {total:,} rows (profiled {len(df):,}), {df.shape[1]} columns: '+', '.join(map(str,df.columns[:60]))+'. '+str(s.get('notes',''))[:400])
  units.append({'page':0,'section':'Overview'+label,'text':head,'kind':'text'})
  for part in state.pack_lines([state.column_profile(str(c),df[c]) for c in df.columns[:80]]):units.append({'page':0,'section':'Columns'+label,'text':part,'kind':'text'})
  sample=df.iloc[:8,:10].map(lambda v:'' if pd.isna(v) else str(v)[:60].replace('|','/').replace('\n',' '))
  md='|'+'|'.join(str(c)[:40] for c in sample.columns)+'|\n|'+'|'.join('---' for _ in sample.columns)+'|\n'+'\n'.join('|'+'|'.join(r)+'|' for r in sample.values.tolist())
  units.append({'page':0,'section':'Sample rows'+label,'text':md,'kind':'table'})
  textcols=[c for c in df.columns if state.is_text(df[c]) and df[c].dropna().astype(str).str.len().mean()>80][:2]
  for c in textcols:
   texts=[t for t in df[c].dropna().astype(str).drop_duplicates().head(400) if 80<=len(t)<=1500][:12]
   if texts:
    for part in state.pack_lines(texts):units.append({'page':0,'section':f'Sample {c}'+label,'text':part,'kind':'text'})
  profile['tables'].append({'sheet':sheet,'rows':total,'columns':[str(c) for c in df.columns]})
 units=[u for u in units if u['text']]
 if not units:return {'added':0,'rejected':1,'reason':'empty_table'}
 geo=s.get('geography','Unknown') or 'Unknown'
 extra={'subdomain':str(s.get('subdomains','All') or 'All'),'data_type':'dataset','content_kind':'dataset_profile','evidence_geography':geo,'publisher':title,
        'publisher_country':'Pakistan' if geo=='Pakistan' else 'Unknown','file_sha256':h,'rows':sum(t['rows'] for t in profile['tables'])}
 r=state.add_document(s,title,s.get('source_url','') or 'file://'+p.name,units,json.dumps(profile).encode(),'',True,extra)
 if r.get('added'):r.update(rows=extra['rows'],tables=len(profile['tables']))
 return r

state.profile_table = profile_table


def process_textfile(s,p):
 """README / data dictionary / licence / source-list files that document the datasets (background documentation)."""
 text=Q.clean_text(p.read_text(encoding='utf8',errors='replace'))
 if len(text)<40:return {'added':0,'rejected':1,'reason':'too_short'}
 units=[{'page':0,'section':p.name,'text':c,'kind':'text'} for c in state.chunks(text)]
 geo=s.get('geography','Unknown') or 'Unknown'
 return state.add_document(s,str(s.get('name') or p.stem),'file://'+p.name,units,text.encode(),'',True,
   {'subdomain':str(s.get('subdomains','All') or 'All'),'data_type':'documentation','content_kind':'documentation','evidence_geography':geo,'publisher':str(s.get('name','')),'publisher_country':'Unknown'})

state.process_textfile = process_textfile


def ingest_table(s,p):
 """PBS SPI-style monthly price table (17 cities). Phase 4 reconciliation:
  * 'Value' is the price in one city; 'Average Price' is PBS's national 17-city average, repeated on every row.
  * For every item and month the city prices must average to the national figure within PBS_TOLERANCE (6%)
    and cover at least 15 of the 17 cities; then the item-month is 'validated', otherwise 'needs_review'.
  * City labels are normalised ('Islam-abad' -> 'Islamabad'); the item name is the most common description
    for its S. No (the source has PDF-extraction artifacts such as reordered words); the unit comes from the name."""
 if s.get('parser_hint')!='pbs_prices':raise ValueError('Table registered, but mapping requires review; no numbers indexed')
 df=pd.read_csv(p,dtype=str).drop_duplicates();required={'S. No','Description','Average Price','Cities','Month','Value'}
 if not required.issubset(df.columns):raise ValueError('PBS table columns missing: '+', '.join(sorted(required-set(df.columns))))
 raw=p.read_bytes();h=state.save_raw(raw,p.suffix);did=state.digest((s['source_id']+h+'pbs-reconciled-v2').encode())
 num=lambda v:pd.to_numeric(str(v).replace(',',''),errors='coerce')
 df['_value']=df['Value'].map(num);df['_avg']=df['Average Price'].map(num);df['_chg']=df['% Change'].map(num) if '% Change' in df else float('nan')
 df['_city']=df['Cities'].astype(str).str.replace('-','',regex=False).str.strip()
 def period(m):
  try:return state.parse_date(m)
  except ValueError:return ''
 df['_period']=df['Month'].map(period)
 bad=(df['_period']=='')|df['_value'].isna()|df['_avg'].isna()|(df['_value']<=0)|~df['S. No'].astype(str).str.strip().str.isdigit()
 rejected=int(bad.sum());df=df[~bad]
 names={sno:g['Description'].str.strip().value_counts().index[0] for sno,g in df.groupby('S. No')}
 checks={}
 for (sno,period),g in df.groupby(['S. No','_period']):
  avg=float(g['_avg'].iloc[0]);mean=float(g['_value'].mean());rel=abs(mean-avg)/avg if avg else 1.0
  checks[(sno,period)]={'national_average':avg,'city_mean':round(mean,2),'relative_difference':round(rel,4),'cities':int(g['_city'].nunique()),
                        'status':'validated' if rel<=state.PBS_TOLERANCE and g['_city'].nunique()>=15 else 'needs_review'}
 with Session(state.engine) as db:
  if db.get(state.Document,did):return {'duplicate':1,'added':0}
  for o in db.scalars(select(state.Observation).where(state.Observation.document_id!=did)):   # replace earlier unreconciled rows of this source
   if o.data.get('source_id')==s['source_id'] and o.data.get('mapping_status')=='provisional_requires_PBS_reconciliation':db.delete(o)
  count=0
  for idx,row in df.iterrows():
   sno=row['S. No'];item=names[sno];m=state.UNIT_RE.search(item);chk=checks[(sno,row['_period'])]
   db.add(state.Observation(id=state.digest((did+str(idx)).encode()),document_id=did,metric=item,value=float(row['_value']),unit='PKR per '+(m.group(1).strip() if m else 'unit as described'),
     period=row['_period'],geography=row['_city'],data={'source_id':s['source_id'],'row_number':int(idx)+2,'original':row[list(required)].fillna('').to_dict(),'observation_type':'city_price',
     'mapping_status':'validated' if chk['status']=='validated' else 'needs_review','reconciliation':chk,'spi_item_number':int(sno)}));count+=1
  for (sno,period),chk in checks.items():
   item=names[sno];m=state.UNIT_RE.search(item);g=df[(df['S. No']==sno)&(df['_period']==period)]
   db.add(state.Observation(id=state.digest((did+'national'+sno+period).encode()),document_id=did,metric=item,value=chk['national_average'],unit='PKR per '+(m.group(1).strip() if m else 'unit as described'),
     period=period,geography='Pakistan (17-city average)',data={'source_id':s['source_id'],'observation_type':'national_average','mapping_status':'validated' if chk['status']=='validated' else 'needs_review',
     'reconciliation':chk,'reported_change_pct':None if pd.isna(g['_chg'].iloc[0]) else float(g['_chg'].iloc[0]),'spi_item_number':int(sno)}));count+=1
  db.add(state.Document(id=did,source_id=s['source_id'],digest=h,url=s.get('source_url',''),data={'title':p.name,'rows':count,'rejected_rows':rejected,'mapping_status':'reconciled','pipeline_version':state.PIPELINE_VERSION,
     'item_months':len(checks),'item_months_validated':sum(c['status']=='validated' for c in checks.values())}));db.commit()
 v=sum(c['status']=='validated' for c in checks.values())
 return {'added':1,'observations':count,'rejected_rows':rejected,'items':len(names),'item_months':len(checks),'item_months_validated':v,'item_months_needs_review':len(checks)-v,'provisional':False}

state.ingest_table = ingest_table
