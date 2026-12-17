"""Document extraction and chunking for ASPIRE (Phase 2).

PDF (PyMuPDF):
  * reads text blocks with their font size and position, not one flat string per page
  * removes running headers/footers (lines repeated in the top/bottom margin of many pages) and page numbers
  * re-joins words hyphenated across line breaks
  * detects headings from font size / bold so chunks carry a section path ("3 Market > 3.2 Skincare")
  * extracts tables separately as markdown (page.find_tables) and keeps their text out of the prose
  * flags pages with no text layer (scanned) for OCR instead of silently returning nothing
HTML (trafilatura): main article text, title, date and site name, without menus, ads or footers.
Chunking: sentence-packed chunks of about CHUNK_TOKENS tokens with overlap, never crossing a section.
"""
import re,io,time,collections,statistics,threading
from urllib.parse import urlsplit
from urllib import robotparser
from . import quality as Q

USER_AGENT='ASPIRE-FYP-research/1.0 (academic project; contact via project supervisor)'

# ------------------------------------------------------------------ PDF
def _norm_margin(text):
    return re.sub(r'\d+','#',re.sub(r'\s+',' ',text.lower())).strip()

def _dehyphenate(lines):
    out=''
    for ln in lines:
        ln=ln.strip()
        if not ln:continue
        if out.endswith('-') and ln[:1].islower():out=out[:-1]+ln
        elif out:out+=' '+ln
        else:out=ln
    return out

def _inside(b,t,frac=0.5):
    x0,y0,x1,y1=b;tx0,ty0,tx1,ty1=t
    ix=max(0,min(x1,tx1)-max(x0,tx0));iy=max(0,min(y1,ty1)-max(y0,ty0))
    area=max((x1-x0)*(y1-y0),1)
    return ix*iy/area>=frac

def clean_table(rows):
    """Tidy a PyMuPDF table: merged cells repeated across columns, 'ColN' placeholder headers,
    <br> line breaks, empty rows/columns. Returns markdown or '' if nothing useful is left."""
    rows=[[re.sub(r'\s+',' ',str(c or '').replace('<br>',' ')).strip().strip('*') for c in r] for r in rows]
    if not rows:return ''
    rows=[['' if re.fullmatch(r'Col\d+',c) else c for c in r] for r in rows]
    for r in rows:                                   # merged cell repeated in neighbouring columns
        for j in range(len(r)-1,0,-1):
            if r[j] and r[j]==r[j-1]:r[j]=''
    width=max(len(r) for r in rows);rows=[r+['']*(width-len(r)) for r in rows]
    keep=[j for j in range(width) if any(r[j] for r in rows)]
    rows=[[r[j] for j in keep] for r in rows if any(r[j] for j in keep)]
    if len(rows)<2 or len(keep)<2:return ''
    head='|'+'|'.join(c.replace('|','/') for c in rows[0])+'|';sep='|'+'|'.join('---' for _ in keep)+'|'
    return '\n'.join([head,sep]+['|'+'|'.join(c.replace('|','/') for c in r)+'|' for r in rows[1:]])

def pdf_extract(raw,find_tables=True):
    import pymupdf as fitz
    doc=fitz.open(stream=raw,filetype='pdf');pages=[];margin_counts=collections.Counter();sizes=[]
    for pno,page in enumerate(doc,1):
        h=page.rect.height or 1;d=page.get_text('dict');tables=[]
        if find_tables:
            try:
                for t in page.find_tables().tables:
                    if t.row_count>=2 and t.col_count>=2:tables.append(t)
            except Exception:pass
        tboxes=[tuple(t.bbox) for t in tables];blocks=[]
        for b in d.get('blocks',[]):
            if b.get('type')!=0:continue
            lines=[]
            for l in b.get('lines',[]):
                spans=[s for s in l.get('spans',[]) if s.get('text','').strip()]
                if not spans:continue
                text=''.join(s['text'] for s in spans).strip()
                size=max(s['size'] for s in spans);bold=all((s.get('flags',0)&16) or 'bold' in s.get('font','').lower() for s in spans)
                lines.append({'text':text,'size':size,'bold':bold,'bbox':l['bbox']})
                sizes.extend([size]*len(text))
            if not lines:continue
            bbox=b['bbox'];in_margin=bbox[1]<0.08*h or bbox[3]>0.92*h
            blocks.append({'lines':lines,'bbox':bbox,'margin':in_margin,'in_table':any(_inside(bbox,t) for t in tboxes)})
            if in_margin:
                for ln in lines:margin_counts[(_norm_margin(ln['text']))]+=1
        pages.append({'page':pno,'blocks':blocks,'tables':tables,'has_images':bool(page.get_images())})
    body=statistics.median(sizes) if sizes else 10
    repeat=max(3,int(0.3*len(pages)))
    running={k for k,n in margin_counts.items() if n>=repeat}
    heading_sizes=sorted({round(ln['size'],1) for p in pages for b in p['blocks'] for ln in b['lines'] if ln['size']>=body*1.18},reverse=True)[:3]
    def heading_level(ln):
        t=ln['text']
        if not (3<=len(t)<=120) or t.endswith(('.',',',';')) or re.fullmatch(r'[\d\s.,%$-]+',t):return 0
        s=round(ln['size'],1)
        if s in heading_sizes:return heading_sizes.index(s)+1
        if ln['bold'] and ln['size']>=body*1.02 and len(t)<=90 and len(t.split())<=12:return len(heading_sizes)+1
        return 0
    sections=[];path=[];cur={'heading_path':'','page_start':1,'page_end':1,'paras':[]};removed=0;ocr=[];tables_out=[]
    def flush():
        if cur['paras']:sections.append({'heading_path':cur['heading_path'],'page_start':cur['page_start'],'page_end':cur['page_end'],'text':'\n\n'.join(cur['paras'])})
    for p in pages:
        text_chars=0
        for b in p['blocks']:
            keep=[]
            for ln in b['lines']:
                if b['margin'] and (_norm_margin(ln['text']) in running or re.fullmatch(r'(?:page\s*)?#(?:\s*(?:of|/)\s*#)?',_norm_margin(ln['text']))):removed+=1;continue
                keep.append(ln)
            if not keep or b['in_table']:continue
            text_chars+=sum(len(l['text']) for l in keep)
            lvl=heading_level(keep[0]) if len(keep)<=2 else 0
            if lvl:
                flush();title=' '.join(l['text'] for l in keep).strip()
                path=path[:lvl-1]+[title];cur={'heading_path':' > '.join(path)[:200],'page_start':p['page'],'page_end':p['page'],'paras':[]}
                continue
            para=Q.clean_text(_dehyphenate([l['text'] for l in keep]))
            if para:cur['paras'].append(para);cur['page_end']=p['page']
        if text_chars<20 and p['has_images']:ocr.append(p['page'])
        for t in p['tables']:
            try:md=clean_table(t.extract())
            except Exception:continue
            if len(re.findall(r'[A-Za-z0-9]',md))<20:continue
            caption=''
            for b in p['blocks']:
                if b['bbox'][3]<=t.bbox[1]+2 and t.bbox[1]-b['bbox'][3]<45 and not b['in_table'] and not b['margin']:
                    cand=' '.join(l['text'] for l in b['lines']).strip()
                    if 3<len(cand)<200:caption=cand
            tables_out.append({'page':p['page'],'caption':caption,'markdown':md,'rows':t.row_count,'cols':t.col_count,'heading_path':cur['heading_path']})
    flush()
    return {'pages':len(pages),'sections':sections,'tables':tables_out,'ocr_needed_pages':ocr,'header_footer_lines_removed':removed,'body_font_size':round(body,1)}

# ------------------------------------------------------------------ chunking
SENT=re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9“"(])')

def chunk_text(text,tokenizer,size,overlap):
    """Pack whole sentences into chunks of at most `size` tokens; carry ~`overlap` tokens forward."""
    sents=[s.strip() for para in str(text).split('\n\n') for s in SENT.split(para) if s.strip()]
    lens=[len(tokenizer.encode(s,add_special_tokens=False)) for s in sents]
    chunks=[];cur=[];curlen=0
    for s,n in zip(sents,lens):
        if n>size:  # a single very long "sentence" (tables flattened into text, lists): hard split by tokens
            if cur:chunks.append(' '.join(cur));cur=[];curlen=0
            ids=tokenizer.encode(s,add_special_tokens=False)
            for i in range(0,len(ids),size-overlap):chunks.append(tokenizer.decode(ids[i:i+size],skip_special_tokens=True))
            continue
        if curlen+n>size and cur:
            chunks.append(' '.join(cur));carry=[];cl=0
            for prev in reversed(cur):
                pl=len(tokenizer.encode(prev,add_special_tokens=False))
                if cl+pl>overlap:break
                carry.insert(0,prev);cl+=pl
            cur,curlen=carry,cl
        cur.append(s);curlen+=n
    if cur:chunks.append(' '.join(cur))
    return [c for c in chunks if len(c.split())>=8]

def table_chunks(table,tokenizer,size):
    """Split a markdown table by rows, repeating the header row in every piece."""
    lines=[l for l in table['markdown'].splitlines() if l.strip()]
    if len(lines)<3:return [table['markdown']]
    head=lines[:2];rows=lines[2:];out=[];cur=[]
    hl=len(tokenizer.encode('\n'.join(head),add_special_tokens=False))
    for r in rows:
        if cur and hl+len(tokenizer.encode('\n'.join(cur+[r]),add_special_tokens=False))>size:out.append('\n'.join(head+cur));cur=[]
        cur.append(r)
    if cur:out.append('\n'.join(head+cur))
    return out

def context_header(meta):
    parts=[meta.get('domain',''),meta.get('subdomain','')]
    head=' › '.join(p for p in parts if p and p not in ('All','All subdomains'))
    bits=[head,meta.get('geography',''),meta.get('publisher','')]
    if meta.get('page'):bits.append('p.'+str(meta['page']))
    if meta.get('section'):bits.append(meta['section'][:80])
    if meta.get('published_at') and meta['published_at']!='unknown':bits.append(str(meta['published_at'])[:10])
    return '['+' | '.join(b for b in bits if b)+']'

# ------------------------------------------------------------------ HTML / article pages
def html_extract(html,url=''):
    import trafilatura,json
    out=trafilatura.extract(html,url=url or None,output_format='json',with_metadata=True,include_comments=False,include_tables=True,favor_precision=True)
    if not out:return None
    d=json.loads(out)
    return {'title':d.get('title') or '','text':Q.strip_boilerplate(d.get('text') or ''),'published_at':d.get('date') or '','publisher':d.get('sitename') or d.get('hostname') or '','author':d.get('author') or ''}

_robots={};_last={};_lock=threading.Lock()
def allowed_by_robots(url, strict=False):
    host=urlsplit(url).scheme+'://'+urlsplit(url).netloc
    cache_key=(host,strict)
    if cache_key not in _robots:
        rp=robotparser.RobotFileParser()
        try:
            import httpx
            r=httpx.get(host+'/robots.txt',headers={'User-Agent':USER_AGENT},timeout=10,follow_redirects=not strict)
            if strict and r.status_code not in (200,404,410):return False
            rp.parse(r.text.splitlines() if r.status_code==200 else [])
        except Exception:
            if strict:return False
            rp.parse([])
        _robots[cache_key]=rp
    return _robots[cache_key].can_fetch(USER_AGENT,url)

def polite_get(url,min_interval=3.0,max_bytes=3_000_000,strict=False):
    """GET a public page: robots.txt respected, one request per host every few seconds, size limit."""
    import httpx
    if not (allowed_by_robots(url,strict=True) if strict else allowed_by_robots(url)):raise PermissionError('robots.txt disallows '+url)
    host=urlsplit(url).netloc
    with _lock:
        wait=_last.get(host,0)+min_interval-time.monotonic()
        if wait>0:time.sleep(wait)
        _last[host]=time.monotonic()
    r=httpx.get(url,headers={'User-Agent':USER_AGENT,'Accept':'text/html'},timeout=20,follow_redirects=not strict)
    r.raise_for_status()
    if 'html' not in r.headers.get('content-type',''):raise ValueError('Not an HTML page')
    if len(r.content)>max_bytes:raise ValueError('Page too large')
    return r.text
