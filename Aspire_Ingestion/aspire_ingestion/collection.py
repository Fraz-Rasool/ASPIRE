"""Collection scheduling, URL templates and collection records."""
from . import context as state
from .context import Session, datetime, os, parse_qsl, re, timedelta, timezone, urlencode, urlsplit, urlunsplit


def mark_collected(sid,status,items=0,error=''):
 with state.gate,Session(state.engine) as db:
  s=db.get(state.Source,sid)
  if not s:return
  d=dict(s.data);d.update(last_collect_attempt=state.now(),last_collect_status=status,last_collect_items=items)
  if status=='failed':d['collect_failures']=int(d.get('collect_failures') or 0)+1;d['last_collect_error']=error[:300]
  else:d['last_collected']=state.now();d['collect_failures']=0;d.pop('last_collect_error',None)
  s.data=d;db.commit()

state.mark_collected = mark_collected


def redact(url):
 u=urlsplit(str(url or ''))
 if not u.query:return str(url or '')
 return urlunsplit((u.scheme,u.netloc,u.path,urlencode([(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if k.lower() not in state.SECRET_PARAMS]),u.fragment))

state.redact = redact


def resolve_url(s):
 """Fill date and key placeholders in registry URLs; other placeholders ({QUERY}, {INDICATOR}...) need configuration."""
 url=str(s.get('source_url','')).strip();today=datetime.now(timezone.utc).date()
 url=url.replace('{START}',(today-timedelta(days=7)).isoformat()).replace('{END}',today.isoformat()).replace('{TODAY}',today.isoformat())
 if '{API_KEY}' in url:
  var=state.API_KEY_ENV.get(urlsplit(url).netloc.lower(),'API_KEY_'+str(s.get('source_id','')).replace('-','_'))
  if os.environ.get(var):url=url.replace('{API_KEY}',os.environ[var])
 missing=re.findall(r'\{([A-Z_]+)\}',url)
 return (None,'needs_configuration: '+', '.join(missing)) if missing else (url,'')

state.resolve_url = resolve_url


def is_due(s,at):
 last=s.get('last_collected')
 if not last:return True
 try:return datetime.fromisoformat(str(last))+timedelta(hours=float(s.get('refresh_hours') or 24))<=at
 except (ValueError,TypeError):return True

state.is_due = is_due
