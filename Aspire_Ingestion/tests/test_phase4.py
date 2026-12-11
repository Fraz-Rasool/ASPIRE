"""Phase 4: PBS price table reconciliation."""
import os,tempfile
from pathlib import Path
os.environ['STATE_ROOT']=tempfile.mkdtemp(prefix='aspire-p4-');os.environ['DATABASE_URL']='sqlite:///'+os.environ['STATE_ROOT'].replace(chr(92),'/')+'/test.db';os.environ['ASPIRE_API_KEY']='unit-test-key'
import app
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
client=TestClient(app.app);H={'X-API-Key':'unit-test-key'}
CITIES=['Islam-abad','Rawal-pindi','Gujran-wala','Sialkot','Lahore','Faisal-abad','Sar-godha','Multan','Baha-walpur','Karachi','Hyder-abad','Sukkur','Larkana','Pesha-war','Bannu','Quetta','Khuz-dar']

def test_pbs_reconciliation(tmp_path=None):
    d=Path(tempfile.mkdtemp());app.DATA=d
    rows=['S. No,Description,Average Price,% Change,Cities,Value,Month']
    for i,c in enumerate(CITIES):rows.append(f'1,Wheat Flour Bag 20 Kg,1700,11.5,{c},{1600+i*12.5},1/1/2023')      # mean 1700 -> validated
    for i,c in enumerate(CITIES):rows.append(f'2,Milk fresh (Un-boiled) 1 Ltr,150,2.0,{c},{200},1/1/2023')            # mean 200 vs 150 -> needs_review
    rows.append('Description Unit,,,,,,')                                                                                # header debris
    (d/'cpi.csv').write_text('\n'.join(rows))
    with Session(app.engine) as db:db.merge(app.Source(id='pbs',data={'source_id':'pbs','enabled':True,'evidence_category':'real','license_status':'academic_pilot','parser_hint':'pbs_prices','local_path':'cpi.csv'}));db.commit()
    r=client.post('/api/ingest',headers=H,json={'source_id':'pbs','mode':'file'});assert app.work_once()
    res=client.get('/api/jobs/'+r.json()['job_id'],headers=H).json()['result']['details'][0];assert res['item_months_validated']==1 and res['item_months_needs_review']==1 and res['rejected_rows']==1,res
    v=client.get('/api/observations',headers=H,params={'metric':'Wheat','geography':'Islamabad'}).json()
    assert v[0]['value']==1600 and v[0]['unit']=='PKR per 20 Kg' and v[0]['period']=='2023-01' and v[0]['provenance']['mapping_status']=='validated'
    nat=client.get('/api/observations',headers=H,params={'metric':'Wheat','geography':'Pakistan (17-city average)'}).json();assert nat[0]['value']==1700
    assert client.get('/api/observations',headers=H,params={'metric':'Milk'}).json()==[]                       # needs_review hidden by default
    assert len(client.get('/api/observations',headers=H,params={'metric':'Milk','include_provisional':'true'}).json())==18

SDMX='''<?xml version="1.0"?><message:StructureSpecificData xmlns:message="x"><message:DataSet>
<Series INDICATOR="PCPI_IX" BASE_PER="2015/2016"><Obs TIME_PERIOD="2025-11" OBS_VALUE="100.0"/><Obs TIME_PERIOD="2026-11" OBS_VALUE="110.0"/></Series>
<Series INDICATOR="PCPI_CP_01_IX" BASE_PER="2015/2016"><Obs TIME_PERIOD="2025-11" OBS_VALUE="200.0"/><Obs TIME_PERIOD="2026-11" OBS_VALUE="230.0"/></Series>
<Series INDICATOR="PCPI_CP_01_WT" BASE_PER="_Z"><Obs TIME_PERIOD="2016" OBS_VALUE="34.58"/></Series>
</message:DataSet></message:StructureSpecificData>'''

def test_sdmx_cpi():
    import api_adapters as A
    se=A.parse_sdmx_cpi(SDMX);assert A.is_sdmx(SDMX) and len(se)==3 and se[1]['group']=='Food and non-alcoholic beverages'
    recs=A.sdmx_records(se,'https://pbs.example/CPI.xml');assert '|Food and non-alcoholic beverages|230.0|15.0|34.58|' in recs[0]['text'],recs[0]['text']
    src={'source_id':'cpi','name':'PBS CPI','enabled':True,'evidence_category':'real','license_status':'academic_pilot','domain':'Food and Beverages','country':'Pakistan'}
    with Session(app.engine) as db:db.merge(app.Source(id='cpi',data=src));db.commit()
    res=app.process_sdmx(src,'https://pbs.example/CPI.xml',SDMX);assert res[0]['observations']==5,res
    v=client.get('/api/observations',headers=H,params={'metric':'CPI index – Food','geography':'Pakistan'}).json()
    assert {o['period'] for o in v}=={'2025-11','2026-11'} and v[0]['unit']=='index (2015-2016=100)'
    assert app.process_sdmx(src,'https://pbs.example/CPI.xml',SDMX)[0].get('observations') is None   # same file again: no duplicate observations

def test_bulk_stream_filter():
    import gzip,threading,http.server,functools
    d=Path(tempfile.mkdtemp());T=chr(9);N=chr(10)
    rows=['code'+T+'product_name'+T+'countries_en'+T+'brands']
    for i in range(300):rows.append(f'{i}{T}Product {i}{T}{"Pakistan" if i%3==0 else "France,Germany"}{T}Brand{i%7}')
    (d/'off.csv.gz').write_bytes(gzip.compress(N.join(rows).encode()))
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(d)))
    threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/off.csv.gz'
    src={'source_id':'offbulk','name':'OFF bulk','enabled':True,'evidence_category':'real','license_status':'academic_pilot','domain':'Food and Beverages',
         'source_kind':'REMOTE_FILE','source_url':url,'parser_hint':'bulk_csv:countries_en~pakistan','geography':'Global'}
    with Session(app.engine) as db:db.merge(app.Source(id='offbulk',data=src));db.commit()
    due=client.get('/api/sources/due',headers=H,params={'kind':'REMOTE_FILE','force':'true','bulk':'true'}).json()
    assert [x['source_id'] for x in due]==['offbulk'] and due[0]['mode']=='bulk'
    assert 'offbulk' not in [x['source_id'] for x in client.get('/api/sources/due',headers=H,params={'kind':'REMOTE_FILE','force':'true'}).json()]
    r=client.post('/api/ingest',headers=H,json={'source_id':'offbulk','mode':'bulk','items':[{'url':url}]});assert app.work_once()
    res=client.get('/api/jobs/'+r.json()['job_id'],headers=H).json()['result']['details'][0];srv.shutdown()
    assert res['rows_scanned']==300 and res['rows_kept']==100 and res.get('added')==1,res
    assert (app.STATE/'bulk'/'offbulk.tsv').read_text(encoding='utf8').count(N)==101

def test_background_does_not_crowd_out_dated_evidence():
    """Regression (final evaluation): background chunks used to fill the top-60 pool before being filtered out."""
    from datetime import datetime,timezone
    s={'source_id':'bg','name':'bg','domain':'Food and Beverages','evidence_category':'real','geography':'Pakistan'}
    units=[{'page':0,'text':f'Opening a bakery branch in Rawalpindi: costs, demand and competition. Section {i}: opening a bakery branch in Rawalpindi needs rent, ovens and staff; demand and competition for bakery branches in Rawalpindi.'} for i in range(200)]
    for i in range(0,200,20):app.add_document(s,f'Bakery branch report part {i}','file://r.pdf',units[i:i+20],f'r{i}'.encode(),'',True)
    when=datetime.now(timezone.utc).isoformat()
    app.add_document({**s,'source_id':'news'},'New bakery chain opens branch in Rawalpindi','https://news.example/b',[{'page':0,'text':'A bakery chain opened a new branch in Rawalpindi, citing strong demand for bread and cakes and growing competition.'}],b'news',when,False)
    r=app.search(app.Query(text='opening a bakery branch in Rawalpindi: costs, demand and competition',domain='Food and Beverages',top_k=5))
    assert any('Rawalpindi' in e['metadata']['title'] for e in r['evidence']),[e['metadata']['title'] for e in r['evidence']]
    assert not any(e['metadata']['background'] for e in r['evidence'])
