"""Shared date, hashing and URL helpers."""
from . import context as state
from .context import Q, datetime, hashlib, parse_qsl, pd, timezone, urlencode, urlsplit, urlunsplit


def now():return datetime.now(timezone.utc).isoformat()

state.now = now


def digest(b):return hashlib.sha256(b).hexdigest()

state.digest = digest


def canonical(u):
 p=urlsplit(u);return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path,urlencode([(k,v) for k,v in parse_qsl(p.query) if not k.startswith('utm_')]),''))

state.canonical = canonical


def clean(s):return Q.clean_text(s)

state.clean = clean


def _flag(v):return str(v).strip().lower() in ('true','1','yes')

state._flag = _flag


def parse_published(value):
 try:return pd.to_datetime(value,utc=True).isoformat() if value else ''
 except Exception:return ''

state.parse_published = parse_published


def parse_date(value):
 text=str(value).strip()
 for fmt in ['%m-%d-%Y','%m/%d/%Y','%B %Y','%Y-%m-%d']:
  try:return datetime.strptime(text,fmt).strftime('%Y-%m')
  except ValueError:pass
 raise ValueError('Unrecognized month: '+text)

state.parse_date = parse_date


def file_sha256(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

state.file_sha256 = file_sha256
