"""Phase 3 tests: registry-driven collection endpoints, API adapters, remote files, alerts and report.
Needs the embedding model in the local Hugging Face cache (download_models.py) for the ingestion tests."""
import os,tempfile,base64
os.environ['STATE_ROOT']=tempfile.mkdtemp(prefix='aspire-p3-');os.environ['DATABASE_URL']='sqlite:///'+os.environ['STATE_ROOT'].replace('\\','/')+'/test.db';os.environ['ASPIRE_API_KEY']='unit-test-key'
import app,api_adapters as A,extract as X
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
client=TestClient(app.app);H={'X-API-Key':'unit-test-key'}
X.allowed_by_robots=lambda url:True          # no network in tests

def add_source(sid,kind,url,domain='Technology',**extra):
    data={'source_id':sid,'name':sid,'source_kind':kind,'source_url':url,'domain':domain,'enabled':True,'evidence_category':'real',
          'license_status':'academic_pilot','refresh_hours':6,'geography':'Global',**extra}
    with Session(app.engine) as db:db.merge(app.Source(id=sid,data=data));db.commit()

# ------------------------------------------------------------------ adapters (no model needed)
def test_adapters_map_known_apis():
    _,r=A.to_records('https://api.fda.gov/food/enforcement.json',{'results':[{'product_description':'Spiced lentil snack','reason_for_recall':'Undeclared peanuts','recalling_firm':'X Foods','report_date':'20261102','recall_number':'F-1'}]})
    assert r[0]['title'].startswith('Food recall') and r[0]['published_at']=='2026-11-02'
    _,r=A.to_records('https://hn.algolia.com/api/v1/search_by_date?query=SaaS',{'hits':[{'title':'SaaS pricing in 2026','url':'https://x.io/a','created_at':'2026-11-30T10:00:00Z','points':40}]})
    assert r[0]['url']=='https://x.io/a' and 'Points: 40' in r[0]['text']
    name,r=A.to_records('https://api.worldbank.org/v2/country/PK/indicator/NY.GDP.MKTP.KD.ZG?format=json',[{'page':1},[{'indicator':{'value':'GDP growth'},'country':{'value':'Pakistan'},'date':'2025','value':2.5}]])
    assert name=='worldbank' and r[0]['kind']=='table' and '|Pakistan|2025|2.5|' in r[0]['text']
    name,r=A.to_records('https://unknown.example/api',{'results':[{'name':'Thing','summary':'About it','url':'https://u.example/1'}]})
    assert name=='generic' and r[0]['title']=='Thing'
    assert A.pubmed_ids({'esearchresult':{'idlist':['1','2']}})==['1','2']

def test_resolve_url_placeholders():
    url,why=app.resolve_url({'source_url':'https://nvd.example/cves?pubStartDate={START}T00:00:00&pubEndDate={END}T00:00:00'})
    assert why=='' and '{' not in url
    assert app.resolve_url({'source_url':'https://api.example/search?q={QUERY}&key={API_KEY}'})[1]=='needs_configuration: QUERY, API_KEY'

# ------------------------------------------------------------------ collection endpoints
def test_due_respects_refresh_and_approval():
    add_source('rss-ok','LIVE_RSS','https://feeds.example/tech')
    add_source('rss-pending','LIVE_RSS','https://feeds.example/other',license_status='pending_review')
    ids=[s['source_id'] for s in client.get('/api/sources/due',headers=H,params={'kind':'LIVE_RSS'}).json()]
    assert 'rss-ok' in ids and 'rss-pending' not in ids
    assert client.post('/api/ingest',headers=H,json={'source_id':'rss-ok','items':[]}).json()['status']=='nothing_new'
    assert 'rss-ok' not in [s['source_id'] for s in client.get('/api/sources/due',headers=H,params={'kind':'LIVE_RSS'}).json()]
    assert 'rss-ok' in [s['source_id'] for s in client.get('/api/sources/due',headers=H,params={'kind':'LIVE_RSS','force':'true'}).json()]
    assert client.get('/api/sources/due',headers=H,params={'kind':'LOCAL_FILE'}).status_code==422

def test_due_skips_bulk_files_and_unconfigured_templates():
    add_source('bulk','REMOTE_FILE','https://static.example/products.csv.gz')
    add_source('tmpl','LIVE_API','https://api.example/search?q={QUERY}')
    assert client.get('/api/sources/due',headers=H,params={'kind':'REMOTE_FILE'}).json()==[]
    assert client.get('/api/sources/due',headers=H,params={'kind':'LIVE_API'}).json()==[] or 'tmpl' not in str(client.get('/api/sources/due',headers=H,params={'kind':'LIVE_API'}).json())
    probs={p['source_id']:p['issues'] for p in client.get('/api/report',headers=H).json()['problem_sources']}
    assert any('needs_mapping' in i for i in probs['bulk']) and any('needs_configuration' in i for i in probs['tmpl'])

def test_collect_failures_reported():
    add_source('flaky','LIVE_RSS','https://down.example/feed')
    for _ in range(3):client.post('/api/collect-log',headers=H,json={'source_id':'flaky','status':'failed','error':'HTTP 503'})
    probs={p['source_id']:p for p in client.get('/api/report',headers=H).json()['problem_sources']}
    assert 'collect_failures>=3' in probs['flaky']['issues'] and probs['flaky']['last_error']=='HTTP 503'
    assert 'flaky' in [s['source_id'] for s in client.get('/api/sources/due',headers=H,params={'kind':'LIVE_RSS'}).json()]  # failure does not count as collected

def test_web_links_filtering():
    add_source('web','LIVE_WEB','https://www.news.example/business',link_pattern='/story/')
    r=client.post('/api/web/links',headers=H,json={'source_id':'web','max_links':2,'urls':['https://news.example/story/1','https://www.news.example/story/1?utm_source=x',
        'https://other.example/story/2','https://www.news.example/story/3','https://www.news.example/story/4']}).json()
    assert [x['url'] for x in r]==['https://news.example/story/1','https://www.news.example/story/3']

def test_alerts_roundtrip():
    assert client.post('/api/alerts',headers=H,json={'workflow':'WF-1A','node':'Fetch feed','message':'timeout'}).json()['ok']
    a=client.get('/api/alerts',headers=H).json();assert a[-1]['workflow']=='WF-1A'
    assert client.get('/api/report',headers=H).json()['alerts'][-1]['message']=='timeout'

# ------------------------------------------------------------------ ingestion (uses the embedding model)
def run_job(body):
    r=client.post('/api/ingest',headers=H,json=body);assert r.status_code==202,r.text
    assert app.work_once();return client.get('/api/jobs/'+r.json()['job_id'],headers=H).json()

def test_api_mode_ingests_records():
    add_source('hn','LIVE_API','https://hn.algolia.com/api/v1/search_by_date?query=AI')
    hits=[{'title':'Startups adopt AI agents to automate customer support in SaaS products','story_text':'Software companies are deploying large language model agents for support ticket triage, cutting response time and cloud costs.','url':'https://example.io/ai-agents','created_at':'2026-12-01T10:00:00Z','points':120},
          {'title':'My grandmother\'s soup recipe','story_text':'Boil carrots for an hour.','url':'https://example.io/soup','created_at':'2026-12-01T11:00:00Z','points':3}]
    j=run_job({'source_id':'hn','mode':'api','items':[{'url':'https://hn.algolia.com/api/v1/search_by_date?query=AI','data':{'hits':hits}}]})
    assert j['status']=='completed',j;res=j['result']
    assert res['items']==2 and res['added']==1 and res['rejected']==1

def test_api_table_records_bypass_topic_gate():
    add_source('wb','LIVE_API','https://api.worldbank.org/v2/country/PK/indicator/X?format=json',domain='Food and Beverages')
    data=[{'page':1},[{'indicator':{'value':'Food production index'},'country':{'value':'Pakistan'},'date':str(y),'value':100+y-2015} for y in range(2015,2025)]]
    j=run_job({'source_id':'wb','mode':'api','items':[{'url':'https://api.worldbank.org/v2/country/PK/indicator/X?format=json','data':data}]})
    assert j['result']['added']==1,j

def test_remote_file_pdf_and_unknown():
    import pymupdf
    doc=pymupdf.open();page=doc.new_page()
    page.insert_textbox(pymupdf.Rect(50,50,550,800),' '.join(['Pakistan cybersecurity spending rose as banks and telecom operators invested in cloud security, threat detection and data protection services in 2026.']*8),fontsize=11)
    pdf=doc.tobytes()
    add_source('rf','REMOTE_FILE','https://reports.example/cyber.pdf')
    j=run_job({'source_id':'rf','mode':'remote_file','items':[{'url':'https://reports.example/cyber.pdf','content_type':'application/pdf','content_b64':base64.b64encode(pdf).decode()}]})
    assert j['status']=='completed' and j['result']['added']==1,j
    j=run_job({'source_id':'rf','mode':'remote_file','items':[{'url':'https://reports.example/x.bin','content_type':'application/zip','content_b64':base64.b64encode(b'PK\x03\x04zipdata').decode()}]})
    assert j['result']['rejected_reasons']=={'needs_mapping':1}
    cov=client.get('/api/report',headers=H).json()['coverage'];assert cov['Technology']['documents']>=1 and cov['Technology']['status']=='below_target'

def test_feed_mode_parses_rss_and_atom():
    rss='''<?xml version="1.0"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>T</title>
    <item><title>Telecom operators expand 5G trials in Lahore &amp; Karachi</title><link>https://t.example/5g</link><description>Short.</description>
    <content:encoded><![CDATA[<p>Pakistan telecom operators expanded 5G network trials, with the PTA allocating spectrum for mobile broadband and fintech services.</p>]]></content:encoded>
    <pubDate>Mon, 30 Nov 2026 10:00:00 +0500</pubDate></item></channel></rss>'''
    items=app.feed_items(rss);assert items[0]['title'].startswith('Telecom operators expand 5G trials in Lahore & Karachi') and 'spectrum' in items[0]['content:encoded']
    atom='<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>A</title><link href="https://a.example/1"/><updated>2026-11-01T00:00:00Z</updated><summary>S</summary></entry></feed>'
    assert app.feed_items(atom)[0]['link']=='https://a.example/1'
    add_source('feed','LIVE_RSS','https://t.example/rss')
    j=run_job({'source_id':'feed','mode':'feed','items':[{'url':'https://t.example/rss','xml':rss}]})
    assert j['status']=='completed' and j['result']['added']==1,j
    j=run_job({'source_id':'feed','mode':'feed','items':[{'url':'https://t.example/rss','xml':'<html>not a feed</html>'}]})
    assert j['status']=='failed'

def test_api_keys_filled_from_env_and_never_stored(isolated_queue, monkeypatch):
    monkeypatch.setenv('USDA_API_KEY', 'secret-usda')
    url,why=app.resolve_url({'source_id':'LIVE-x','source_url':'https://api.nal.usda.gov/fdc/v1/foods/search?query=snacks&api_key={API_KEY}'})
    assert why=='' and 'secret-usda' in url
    assert app.resolve_url({'source_id':'LIVE-y','source_url':'https://api.other.example/x?api_key={API_KEY}'})[1]=='needs_configuration: API_KEY'
    assert app.redact(url)=='https://api.nal.usda.gov/fdc/v1/foods/search?query=snacks'
    add_source('usda','LIVE_API','https://api.nal.usda.gov/fdc/v1/foods/search?query=snacks&api_key={API_KEY}',domain='Food and Beverages')
    r=client.post('/api/ingest',headers=H,json={'source_id':'usda','mode':'api','items':[{'url':url,'data':{'foods':[{'description':'Salted crackers','brandOwner':'Acme','foodCategory':'Crackers & Biscotti'}]}}]})
    with Session(app.engine) as db:assert 'secret-usda' not in str(db.get(app.Job,r.json()['job_id']).payload)
    name,recs=A.to_records(app.redact(url),{'foods':[{'description':'Salted crackers','brandOwner':'Acme'}]})
    assert name=='usda' and '|Salted crackers|Acme|' in recs[0]['text']
