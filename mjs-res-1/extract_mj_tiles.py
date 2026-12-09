"""Extract Mahjong Soul tile asset bundles from a local HAR; fetch missing public assets unless --offline."""
import argparse
import base64
import json
from pathlib import Path
from urllib.parse import urlsplit, unquote, quote
from urllib.request import Request, urlopen

# Bundle IDs from the previously decoded BundleInfoSO, version 4.0.51.
TARGETS = {
    'default_face': (4376, 'uwv8ssu@8b6258224gelc_be-fhjf0s1ggibqlln@wc-b-1vvxn_f5109c34cc32daa230ba.majset', 635514),
    'default_skin': (4334, 'uwv8ssu@8b1@002ecj7-bd-umvaac9kffh4q@797vpprh_c310453cb26d5fde13b5.majset', None),
    'table_materials': (5588, '9ux7zauuw_@zz1dbm8@hb99$ncwiwohtggi__cb52a21df187d0e7402b.majset', 32364),
    'table_meshes': (5589, '9ux7zauuw_@zz1dbm8@hb99$ngvlcce8_b685ce9569da2a70ab4a.majset', 107911),
    'table_prefabs': (5590, '9ux7zauuw_@zz1dbm8@hb99$qthjfheeg@_d4250394e58193eae743.majset', 72341),
    'table_textures': (5591, '9ux7zauuw_@zz1dbm8@hb99$ug0xzxlffh$_c6d0290ce4e3a3fca003.majset', 846668),
    'necessary_textures': (5355, '4wvy-axbjxxzi8olnl-779z_7a2ff1ce1e53c74ecdf6.majset', 574760),
    'necessary_materials': (5353, '4wvy-axbjxxzb4k@kc9h88@0_2fbec3bad3232a4b29ae.majset', 85209),
}
BASE = 'https://game.maj-soul.com/assetbundles/DXT/'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('har', type=Path)
    parser.add_argument('--offline', action='store_true', help='Only extract stored HAR response bodies')
    args = parser.parse_args()
    dst = args.har.parent / 'mj_tile_bundles'
    dst.mkdir(exist_ok=True)
    entries = json.loads(args.har.read_text(encoding='utf-8-sig'))['log']['entries']
    by_name = {}
    for e in entries:
        req = e.get('request', {})
        u = req.get('url', '')
        if req.get('method') != 'GET' or urlsplit(u).hostname != 'game.maj-soul.com':
            continue
        name = unquote(urlsplit(u).path).rsplit('/', 1)[-1]
        by_name.setdefault(name, []).append(e)
    ok = 0
    for label, (bid, name, expected) in TARGETS.items():
        path = dst / (label + '.majset')
        candidates = by_name.get(name, [])
        try:
            data = None
            source = ''
            for e in candidates:
                c = e.get('response', {}).get('content', {})
                if c.get('encoding') == 'base64' and c.get('text'):
                    try:
                        candidate = base64.b64decode(c['text'], validate=True)
                    except (ValueError, TypeError):
                        continue
                    if candidate.startswith(b'UnityFS\0') and (expected is None or len(candidate) == expected):
                        data = candidate
                        source = 'HAR'
                        break
            if data is None and not args.offline:
                # Only public game assets; no cookies, auth headers, or API calls.
                # For a bundle absent from the HAR, infer its URL from the same DXT directory.
                url = candidates[0]['request']['url'] if candidates else BASE + quote(name, safe='@$-_')
                if not candidates:
                    print(f'[INFO] {label}: URL inferred from resource index')
                req = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'})
                with urlopen(req, timeout=30) as res:
                    data = res.read(32 * 1024 * 1024 + 1)
                source = 'HTTP'
            if data is None:
                print(f'[SKIP] {label} (ID {bid}): no stored body')
                continue
            if len(data) > 32 * 1024 * 1024:
                raise ValueError('unexpectedly large response')
            if not data.startswith(b'UnityFS\0'):
                raise ValueError(f'not standard UnityFS: {data[:16].hex()}')
            if expected is not None and len(data) != expected:
                raise ValueError(f'size differs from capture: {len(data)} != {expected}')
            path.write_bytes(data)
            ok += 1
            print(f'[OK] {path.name} (ID {bid}) {len(data):,} B [{source}]')
        except Exception as exc:
            print(f'[FAIL] {label} (ID {bid}): {exc}')
    print(f'\n{ok}/{len(TARGETS)} bundles saved to {dst}')

if __name__ == '__main__':
    main()
