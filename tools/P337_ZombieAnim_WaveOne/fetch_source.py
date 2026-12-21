"""Fetch Quaternius' Universal Animation Library (CC0 1.0) from its itch.io page, with no account.

The pack is pay-what-you-want at $0: itch's own page script posts the purchase form's csrf token to
/download_url, which returns the (short-lived) download page; each file then comes from POST <page>/file/<upload_id>
with the same session and token. Writes the zip into work/gated/P337/sources/.
python tools/P337_ZombieAnim_WaveOne/fetch_source.py
"""
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/gated/P337/sources'
BASE = 'https://quaternius.itch.io/universal-animation-library'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers['User-Agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) MakeAlive-P337/1.0'
    p = s.get(BASE + '/purchase', timeout=40)
    p.raise_for_status()
    tok = re.search(r'name="csrf_token" value="([^"]+)"', p.text).group(1)
    r = s.post(BASE + '/download_url', data={'csrf_token': tok}, timeout=40,
               headers={'X-Requested-With': 'XMLHttpRequest', 'Referer': BASE + '/purchase'})
    r.raise_for_status()
    url = r.json()['url']
    d = s.get(url, timeout=40)
    d.raise_for_status()
    tok = re.search(r'name="csrf_token" value="([^"]+)"', d.text).group(1)
    files = re.findall(r'class="download_btn" data-upload_id="(\d+)"[^>]*>([^<]+)', d.text)
    if not files:
        files = [(m, 'pack.zip') for m in re.findall(r'data-upload_id="(\d+)"', d.text)]
    print('FILES', files, flush=True)
    for uid, name in files:
        # itch's extern.min.js (upload_upload): POST /<game-slug>/file/<upload_id>?source=game_download on the
        # creator's subdomain, with the download page's csrf token in the form body.
        f = s.post('%s/file/%s' % (BASE, uid), params={'source': 'game_download', 'after_download_lightbox': '1', 'as_props': '1'},
                   data={'csrf_token': tok}, timeout=60,
                   headers={'X-Requested-With': 'XMLHttpRequest', 'Referer': url})
        if f.status_code != 200:
            print('FAIL', uid, f.status_code, f.text[:300], flush=True)
            continue
        fu = f.json()['url']
        safe = re.sub(r'[^A-Za-z0-9._-]+', '_', name.strip())
        dest = OUT / safe
        with s.get(fu, stream=True, timeout=300) as g:
            g.raise_for_status()
            with open(dest, 'wb') as o:
                for chunk in g.iter_content(1 << 20):
                    o.write(chunk)
        print('SAVED', dest, dest.stat().st_size, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
