# -*- coding: utf-8 -*-
"""Find JS files that render hardcoded sidebar nav labels or section titles."""
import io, os, re

ROOT = r'D:\MTFOODA\full stack & python\full stack\Menu'

for dirpath, _, files in os.walk(ROOT):
    if any(x in dirpath for x in ('node_modules', '__pycache__', 'backend', 'uploads')):
        continue
    for fn in files:
        if not fn.endswith('.js'):
            continue
        p = os.path.join(dirpath, fn)
        rel = os.path.relpath(p, ROOT).replace('\\', '/')
        s = io.open(p, encoding='utf-8').read()
        # nav array with hardcoded label
        if re.search(r"label:\s*'[A-Z]", s) and ('RESTAURANT_NAV' in s or 'BRANCH_NAV' in s or 'NAV = [' in s):
            labels = re.findall(r"label:\s*'([^']+)'", s)
            print(f'NAV {rel}: {labels}')
        # other hardcoded visible strings
        hard = []
        for q in ("'", '"'):
            pat = re.compile(q + r'([A-Z][^' + q + r']{2,40})' + q)
            for m in pat.finditer(s):
                t = m.group(1)
                if re.match(r"^(console|const|let|var|function|return|import|export|class|new |if |else|document|window|INTERNAL|CLIENT|SERVER|ENOENT)", t):
                    continue
                if any(x in t for x in ('${', ' data-', '<', '>', '://', 'id=', 'class=')):
                    continue
                hard.append(t)
        if hard:
            print(f'  {rel}: {sorted(set(hard))[:8]}')