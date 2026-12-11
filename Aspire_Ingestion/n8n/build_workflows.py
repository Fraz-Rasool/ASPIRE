"""Generate the Phase 3 n8n workflows (n8n/*.json). No secrets are written: every backend call uses the
n8n credential "ASPIRE API key" (Header Auth, X-API-Key), created by setup_n8n.py from .env.

  python n8n/build_workflows.py                          # backend at http://host.docker.internal:8000 (n8n in Docker)
  python n8n/build_workflows.py --backend http://127.0.0.1:8000 --out some/dir

Workflows
  WF-0  Registry Sync        daily 06:00   Excel registry -> backend sources table
  WF-1A RSS Collector        every hour    due feeds -> fetch XML -> backend (mode=feed)
  WF-1B API Collector        every 6 h     due public APIs -> fetch JSON -> backend (mode=api)
  WF-1C Remote Files         daily 05:00   due remote PDFs/pages -> download -> backend (mode=remote_file)
  WF-1D Web Pages            every 12 h    due web pages / listing pages -> article links -> fetch -> backend (mode=html)
  WF-2  Local Files          manual        registered local PDFs and the PBS price table (mode=file)
  WF-4  Source Health        daily 07:00   reachability of every enabled source
  WF-5  Daily Report         daily 08:00   jobs, failing sources, coverage -> alert if something needs attention
  WF-E  Error Alerts         on any workflow error -> backend alert log
Which sources are collected, and when, is decided by the registry (enabled, license_status, refresh_hours),
through GET /api/sources/due, not by editing workflows.
"""
import json,argparse
from pathlib import Path

CRED={'httpHeaderAuth':{'id':'AspireApiKey0001','name':'ASPIRE API key'}}
IDS={'WF-0 Registry Sync':'AspireWF00Regist','WF-1A RSS Collector':'AspireWF1ARssCol','WF-1B API Collector':'AspireWF1BApiCol',
     'WF-1C Remote Files':'AspireWF1CRemote','WF-1D Web Pages':'AspireWF1DWebPag','WF-2 Local Files':'AspireWF02LocalF',
     'WF-4 Source Health':'AspireWF04Health','WF-5 Daily Report':'AspireWF05Report','WF-E Error Alerts':'AspireWFEErrors0'}

def node(name,type_,version,params,x,y,**extra):
    return {'id':name.lower().replace(' ','-'),'name':name,'type':'n8n-nodes-base.'+type_,'typeVersion':version,'position':[x,y],'parameters':params,**extra}

def manual(x=0,y=0):return node('Manual Trigger','manualTrigger',1,{},x,y)

def schedule(name,rule,x=0,y=200):return node(name,'scheduleTrigger',1.2,{'rule':{'interval':[rule]}},x,y)

def api(name,method,path,x,y,body=None,timeout=60000,on_error=None,batch_ms=0,response=None):
    """HTTP call to the ASPIRE backend with the stored credential."""
    p={'method':method,'url':BACKEND+path,'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth','options':{'timeout':timeout}}
    if body:p.update(sendBody=True,specifyBody='json',jsonBody=body)
    if batch_ms:p['options']['batching']={'batch':{'batchSize':1,'batchInterval':batch_ms}}
    if response:p['options']['response']={'response':response}
    extra={'credentials':CRED}
    if on_error:extra['onError']=on_error
    return node(name,'httpRequest',4.2,p,x,y,**extra)

def fetch(name,x,y,fmt='text',batch_ms=1000,timeout=60000,on_error='continueErrorOutput',url='={{ $json.url }}'):
    """HTTP GET of a public source (no credential). Errors go to the second output so one bad source doesn't stop the run."""
    p={'url':url,'options':{'timeout':timeout,'batching':{'batch':{'batchSize':1,'batchInterval':batch_ms}},
       'response':{'response':{'responseFormat':fmt,'outputPropertyName':'data'}},'redirect':{'redirect':{'maxRedirects':5}}},
       'sendHeaders':True,'headerParameters':{'parameters':[{'name':'User-Agent','value':'ASPIRE-FYP-research/1.0 (academic project)'}]}}
    return node(name,'httpRequest',4.2,p,x,y,onError=on_error)

def code(name,js,x,y,mode='runOnceForAllItems'):return node(name,'code',2,{'mode':mode,'jsCode':js},x,y)

def link(*pairs):
    """pairs: (from, to) or (from, to, output_index)."""
    c={}
    for p in pairs:
        a,b,out=(p+(0,))[:3]
        outs=c.setdefault(a,{'main':[]})['main']
        while len(outs)<=out:outs.append([])
        outs[out].append({'node':b,'type':'main','index':0})
    return c

def workflow(name,nodes,connections,error_workflow=True):
    settings={'executionOrder':'v1','saveDataErrorExecution':'all','saveManualExecutions':True}
    if error_workflow:settings['errorWorkflow']=IDS['WF-E Error Alerts']
    return {'id':IDS[name],'name':name,'nodes':nodes,'connections':connections,'settings':settings,'active':False,'pinData':{},
            'meta':{'templateCredsSetupCompleted':True},'tags':[]}

FAIL_JS="""// A source could not be fetched: record it (the report flags sources failing 3 times in a row).
return $input.all().map((item, i) => {
  const src = $('%s').itemMatching(i).json;
  const e = item.json.error || item.json;
  const msg = (e && (e.message || e.description)) || JSON.stringify(e).slice(0, 300);
  return { json: { source_id: src.source_id, status: 'failed', error: String(msg).slice(0, 300) } };
});"""

def collector(name,due_kind,trigger,fetch_node,wrap_js,y_err=220):
    due=f'Due {due_kind} sources'
    nodes=[manual(),trigger,
           api(due,'GET',f'/api/sources/due?kind={due_kind}',250,100),
           fetch_node,
           code('Wrap for backend',wrap_js,750,0),
           api('Queue ingestion','POST','/api/ingest',1000,0,body='={{ JSON.stringify($json) }}',timeout=120000),
           code('Fetch failed',FAIL_JS%due,750,y_err),
           api('Record failure','POST','/api/collect-log',1000,y_err,body='={{ JSON.stringify($json) }}')]
    f=fetch_node['name']
    return workflow(name,nodes,link(('Manual Trigger',due),(trigger['name'],due),(due,f),(f,'Wrap for backend',0),(f,'Fetch failed',1),
                                    ('Wrap for backend','Queue ingestion'),('Fetch failed','Record failure')))

def build():
    W={}
    W['WF-0 Registry Sync']=workflow('WF-0 Registry Sync',[manual(),schedule('Daily 06:00',{'field':'days','daysInterval':1,'triggerAtHour':6}),
        api('Sync registry','POST','/api/registry/sync',250,100)],link(('Manual Trigger','Sync registry'),('Daily 06:00','Sync registry')))

    W['WF-1A RSS Collector']=collector('WF-1A RSS Collector','LIVE_RSS',schedule('Every hour',{'field':'hours','hoursInterval':1}),
        fetch('Fetch feed',500,100,'text',1000),
        """// The backend parses the feed (feedparser), keeps the fullest text and applies the relevance gate.
return $input.all().map((item, i) => {
  const src = $('Due LIVE_RSS sources').itemMatching(i).json;
  return { json: { source_id: src.source_id, mode: 'feed', items: [{ url: src.url, xml: String(item.json.data || '') }] } };
});""")

    W['WF-1B API Collector']=collector('WF-1B API Collector','LIVE_API',schedule('Every 6 hours',{'field':'hours','hoursInterval':6}),
        fetch('Fetch API',500,100,'text',2000),
        """// Raw API response; api_adapters.py in the backend knows each API's JSON shape.
return $input.all().map((item, i) => {
  const src = $('Due LIVE_API sources').itemMatching(i).json;
  return { json: { source_id: src.source_id, mode: 'api', items: [{ url: src.url, data: String(item.json.data || '') }] } };
});""")

    W['WF-1C Remote Files']=collector('WF-1C Remote Files','REMOTE_FILE',schedule('Daily 05:00',{'field':'days','daysInterval':1,'triggerAtHour':5}),
        fetch('Download file',500,100,'file',3000,180000),
        """// Send the downloaded file as base64. The backend accepts PDF and HTML; other formats are logged as needs_mapping.
const out = [];
const items = $input.all();
for (let i = 0; i < items.length; i++) {
  const src = $('Due REMOTE_FILE sources').itemMatching(i).json;
  const bin = items[i].binary && items[i].binary.data;
  if (!bin) continue;
  const buf = await this.helpers.getBinaryDataBuffer(i, 'data');
  out.push({ json: { source_id: src.source_id, mode: 'remote_file', items: [{ url: src.url, content_type: bin.mimeType || '', content_b64: buf.toString('base64') }] } });
}
return out;""")
    # Bulk branch: data files too big for n8n (e.g. Open Food Facts, 1.5 GB). n8n queues the URL; the backend streams
    # the file itself and keeps only the rows the registry filter asks for (parser_hint 'bulk_csv:<column>~<text>').
    wf=W['WF-1C Remote Files'];bd='Due bulk data files'
    wf['nodes']+=[api(bd,'GET','/api/sources/due?kind=REMOTE_FILE&bulk=true',250,450),
                  code('Wrap bulk job',"""// Only the URL travels through n8n; the backend downloads and filters the file.
return $input.all().filter(i => i.json.source_id).map(i => ({ json: { source_id: i.json.source_id, mode: 'bulk', items: [{ url: i.json.url }] } }));""",500,450),
                  api('Queue bulk ingestion','POST','/api/ingest',750,450,body='={{ JSON.stringify($json) }}',timeout=120000)]
    for a,b in (('Manual Trigger',bd),('Daily 05:00',bd),(bd,'Wrap bulk job'),('Wrap bulk job','Queue bulk ingestion')):
        wf['connections'].setdefault(a,{'main':[[]]})['main'][0].append({'node':b,'type':'main','index':0})

    due='Due LIVE_WEB sources'
    web_nodes=[manual(),schedule('Every 12 hours',{'field':'hours','hoursInterval':12}),
        api(due,'GET','/api/sources/due?kind=LIVE_WEB',250,100),
        fetch('Fetch page',500,100,'text',3000),
        code('Single pages',"""// Sources without link_pattern are single pages (policy page, report page): ingest the page itself.
const out = [];
$input.all().forEach((item, i) => {
  const src = $('Due LIVE_WEB sources').itemMatching(i).json;
  if (!src.link_pattern) out.push({ json: { source_id: src.source_id, mode: 'html', items: [{ url: src.url, html: String(item.json.data || '') }] } });
});
return out;""",750,-120),
        api('Queue single pages','POST','/api/ingest',1000,-120,body='={{ JSON.stringify($json) }}',timeout=120000),
        code('Find article links',"""// Listing pages: collect links whose URL matches the registry's link_pattern (a regular expression).
const out = [];
$input.all().forEach((item, i) => {
  const src = $('Due LIVE_WEB sources').itemMatching(i).json;
  if (!src.link_pattern) return;
  const re = new RegExp(src.link_pattern, 'i');
  const urls = new Set();
  for (const m of String(item.json.data || '').matchAll(/href\\s*=\\s*["']([^"']+)["']/gi)) {
    try { const u = new URL(m[1].replace(/&amp;/g, '&'), src.url); u.hash = ''; if (/^https?:$/.test(u.protocol) && re.test(u.href)) urls.add(u.href); } catch (e) {}
  }
  out.push({ json: { source_id: src.source_id, max_links: src.max_links || 15, urls: [...urls] } });
});
return out;""",750,60),
        api('Keep new allowed links','POST','/api/web/links',1000,60,body='={{ JSON.stringify($json) }}'),
        fetch('Fetch article',1250,60,'text',3000,60000,'continueRegularOutput'),
        code('Group by source',"""// One ingestion job per source with all fetched article pages (failed fetches are skipped).
const groups = {};
$input.all().forEach((item, i) => {
  const l = $('Keep new allowed links').itemMatching(i).json;
  if (item.json.error || !item.json.data) return;
  (groups[l.source_id] = groups[l.source_id] || []).push({ url: l.url, html: String(item.json.data) });
});
return Object.entries(groups).map(([source_id, items]) => ({ json: { source_id, mode: 'html', items } }));""",1500,60),
        api('Queue articles','POST','/api/ingest',1750,60,body='={{ JSON.stringify($json) }}',timeout=120000),
        code('Fetch failed',FAIL_JS%due,750,260),
        api('Record failure','POST','/api/collect-log',1000,260,body='={{ JSON.stringify($json) }}')]
    W['WF-1D Web Pages']=workflow('WF-1D Web Pages',web_nodes,link(('Manual Trigger',due),('Every 12 hours',due),(due,'Fetch page'),
        ('Fetch page','Single pages',0),('Fetch page','Find article links',0),('Fetch page','Fetch failed',1),('Single pages','Queue single pages'),
        ('Find article links','Keep new allowed links'),('Keep new allowed links','Fetch article'),('Fetch article','Group by source'),
        ('Group by source','Queue articles'),('Fetch failed','Record failure')))

    W['WF-2 Local Files']=workflow('WF-2 Local Files',[manual(),api('Local sources','GET','/api/sources?kind=LOCAL_FILE',250,0),
        code('Select parsable files',"""// Every enabled local dataset file: PDFs, tables (csv/xlsx/parquet/json/tsv/dat), README/text files and the
// PBS price table. Re-running is safe: the backend skips files it already has.
return $input.all().map(i => i.json).filter(s => s.local_path)
  .map(s => ({ json: { source_id: s.source_id, mode: 'file' } }));""",500,0),
        api('Queue ingestion','POST','/api/ingest',750,0,body='={{ JSON.stringify($json) }}',batch_ms=200)],
        link(('Manual Trigger','Local sources'),('Local sources','Select parsable files'),('Select parsable files','Queue ingestion')))

    W['WF-4 Source Health']=workflow('WF-4 Source Health',[manual(),schedule('Daily 07:00',{'field':'days','daysInterval':1,'triggerAtHour':7}),
        api('Check sources','POST','/api/health-check',250,100,timeout=600000)],link(('Manual Trigger','Check sources'),('Daily 07:00','Check sources')))

    W['WF-5 Daily Report']=workflow('WF-5 Daily Report',[manual(),schedule('Daily 08:00',{'field':'days','daysInterval':1,'triggerAtHour':8}),
        api('Report last 24 h','GET','/api/report?hours=24',250,100),
        code('Needs attention?',"""// Raise an alert when jobs failed or sources keep failing; coverage below the SRS target is reported as info.
const r = $input.first().json;
const t = r.totals || {};
const problems = (r.problem_sources || []).map(p => `${p.name || p.source_id}: ${p.issues.join(', ')}`);
const low = Object.entries(r.coverage || {}).filter(([d, c]) => c.status === 'below_target').map(([d, c]) => `${d} ${c.documents}/${c.target}`);
if (!t.failed && !problems.length && !low.length) return [];
const message = `Last 24 h: ${t.jobs || 0} jobs, ${t.added || 0} documents added, ${t.failed || 0} failed.` +
  (problems.length ? ` Sources needing attention: ${problems.slice(0, 10).join('; ')}.` : '') +
  (low.length ? ` Coverage below target: ${low.join('; ')}.` : '');
return [{ json: { workflow: 'WF-5 Daily Report', node: 'Needs attention?', severity: (t.failed || problems.length) ? 'warning' : 'info', message } }];""",500,100),
        api('Save alert','POST','/api/alerts',750,100,body='={{ JSON.stringify($json) }}')],
        link(('Manual Trigger','Report last 24 h'),('Daily 08:00','Report last 24 h'),('Report last 24 h','Needs attention?'),('Needs attention?','Save alert')))

    W['WF-E Error Alerts']=workflow('WF-E Error Alerts',[node('Error Trigger','errorTrigger',1,{},0,0),
        code('Describe error',"""const e = $input.first().json;
const ex = e.execution || {};
return [{ json: { workflow: (e.workflow && e.workflow.name) || '', node: ex.lastNodeExecuted || '', severity: 'error',
  message: String((ex.error && ex.error.message) || (e.trigger && e.trigger.error && e.trigger.error.message) || 'Workflow failed').slice(0, 500),
  execution_url: ex.url || '' } }];""",250,0),
        api('Save alert','POST','/api/alerts',500,0,body='={{ JSON.stringify($json) }}')],
        link(('Error Trigger','Describe error'),('Describe error','Save alert')),error_workflow=False)
    return W

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--backend',default='http://host.docker.internal:8000');ap.add_argument('--out',default=str(Path(__file__).parent))
    a=ap.parse_args();BACKEND=a.backend.rstrip('/')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    for name,w in build().items():(out/(name+'.json')).write_text(json.dumps(w,indent=1,ensure_ascii=False),encoding='utf8');print('wrote',out/(name+'.json'))
else:
    BACKEND='http://host.docker.internal:8000'
