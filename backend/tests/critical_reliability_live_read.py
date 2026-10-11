"""Reuse secure read-only role/history harness with a separate phase artifact.
No application mutation, public object GET, paid AI or credential output.
"""
from pathlib import Path
legacy=Path(__file__).with_name('reliability_live_read.py')
source=legacy.read_text(encoding='utf-8').replace('docs/reliability-live-read-evidence.json','docs/critical-reliability-live-read-evidence.json')
source=source.replace("item['result'] = 'ACCEPTED'", "item['result'] = 'PASS'")
exec(compile(source,str(legacy),'exec'),{'__name__':'__main__','__file__':str(legacy)})
