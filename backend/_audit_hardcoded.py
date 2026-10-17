"""Audit all HTML pages for visible hardcoded English text NOT wrapped in data-i18n.

Flags text nodes inside body elements (h1-h3, button, label, a, span, th, td,
option, p, li, title, placeholder attributes) that are not empty, not purely
whitespace/punctuation, not data attributes, and not inside script/style tags.
"""
import re, os, glob

ROOT = r'D:\MTFOODA\full stack & python\full stack\Menu'

IGNORE_DIRS = ('node_modules', 'uploads', '__pycache__', 'backend')

TAG_RE = re.compile(r'<(h[1-3]|button|label|a|span|th|td|option|p|li|legend|title)\b[^>]*>([^<]{2,})</\1>', re.S | re.I)
PLACEHOLDER_RE = re.compile(r'<input[^>]*placeholder="([^"]{2,})"', re.I)
ATTR_RE = re.compile(r' data-i18n(?:-html|-placeholder)?=')

def strip_tags(s):
    return re.sub(r'<[^>]+>', ' ', s).strip()

SKIP_WORDS = ('data-', 'aria-', '{{', '{%', '{{}}', '${', 'id=', 'class=', 'style=', 'itemscope')

def look_hardcoded(content):
    hits = []
    # Remove script/style blocks
    content = re.sub(r'<(script|style)\b.*?</\1>', ' ', content, flags=re.S | re.I)
    # Strip comments
    content = re.sub(r'<!--.*?-->', ' ', content, flags=re.S)
    for m in TAG_RE.finditer(content):
        tag, inner = m.group(1), m.group(2)
        text = strip_tags(inner)
        if not text or len(text) < 2:
            continue
        if any(sk in text for sk in SKIP_WORDS):
            continue
        if text.strip() in ('...', '…', '—', '-', '&nbsp;'):
            continue
        # If the whole tag already has data-i18n, skip it
        full = m.group(0)
        if ATTR_RE.search(full.split('>', 1)[0]):
            continue
        # Pure emoji / punctuation only
        if re.fullmatch(r'[\s\W_]+', text, flags=re.UNICODE):
            continue
        hits.append((m.start(), tag, text[:60]))
    for m in PLACEHOLDER_RE.finditer(content):
        ph = m.group(1)
        if re.fullmatch(r'[\s\W_]+', ph):
            continue
        hits.append((m.start(), 'placeholder', ph[:60]))
    return hits

total_files = 0
total_hits = 0
for path in glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True):
    rel = os.path.relpath(path, ROOT).replace('\\', '/')
    if any(ig in rel for ig in IGNORE_DIRS):
        continue
    with open(path, 'r', encoding='utf-8-sig') as fh:
        content = fh.read()
    hits = look_hardcoded(content)
    if hits:
        total_files += 1
        total_hits += len(hits)
        print(f'--- {rel} ({len(hits)} hits)')
        for pos, tag, text in hits[:12]:
            print(f'    [{tag}] {text}')

print(f'\nFiles with hardcoded text: {total_files}, total hits: {total_hits}')