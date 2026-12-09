import base64
import json
import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = src.parent / 'mj_ui_bundles'
dst.mkdir(exist_ok=True)
targets = {
    520: ('prefabs', '$0qqs86vvx-2$d224jmac_a_pwwtzzeeg@_95f866d3a3993641254e.majset'),
    537: ('chs', '$0qqs86vvx-2$d224jd_88@ciuaac6_ebc5ef8f4d8004ac36c6.majset'),
    539: ('chs_t', '$0qqs86vvx-2$d224jd_88@ciubxcce8_2d7c33125a38485648ea.majset'),
    540: ('common', '$0qqs86vvx-2$d224jd_88@cpopssddf9_9046db75de5644170a12.majset'),
}
entries = json.loads(src.read_text(encoding='utf-8-sig'))['log']['entries']
from urllib.parse import urlsplit, unquote
for index, (label, name) in targets.items():
    candidates = [e for e in entries if unquote(urlsplit(e.get('request', {}).get('url', '')).path).rsplit('/', 1)[-1] == name]
    c = next((e['response']['content'] for e in candidates if e.get('response', {}).get('content', {}).get('text') and e['response']['content'].get('encoding') == 'base64'), None)
    if c is None:
        print(f'[SKIP] {label}: no base64 response')
        continue
    data = base64.b64decode(c['text'])
    path = dst / f'{label}.majset'
    path.write_bytes(data)
    print(f'[OK] {path.name}: {len(data):,} bytes; header={data[:8]!r}')
print(f'Output: {dst}')
