import os, re
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pattern = re.compile(r'^const API = window\.APP_API \|\| \{\};\r?\n', re.M)
changed = []
for dirpath, dirs, files in os.walk(root):
    dirs[:] = [d for d in dirs if d not in ('backend', 'migrations', 'node_modules', '.git', '__pycache__', 'images', 'data')]
    for f in files:
        if not f.endswith('.js'):
            continue
        p = os.path.join(dirpath, f)
        rel = os.path.relpath(p, root).replace('\\', '/')
        if rel == 'js/api.js':
            continue  # single source of truth keeps its declaration
        with open(p, 'r', encoding='utf-8') as fh:
            content = fh.read()
        new_content, n = pattern.subn('', content, count=1)
        if n:
            with open(p, 'w', encoding='utf-8', newline='') as fh:
                fh.write(new_content)
            changed.append(rel)
print('Fixed %d files:' % len(changed))
for c in sorted(changed):
    print(' -', c)