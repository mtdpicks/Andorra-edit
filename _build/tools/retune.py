#!/usr/bin/env python3
"""Apply exact text replacements to a page and its preview segment. Each edit: (old, new, count or None)."""
import sys
SITE='/home/claude/andorra-edit'; PV='/home/claude/work/andorra-preview.html'
def page(slug, edits, preview=True):
    f=f'{SITE}/{slug}.html'; s=open(f,encoding='utf-8').read()
    for old,new,n in edits:
        c=s.count(old)
        assert c>0, f'{slug}: not found: {old[:70]}'
        if n is not None: assert c==n, f'{slug}: {c} != {n}: {old[:60]}'
        s=s.replace(old,new)
    open(f,'w',encoding='utf-8').write(s)
    if preview:
        p=open(PV,encoding='utf-8').read(); k=p.find(f'<div class="page" data-page="{slug}"'); e=p.find('<div class="page"',k+10)
        seg=p[k:e]
        for old,new,n in edits:
            seg=seg.replace(old.replace('href="/','href="#/'),new.replace('href="/','href="#/'))
        open(PV,'w',encoding='utf-8').write(p[:k]+seg+p[e:])
