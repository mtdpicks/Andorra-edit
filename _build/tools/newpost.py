#!/usr/bin/env python3
"""Build a new Journal post for The Andorra Edit from a spec file.

    python3 _build/tools/newpost.py SPEC.py 2026-12-12 "12 December 2026" --pos "50% 50%" \
        --after existing-menu-slug --label "Menu label"

SPEC.py defines Z (slug, img, seo, title, short, kicker, desc, excerpt[, section]), BODY and FAQ,
with internal links written as {L:slug}. The script clones the latest post as a template and updates:
the new page, the Journal (featured story and list), the homepage's latest three stories, the Journal
menu tiles on every page, the sitemap, the menu link (optional) and the preview copy
(/home/claude/work/andorra-preview.html) if it exists. Run optimize.py afterwards.
"""
import re, sys, os, json, glob, html, argparse, importlib.util

SITE = '/home/claude/andorra-edit'
PV = '/home/claude/work/andorra-preview.html'
BASE = 'https://www.andorraedit.com'
SECTIONS = {'Ski and winter': 'skiing', 'Ski': 'skiing', 'Living': 'living-in-andorra', 'Travel': 'getting-to-andorra',
            'Food': 'restaurants-and-food', 'Eat': 'restaurants-and-food', 'Stay': 'where-to-stay', 'Spa': 'spas',
            'Shopping': 'shopping', 'Outdoors': 'things-to-do', 'Culture': 'things-to-do', 'Activities': 'things-to-do',
            'Explore': 'things-to-do', 'Nightlife': 'things-to-do'}
NAV = {'things-to-do': 'Activities', 'skiing': 'Ski', 'spas': 'Spa', 'where-to-stay': 'Stay',
       'summer-hiking-horse-riding': 'Summer', 'shopping': 'Shop', 'restaurants-and-food': 'Eat',
       'getting-to-andorra': 'Travel', 'living-in-andorra': 'Living'}
PIX = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"


def pages():
    out = []
    for f in sorted(glob.glob(SITE + '/*.html')):
        t = open(f, encoding='utf-8').read()
        if 'http-equiv="refresh"' in t[:600]:
            continue
        out.append(f)
    return out


def links(t, mode):
    pre = '/' if mode == 'static' else '#/'
    return re.sub(r'\{L:([a-z0-9-]+)\}', lambda m: pre + ('' if m.group(1) == 'index' else m.group(1)), t)


def esc_attr(s):
    return html.escape(s, quote=True)


def srcset(base, widths, ext):
    return ', '.join(f'{base}-{w}.{ext} {w}w' for w in widths if os.path.exists(f'{SITE}/{base}-{w}.{ext}'))


def mid_w(widths):
    return 1400 if 1400 in widths else max(w for w in widths if w <= 1400) if any(w <= 1400 for w in widths) else widths[0]


def load_spec(p):
    sp = importlib.util.spec_from_file_location('spec', p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m.Z, m.BODY, getattr(m, 'FAQ', [])


def read_time(body):
    words = len(re.sub(r'<[^>]+>', ' ', body).split())
    return max(2, round(words / 250))


def latest_slug():
    b = open(SITE + '/blog.html', encoding='utf-8').read()
    return re.search(r'<!--jfeat--><a class="jfeat" href="/([^"]+)"', b).group(1)


def short_of(slug):
    t = open(f'{SITE}/{slug}.html', encoding='utf-8').read()
    return re.search(r'<p class="crumb">.*? / ([^<]+)</p>', t).group(1)


def build(specfile, iso, human, pos, after, label, preview_only=False, prev=None):
    Z, BODY, FAQ = load_spec(specfile)
    slug = Z['slug']
    assert preview_only or not os.path.exists(f'{SITE}/{slug}.html'), f'{slug}.html already exists'
    base, widths, W, H, alt = Z['img']
    hub = Z.get('section') or SECTIONS[Z['kicker']]
    sec_label = NAV[hub]
    prev = prev or latest_slug()
    prev_short = short_of(prev)
    tpl = open(f'{SITE}/{prev}.html', encoding='utf-8').read()
    mw = mid_w(widths)
    url = f'{BASE}/{slug}'
    img_url = f'{BASE}/{base}-{mw}.webp'
    seo, desc = Z['seo'], Z['desc']
    s = tpl
    s = re.sub(r'<title>.*?</title>', lambda m: f'<title>{html.escape(seo, quote=False)}</title>', s, count=1)
    s = re.sub(r'<meta name="description" content="[^"]*">', lambda m: f'<meta name="description" content="{esc_attr(desc)}">', s, count=1)
    s = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">', lambda m: f'<meta property="og:title" content="{esc_attr(seo)}">', s, count=1)
    s = re.sub(r'<meta property="og:description" content="[^"]*">', lambda m: f'<meta property="og:description" content="{esc_attr(desc)}">', s, count=1)
    s = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{img_url}">', s, count=1)
    # structured data
    lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    title_plain = html.unescape(Z['title'])
    for raw in lds:
        d = json.loads(raw)
        t = d.get('@type')
        if t == 'BlogPosting':
            d.update({'headline': title_plain, 'description': html.unescape(desc), 'image': img_url,
                      'datePublished': iso, 'dateModified': iso, 'mainEntityOfPage': url})
            new = json.dumps(d, ensure_ascii=False)
        elif t == 'BreadcrumbList':
            d['itemListElement'][1].update({'name': sec_label, 'item': f'{BASE}/{hub}'})
            d['itemListElement'][2].update({'name': html.unescape(Z['short']), 'item': url})
            new = json.dumps(d, ensure_ascii=False)
        elif t == 'FAQPage':
            if not FAQ:
                s = s.replace(f'<script type="application/ld+json">{raw}</script>', '', 1)
                continue
            d['mainEntity'] = [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in FAQ]
            new = json.dumps(d, ensure_ascii=False)
        else:
            continue
        s = s.replace(raw, new, 1)
    if FAQ and '"@type": "FAQPage"' not in s:
        faq = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in FAQ]}
        s = s.replace('</head>', f'<script type="application/ld+json">{json.dumps(faq, ensure_ascii=False)}</script></head>', 1)
    # hero
    av, wb = srcset(base, widths, 'avif'), srcset(base, widths, 'webp')
    pic = (f'<picture>' + (f'<source type="image/avif" srcset="{av}" sizes="100vw">' if av else '') +
           f'<source type="image/webp" srcset="{wb}" sizes="100vw"><img src="{base}-{mw}.webp" width="{W}" height="{H}" '
           f'style="object-position:{pos}" fetchpriority="high" decoding="async" alt="{esc_attr(alt)}"></picture>')
    a = s.find('<section class="pagehead photo post-head">')
    p1 = s.find('<picture>', a); p2 = s.find('</picture>', p1) + 10
    s = s[:p1] + pic + s[p2:]
    s = re.sub(r'<p class="crumb">.*?</p>', f'<p class="crumb"><a href="/">Home</a> / <a href="/{hub}">{sec_label}</a> / {Z["short"]}</p>', s, count=1)
    s = re.sub(r'<h1>.*?</h1>', lambda m: f'<h1>{Z["title"]}</h1>', s, count=1)
    s = re.sub(r'<p class="byline">By Rachel, <time datetime="[^"]*">[^<]*</time></p>',
               f'<p class="byline">By Rachel, <time datetime="{iso}">{human}</time></p>', s, count=1)
    b1 = s.find('</p>', s.find('<p class="byline">')) + 4
    b2 = s.find('<aside class="author-box">')
    s = s[:b1] + '\n' + links(BODY.strip(), 'static') + '\n' + s[b2:]
    s = re.sub(r'<div class="next"><a href="/blog"><small>Back to</small>The Journal</a><a href="/[^"]*"><small>Next article</small>[^<]*</a></div>',
               f'<div class="next"><a href="/blog"><small>Back to</small>The Journal</a><a href="/{prev}"><small>Next article</small>{prev_short}</a></div>', s, count=1)
    assert 'Cotton' not in s
    if not preview_only:
        open(f'{SITE}/{slug}.html', 'w', encoding='utf-8').write(s)

    cat = re.sub(r'[^a-z0-9]+', '-', Z['kicker'].lower()).strip('-')
    rt = read_time(BODY)
    ex = Z['excerpt']
    title = Z['title']
    av8 = srcset(base, [w for w in widths if w <= 1400], 'avif')
    wb8 = srcset(base, [w for w in widths if w <= 1400], 'webp')
    t_h = round(800 * H / W)

    def jfeat(mode):
        href = '/' + slug if mode == 'static' else '#/' + slug
        if mode == 'static':
            img = ('<picture>' + (f'<source type="image/avif" srcset="{av8}" sizes="(max-width:760px) 100vw, 50vw">' if av8 else '') +
                   f'<source type="image/webp" srcset="{wb8}" sizes="(max-width:760px) 100vw, 50vw"><img src="{base}-{mw}.webp" width="{W}" height="{H}" loading="eager" decoding="async" alt="{esc_attr(alt)}"></picture>')
        else:
            img = f'<img src="{base}-{mw}.webp" alt="{esc_attr(alt)}" decoding="async">'
        return (f'<a class="jfeat" href="{href}"><div class="jf-img">{img}</div><div class="jf-txt"><p class="jf-label">Latest story</p>'
                f'<h2>{title}</h2><p class="jf-ex">{ex}</p><p class="jf-meta"><time datetime="{iso}">{human}</time><span>{rt} min read</span></p></div></a>')

    def li(mode, hidden):
        href = '/' + slug if mode == 'static' else '#/' + slug
        if mode == 'static':
            img = ('<picture>' + (f'<source type="image/avif" srcset="{av8}" sizes="(max-width:600px) 100vw, 33vw">' if av8 else '') +
                   f'<source type="image/webp" srcset="{wb8}" sizes="(max-width:600px) 100vw, 33vw"><img src="{base}-{mw}.webp" width="{W}" height="{H}" loading="lazy" decoding="async" alt="{esc_attr(alt)}"></picture>')
        else:
            img = f'<img src="{base}-800.webp" width="{W}" height="{H}" loading="lazy" decoding="async" alt="{esc_attr(alt)}">'
        return (f'<li style="list-style:none" data-cat="{cat}"{" hidden" if hidden else ""}><a href="{href}"><div class="ph">{img}</div>'
                f'<p class="kicker">{Z["kicker"]}</p><h3>{title}</h3><p>{ex}</p><p class="jm"><time datetime="{iso}">{human}</time><span class="rt">{rt} min read</span></p></a></li>')

    def journal(t, mode):
        a = t.find('<!--jfeat-->'); b = t.find('</a>', a) + 4
        t = t[:a] + '<!--jfeat-->' + jfeat(mode) + t[b:]
        u = t.find('<!--/jfeat--><ul class="posts" style="padding:0">') + len('<!--/jfeat--><ul class="posts" style="padding:0">')
        rest = t[u:].replace(' hidden><a href=', '><a href=', 1)
        return t[:u] + li(mode, True) + rest

    def home(t, mode):
        key = '<ul class="posts" style="padding:0"><li style="list-style:none" data-cat='
        a = t.find(key)
        assert a >= 0
        u = a + len('<ul class="posts" style="padding:0">')
        e = t.find('</ul>', u)
        items = re.findall(r'<li style="list-style:none".*?</li>', t[u:e], re.S)
        new = li(mode, False) + ''.join(items[:max(0, len(items) - 1)])
        return t[:u] + new + t[e:]

    def tiles(t, mode):
        href = '/' + slug if mode == 'static' else '#/' + slug
        short = Z['short']
        for cls, attr in (('mtile', 'data-msrc' if mode == 'static' else 'src'), ('dtile', 'src')):
            box = 'mtiles' if cls == 'mtile' else 'dtiles'
            i = t.find(f'<span class="{box}"><a class="{cls}" href="{"/" if mode == "static" else "#/"}{prev}"')
            if i < 0:
                continue
            # rebuild: new tile + first two existing tiles
            seg_end = t.find('</a></span>', i) + 4
            olds = re.findall(rf'<a class="{cls}".*?</a>', t[i:seg_end], re.S)
            img = (f'<img src="{PIX}" data-msrc="{base}-800.webp"' if attr == 'data-msrc' else f'<img src="{base}-800.webp"')
            new_tile = f'<a class="{cls}" href="{href}">{img} width="800" height="{t_h}" alt="{esc_attr(alt)}" loading="lazy" decoding="async"><span class="mcap">{short}</span></a>'
            t = t[:i] + f'<span class="{box}">' + new_tile + ''.join(olds[:2]) + t[seg_end:]
        return t

    # Journal, home, tiles on static pages
    n_t = 0
    bp = SITE + '/blog.html'; ip = SITE + '/index.html'
    if preview_only:
        bp = None
    if bp:
        nb = journal(open(bp, encoding='utf-8').read(), 'static')
        ni = home(open(ip, encoding='utf-8').read(), 'static')
        open(bp, 'w', encoding='utf-8').write(nb)
        open(ip, 'w', encoding='utf-8').write(ni)
        for f in pages():
            t = open(f, encoding='utf-8').read(); o = t
            t = tiles(t, 'static')
            if after and label:
                mi = t.find('<main') if '<main' in t else len(t)
                t = re.sub(rf'(<a href="/{re.escape(after)}">[^<]*</a>)', rf'\1<a href="/{slug}">{label}</a>', t[:mi]) + t[mi:]
            if t != o:
                n_t += 1
                open(f, 'w', encoding='utf-8').write(t)
        # sitemap
        sm = open(SITE + '/sitemap.xml', encoding='utf-8').read()
        if f'/{slug}<' not in sm:
            sm = sm.replace('</urlset>', f'  <url><loc>{url}</loc><lastmod>{iso}</lastmod></url>\n</urlset>')
            open(SITE + '/sitemap.xml', 'w', encoding='utf-8').write(sm)
    # preview
    pv_done = False
    if os.path.exists(PV):
        p = open(PV, encoding='utf-8').read()
        if f'data-page="{slug}"' not in p:
            st = open(f'{SITE}/{slug}.html', encoding='utf-8').read()
            m1 = st.find('<main>') + 6; m2 = st.find('</main>')
            inner = st[m1:m2]
            inner = re.sub(r'<source type="image/avif"[^>]*>', '', inner)
            inner = re.sub(r'href="/([a-z0-9-]*)"', lambda m: f'href="#/{m.group(1)}"', inner)
            seg = f'<div class="page" data-page="{slug}" data-title="{esc_attr(seo)}" hidden>{inner}</div>\n'
            k = p.find(f'<div class="page" data-page="{prev}"')
            p = p[:k] + seg + p[k:]
            kb = p.find('data-page="blog"'); eb = p.find('<div class="page"', kb + 10)
            p = p[:kb] + journal(p[kb:eb], 'preview') + p[eb:]
            p = tiles(p, 'preview')
            if after and label:
                pk = p.find('<div class="page"')
                p = re.sub(rf'(<a href="#/{re.escape(after)}">[^<]*</a>)', rf'\1<a href="#/{slug}">{label}</a>', p[:pk]) + p[pk:]
            # home list in preview, if present
            key = f'<ul class="posts" style="padding:0"><li style="list-style:none" data-cat="'
            for mm in re.finditer(re.escape(key), p):
                frag = p[mm.start():mm.start() + 400]
                if f'href="#/{prev}"' in frag and ' hidden>' not in frag[:160]:
                    p = p[:mm.start()] + home(p[mm.start():], 'preview')
                    break
            open(PV, 'w', encoding='utf-8').write(p)
            pv_done = True
    print(f'built {slug}: prev={prev} section={sec_label} pages-touched={n_t} preview={pv_done} read={rt} min')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('spec'); ap.add_argument('iso'); ap.add_argument('human')
    ap.add_argument('--pos', default='50% 50%'); ap.add_argument('--after'); ap.add_argument('--label')
    ap.add_argument('--preview-only', action='store_true'); ap.add_argument('--prev')
    a = ap.parse_args()
    build(a.spec, a.iso, a.human, a.pos, a.after, a.label, a.preview_only, a.prev)
