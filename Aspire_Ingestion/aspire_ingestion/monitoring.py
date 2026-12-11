"""Alerts, reports and source health checks."""
from . import context as state
from .context import json


def read_alerts(limit=50,since=''):
 p=state.STATE/'alerts.jsonl'
 if not p.exists():return []
 rows=[json.loads(l) for l in p.read_text(encoding='utf8').splitlines() if l.strip()]
 return [r for r in rows if r.get('at','')>=since][-limit:]

state.read_alerts = read_alerts
