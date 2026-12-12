#!/usr/bin/env python3
"""Swap a post's header photo everywhere it appears for that post.

    python3 _build/tools/swapimg.py SLUG OLD_BASE NEW_BASE W H "ALT" "50% 50%"

In the post's own page every use of OLD_BASE is replaced; on other pages and in the preview only
inside links to that post (Journal tiles, list cards, featured story), so other pages keep OLD_BASE.
Widths come from the NEW_BASE-<w>.webp files on disk.
"""
import re, sys, glob, os, html
SITE = '/home/claude/andorra-edit'; PV = '/home/claude/work/andorra-preview.html'
slug, old, new, W, H, alt, pos = sys.argv[1:8]; W, H = int(W), int(H)
neww = sorted(int(re.search(r'-(\d+)\.webp$', f).group(1)) for f in glob.glob(f'{SITE}/{new}-*.webp'))
oldw = sorted(int(re.search(r'-(\d+)\.webp$', f).group(1)) for f in glob.glob(f'{SITE}/{old}-*.webp'))
mid = 1400 if 1400 in neww else neww[-1]
alt_e = html.escape(alt, quote=True)

def fix(t):
    # srcset lists: rebuild for the new widths
    def ss(m):
        ext = m.group(1)
        return ', '.join(f'{new}-{w}.{ext} {w}w' for w in neww if os.path.exists(f'{SITE}/{new}-{w}.{ext}'))
    t = re.sub(rf'{re.escape(old)}-\d+\.(avif|webp) \d+w(?:, {re.escape(old)}-\d+\.\1 \d+w)*', ss, t)
    # single file references
    def one(m):
        w = int(m.group(1)); ext = m.group(2)
        nw = 800 if w <= 800 else (mid if w <= 1400 else neww[-1])
        return f'{new}-{nw}.{ext}'
    t = re.sub(rf'{re.escape(old)}-(\d+)\.(avif|webp)', one, t)
    return t

def fix_img_tags(t):
    def tag(m):
        s = m.group(0)
        if new not in s: return s
        s = re.sub(r'alt="[^"]*"', f'alt="{alt_e}"', s)
        if 'width="800"' in s and ('data-msrc' in s or 'class="dtile"' in s or re.search(rf'{new}-800\.webp"', s) and 'mtile' in s):
            s = re.sub(r'height="\d+"', f'height="{round(800*H/W)}"', s)
        else:
            s = re.sub(r'width="\d+"', f'width="{W}"', s, 1); s = re.sub(r'height="\d+"', f'height="{H}"', s, 1)
        s = re.sub(r'object-position:[^;"]*', f'object-position:{pos}', s)
        return s
    return re.sub(r'<img [^>]*>', tag, t)

def tiles_fix(t):
    # menu tiles have width 800 and a scaled height
    def tg(m):
        s = m.group(0)
        if new in s and 'width="800"' in s:
            s = re.sub(r'height="\d+"', f'height="{round(800*H/W)}"', s)
        return s
    return re.sub(r'<a class="[md]tile"[^>]*>.*?</a>', tg, t, flags=re.S)

def in_links(t, pre):
    def a(m):
        s = m.group(0)
        if old not in s: return s
        return tiles_fix(fix_img_tags(fix(s))) if 'tile' in s[:40] else fix_img_tags(fix(s))
    return re.sub(rf'<a [^>]*href="{re.escape(pre + slug)}"[^>]*>.*?</a>', a, t, flags=re.S)

n = 0
for f in glob.glob(SITE + '/*.html'):
    t = open(f, encoding='utf-8').read(); o = t
    if os.path.basename(f) == slug + '.html':
        t = fix_img_tags(fix(t))
    else:
        t = in_links(t, '/')
    if t != o:
        open(f, 'w', encoding='utf-8').write(t); n += 1
if os.path.exists(PV):
    p = open(PV, encoding='utf-8').read()
    k = p.find(f'<div class="page" data-page="{slug}"'); e = p.find('<div class="page"', k + 10)
    p = p[:k] + fix_img_tags(fix(p[k:e])) + p[e:]
    p = in_links(p, '#/')
    open(PV, 'w', encoding='utf-8').write(p)
print('pages changed', n)
