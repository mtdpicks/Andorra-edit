#!/usr/bin/env python3
"""Check internal links across the site: broken targets and pages nothing links to."""
import re, glob, os
SITE = '/home/claude/andorra-edit'
pages = {}
for f in glob.glob(SITE + '/*.html'):
    s = open(f, encoding='utf-8').read()
    pages[os.path.basename(f)[:-5]] = s
live = {k for k, s in pages.items() if 'http-equiv="refresh"' not in s[:600]}
inbound = {k: 0 for k in live}
broken = []
for k in live:
    s = pages[k]
    a = s.find('<main'); m = s[a:s.find('</main>')] if a > 0 else ''
    for h in set(re.findall(r'href="/([a-z0-9-]*)(?:#[^"]*)?"', s)):
        t = h or 'index'
        if t not in pages:
            broken.append((k, h))
    for h in set(re.findall(r'href="/([a-z0-9-]+)(?:#[^"]*)?"', m)):
        if h in inbound and h != k:
            inbound[h] += 1
orph = sorted(k for k, n in inbound.items() if n == 0 and k not in ('index', '404', 'blog'))
print('broken:', broken[:20], len(broken))
print('orphans (no in-body links):', orph[:30], len(orph))
