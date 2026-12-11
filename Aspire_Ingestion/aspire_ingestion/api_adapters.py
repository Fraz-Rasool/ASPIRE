"""Turn JSON returned by public APIs (collected by n8n, WF-1C) into evidence records (Phase 3).

n8n only fetches the API URL and posts the raw JSON (mode=api). This module knows the response shape
of each registered API and returns records the normal pipeline can gate, chunk and embed:
  {'title','text','url','published_at','kind'}   kind = 'item' (one article/paper/recall/CVE...)
                                                       or 'table' (statistics: pageviews, indicators)
Unknown shapes fall back to a generic reader (list of objects with title/description/url/date fields).
"""
import re,json
from urllib.parse import urlsplit

MAX_RECORDS=100

def _s(v,n=None):
    t=re.sub(r'\s+',' ',str(v if v is not None else '')).strip()
    return t[:n] if n else t

def _date(v):
    t=_s(v)
    if re.fullmatch(r'\d{8}',t):return f'{t[:4]}-{t[4:6]}-{t[6:]}'      # openFDA 20261102
    if re.fullmatch(r'\d{10}',t):return f'{t[:4]}-{t[4:6]}-{t[6:8]}'    # wikimedia 2026110100
    return t

def _rec(title,text='',url='',published='',kind='item'):
    return {'title':_s(title,300),'text':_s(text,20000),'url':_s(url),'published_at':_date(published),'kind':kind}

def _table(title,rows,cols,url='',published=''):
    """rows: list of dicts -> one markdown table record (statistics are kept together, not one record per number)."""
    rows=[r for r in rows if isinstance(r,dict)][:200]
    if not rows:return []
    md='|'+'|'.join(cols)+'|\n|'+'|'.join('---' for _ in cols)+'|\n'+'\n'.join('|'+'|'.join(_s(r.get(c,''),80).replace('|','/') for c in cols)+'|' for r in rows)
    return [_rec(title,md,url,published,'table')]

def _abstract(inv):
    """OpenAlex abstract_inverted_index -> text."""
    if not isinstance(inv,dict):return ''
    pos={i:w for w,idx in inv.items() for i in idx}
    return ' '.join(pos[i] for i in sorted(pos))

# ------------------------------------------------------------------ known APIs
def openfda(d,url):
    out=[]
    for r in d.get('results',[])[:MAX_RECORDS]:
        if 'reason_for_recall' in r:   # food enforcement (recalls)
            out.append(_rec('Food recall: '+_s(r.get('product_description'),140),
                f"{_s(r.get('reason_for_recall'))} Recalling firm: {_s(r.get('recalling_firm'))} ({_s(r.get('city'))}, {_s(r.get('state'))}, {_s(r.get('country'))}). "
                f"Classification: {_s(r.get('classification'))}. Status: {_s(r.get('status'))}. Distribution: {_s(r.get('distribution_pattern'),300)}",
                'https://api.fda.gov/food/enforcement.json?search=recall_number:'+_s(r.get('recall_number')),r.get('report_date')))
        else:                          # cosmetic adverse events
            prods=', '.join(_s(p.get('name') or p.get('product_name'),60) for p in r.get('products',[])[:3] if isinstance(p,dict))
            reacts=', '.join(_s(x,40) for x in (r.get('reactions') or [])[:8])
            if prods or reacts:
                out.append(_rec('Cosmetic adverse event report: '+(prods or 'unnamed product')[:120],
                    f'Products: {prods}. Reported reactions: {reacts}. Outcomes: {", ".join(_s(x,40) for x in (r.get("outcomes") or [])[:4])}.',
                    url,r.get('initial_received_date') or r.get('latest_received_date')))
    return out

def hn(d,url):
    return [_rec(h.get('title') or h.get('story_title'),f"{_s(h.get('story_text') or h.get('comment_text'),3000)} Points: {h.get('points',0)}. Comments: {h.get('num_comments',0)}.",
                 h.get('url') or f"https://news.ycombinator.com/item?id={h.get('objectID')}",h.get('created_at')) for h in d.get('hits',[])[:MAX_RECORDS] if h.get('title') or h.get('story_title')]

def devto(d,url):
    return [_rec(a.get('title'),f"{_s(a.get('description'))} Tags: {', '.join(a.get('tag_list') or [])}. Reactions: {a.get('positive_reactions_count',0)}.",a.get('url'),a.get('published_at'))
            for a in d[:MAX_RECORDS] if isinstance(a,dict) and a.get('title')]

def hf_papers(d,url):
    out=[]
    for x in d[:MAX_RECORDS]:
        p=x.get('paper',x) if isinstance(x,dict) else {}
        if p.get('title'):out.append(_rec(p['title'],p.get('summary',''),'https://huggingface.co/papers/'+_s(p.get('id')),p.get('publishedAt') or x.get('publishedAt')))
    return out

def hf_hub(d,url):
    kind='datasets' if '/api/datasets' in url else 'models'
    rows=[{'id':x.get('id'),'downloads':x.get('downloads',''),'likes':x.get('likes',''),'pipeline':x.get('pipeline_tag',''),'updated':_date(x.get('lastModified') or x.get('createdAt'))} for x in d if isinstance(x,dict)]
    return _table(f'Hugging Face {kind}: trending list',rows,['id','pipeline','downloads','likes','updated'],url)

def github(d,url):
    return [_rec(r.get('full_name'),f"{_s(r.get('description'))} Stars: {r.get('stargazers_count',0)}. Language: {_s(r.get('language'))}. Topics: {', '.join(r.get('topics') or [])}.",r.get('html_url'),r.get('pushed_at') or r.get('created_at'))
            for r in d.get('items',[])[:MAX_RECORDS] if r.get('full_name')]

def openalex(d,url):
    out=[]
    for w in d.get('results',[])[:MAX_RECORDS]:
        venue=((w.get('primary_location') or {}).get('source') or {}).get('display_name','')
        out.append(_rec(w.get('display_name') or w.get('title'),f"{_abstract(w.get('abstract_inverted_index'))} Venue: {_s(venue)}. Cited by: {w.get('cited_by_count',0)}.",w.get('doi') or w.get('id'),w.get('publication_date')))
    return [r for r in out if r['title']]

def cisa_kev(d,url):
    v=sorted(d.get('vulnerabilities',[]),key=lambda x:x.get('dateAdded',''),reverse=True)[:MAX_RECORDS]
    return [_rec(f"{x.get('cveID')}: {_s(x.get('vulnerabilityName'),150)}",f"{_s(x.get('shortDescription'))} Vendor/product: {_s(x.get('vendorProject'))} {_s(x.get('product'))}. Known ransomware use: {_s(x.get('knownRansomwareCampaignUse'))}. Required action: {_s(x.get('requiredAction'),200)}",
                 'https://nvd.nist.gov/vuln/detail/'+_s(x.get('cveID')),x.get('dateAdded')) for x in v]

def nvd(d,url):
    out=[]
    for x in d.get('vulnerabilities',[])[:MAX_RECORDS]:
        c=x.get('cve',{});desc=next((e.get('value') for e in c.get('descriptions',[]) if e.get('lang')=='en'),'')
        if c.get('id'):out.append(_rec(c['id']+': '+desc[:120],desc,'https://nvd.nist.gov/vuln/detail/'+c['id'],c.get('published')))
    return out

def epss(d,url):
    return _table('FIRST EPSS: vulnerabilities most likely to be exploited',d.get('data',[]),['cve','epss','percentile','date'],url,(d.get('data') or [{}])[0].get('date',''))

def pageviews(d,url):
    items=d.get('items',[])
    if not items:return []
    rows=[{'month':_date(i.get('timestamp'))[:7],'views':i.get('views','')} for i in items]
    art=_s(items[0].get('article')).replace('_',' ')
    return _table(f'Wikipedia pageviews (public interest) for "{art}"',rows,['month','views'],url,_date(items[-1].get('timestamp')))

def worldbank(d,url):
    if not (isinstance(d,list) and len(d)>1 and isinstance(d[1],list) and d[1]):return []
    rows=[{'year':r.get('date'),'value':r.get('value'),'country':(r.get('country') or {}).get('value','')} for r in d[1]]
    ind=(d[1][0].get('indicator') or {}).get('value','indicator')
    return _table(f'World Bank: {ind}',rows,['country','year','value'],url,str(d[1][0].get('date','')))

def openfacts(d,url):
    rows=[{'product':p.get('product_name',''),'brands':p.get('brands',''),'categories':_s(p.get('categories'),80),'countries':_s(p.get('countries'),60)} for p in d.get('products',[])[:MAX_RECORDS]]
    site='Open Beauty Facts' if 'beauty' in url else 'Open Food Facts'
    return _table(f'{site}: product catalogue sample',rows,['product','brands','categories','countries'],url)

def usda(d,url):
    rows=[{'product':f.get('description',''),'brand':f.get('brandOwner') or f.get('brandName',''),'category':f.get('foodCategory',''),
           'ingredients':_s(f.get('ingredients'),90),'published':f.get('publishedDate','')} for f in d.get('foods',[])[:MAX_RECORDS]]
    q=re.search(r'query=([^&]+)',url);q=q.group(1).replace('%20',' ').replace('+',' ') if q else 'products'
    return _table(f'USDA FoodData Central: branded products for "{q}"',rows,['product','brand','category','ingredients','published'],url)

def pubmed(d,url):
    """esummary JSON (result -> uid -> fields). An esearch response holds only ids: the backend follows up."""
    res=d.get('result',{})
    return [_rec(r.get('title'),f"Journal: {_s(r.get('fulljournalname') or r.get('source'))}. Authors: {', '.join(a.get('name','') for a in (r.get('authors') or [])[:5])}.",
                 'https://pubmed.ncbi.nlm.nih.gov/'+uid+'/',r.get('sortpubdate') or r.get('pubdate'))
            for uid in res.get('uids',[])[:MAX_RECORDS] for r in [res.get(uid,{})] if r.get('title')]

def generic(d,url):
    lst=d if isinstance(d,list) else next((d[k] for k in ('results','items','data','hits','articles','products','records','entries') if isinstance(d,dict) and isinstance(d.get(k),list)),[])
    out=[]
    for x in lst[:MAX_RECORDS]:
        if not isinstance(x,dict):continue
        title=next((x[k] for k in ('title','name','headline','display_name','full_name') if x.get(k)),'')
        text=next((x[k] for k in ('description','summary','abstract','text','body','content') if x.get(k)),'')
        link=next((x[k] for k in ('url','link','html_url','doi') if x.get(k)),url)
        date=next((x[k] for k in ('published_at','publishedAt','date','created_at','pubDate','publication_date','updated_at') if x.get(k)),'')
        if title:out.append(_rec(title,text if isinstance(text,str) else json.dumps(text)[:2000],link,date))
    return out

ADAPTERS=[('api.fda.gov',openfda),('hn.algolia.com',hn),('dev.to',devto),('huggingface.co/api/daily_papers',hf_papers),
          ('huggingface.co/api/',hf_hub),('api.github.com/search',github),('api.openalex.org',openalex),
          ('known_exploited_vulnerabilities',cisa_kev),('services.nvd.nist.gov',nvd),('api.first.org',epss),
          ('wikimedia.org/api/rest_v1/metrics/pageviews',pageviews),('api.worldbank.org',worldbank),
          ('openbeautyfacts.org',openfacts),('openfoodfacts.org',openfacts),('eutils.ncbi.nlm.nih.gov',pubmed),('api.nal.usda.gov',usda)]

def adapter_for(url):
    u=str(url).lower()
    return next(((fn.__name__,fn) for key,fn in ADAPTERS if key in u),('generic',generic))

def pubmed_ids(d):
    """ids from an esearch response (JSON or XML text) so the backend can request esummary."""
    if isinstance(d,dict) and 'esearchresult' in d:return d['esearchresult'].get('idlist',[])[:MAX_RECORDS]
    if isinstance(d,str):return re.findall(r'<Id>(\d+)</Id>',d)[:MAX_RECORDS]
    return []

def to_records(url,data):
    """Returns (adapter_name, records). data is the parsed JSON (or text for XML APIs)."""
    if isinstance(data,str):
        try:data=json.loads(data)
        except ValueError:return 'text',[]
    name,fn=adapter_for(url)
    try:records=fn(data,url)
    except (AttributeError,TypeError,KeyError,IndexError):records=[]
    if not records and name!='generic':name,records='generic',generic(data,url)
    return name,[r for r in records if r['title']]

# ------------------------------------------------------------------ SDMX (PBS CPI in IMF ECOFIN format)
COICOP={'':'All items','01':'Food and non-alcoholic beverages','02':'Alcoholic beverages and tobacco','03':'Clothing and footwear',
        '04':'Housing, water, electricity, gas and fuels','05':'Furnishing and household equipment','06':'Health','07':'Transport',
        '08':'Communication','09':'Recreation and culture','10':'Education','11':'Restaurants and hotels','12':'Miscellaneous goods and services'}

def is_sdmx(text):return isinstance(text,str) and 'StructureSpecificData' in text[:3000]

def parse_sdmx_cpi(text):
    """-> list of {'indicator','group','kind': index|weight,'base','obs': [(period, value)]}"""
    out=[]
    for attrs,body in re.findall(r'<Series ([^>]*)>(.*?)</Series>',text,flags=re.S):
        a=dict(re.findall(r'(\w+)="([^"]*)"',attrs));ind=a.get('INDICATOR','')
        m=re.fullmatch(r'PCPI(?:_CP_(\d\d))?_(IX|WT)',ind)
        if not m:continue
        obs=[(o.get('TIME_PERIOD',''),float(o['OBS_VALUE'])) for o in (dict(re.findall(r'(\w+)="([^"]*)"',x)) for x in re.findall(r'<Obs ([^>]*)/>',body)) if o.get('OBS_VALUE') not in (None,'','NaN')]
        out.append({'indicator':ind,'group':COICOP.get(m.group(1) or '',m.group(1)),'kind':'index' if m.group(2)=='IX' else 'weight','base':a.get('BASE_PER',''),'obs':sorted(obs)})
    return out

def sdmx_records(series,url):
    """Readable evidence: latest index, year-on-year inflation and weight per CPI group, plus the last 24 months of the headline index."""
    idx={s['group']:dict(s['obs']) for s in series if s['kind']=='index'};wt={s['group']:(s['obs'][-1][1] if s['obs'] else '') for s in series if s['kind']=='weight'}
    if not idx:return []
    latest=max(max(v) for v in idx.values() if v);y,mo=latest.split('-');prev=f'{int(y)-1}-{mo}'
    rows=[]
    for g,v in idx.items():
        cur=v.get(latest);old=v.get(prev)
        rows.append({'group':g,'index':f'{cur:.1f}' if cur else '','yoy_inflation_pct':f'{100*(cur/old-1):.1f}' if cur and old else '','weight':f'{wt.get(g):.2f}' if isinstance(wt.get(g),float) else ''})
    recs=_table(f'Pakistan CPI by group, {latest} (PBS, index 2015-16=100, year-on-year inflation)',rows,['group','index','yoy_inflation_pct','weight'],url,latest+'-01')
    head=idx.get('All items',{});months=sorted(head)[-24:]
    recs+=_table(f'Pakistan CPI headline and food index, monthly {months[0]} to {months[-1]} (PBS)',
                 [{'month':m,'all_items':f"{head[m]:.1f}",'food':f"{idx.get('Food and non-alcoholic beverages',{}).get(m,float('nan')):.1f}"} for m in months],['month','all_items','food'],url,months[-1]+'-01')
    return recs
