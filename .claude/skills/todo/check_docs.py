#!/usr/bin/env python3
"""List file paths named in a project's docs that don't exist.

Run from the repo root:  python3 check_docs.py [repo root]
Checks paths written in `backticks` in CLAUDE.md, README.md and docs/**/*.md.
Skips URLs, absolute paths, bare file names, patterns (<x>, *, $), git-ignored
paths, and docs/changelog.md (old entries are history, not edited).
"""
import pathlib
import re
import subprocess
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
docs = [p for p in (root / 'CLAUDE.md', root / 'README.md') if p.exists()]
if (root / 'docs').is_dir():
    docs += [p for p in sorted((root / 'docs').rglob('*.md'))
             if p.name.lower() != 'changelog.md']

try:
    tracked = subprocess.run(['git', 'ls-files'], cwd=root, capture_output=True,
                             text=True).stdout.split()
except OSError:
    tracked = []
dirs = {str(d) for t in tracked for d in pathlib.Path(t).parents}

EXT = re.compile(r'\.(py|md|js|ts|tsx|jsx|json|jsonl|html|css|sh|toml|yaml|yml|txt|png|gif|plist|swift|kt|sql|env)$')


def ignored(path):
    r = subprocess.run(['git', 'check-ignore', '-q', path], cwd=root)
    return r.returncode == 0


def exists(token, doc):
    t = token.rstrip('/')
    if (root / t).exists() or (doc.parent / t).exists() or t in dirs:
        return True
    return False


missing = 0
for doc in docs:
    for n, line in enumerate(doc.read_text(errors='replace').splitlines(), 1):
        for chunk in re.findall(r'`([^`]+)`', line):
            if chunk.strip()[:1] in '/~':
                continue                    # an absolute path, maybe with spaces
            for token in chunk.split():
                token = re.sub(r':\d+$', '', token.strip('"\'(),;'))
                if (not token or '://' in token or token[0] in '/~-.' or
                        any(c in token for c in '<>*${}[]=|')):
                    continue
                if '/' not in token:
                    continue                # a bare name: too often code or an ignored file
                if '/' in token and not (EXT.search(token) or token.endswith('/')):
                    if not (root / token).exists() and token.split('/')[0] not in dirs:
                        continue            # e.g. "gui/501" or "a/b" prose
                if exists(token, doc) or ignored(token):
                    continue
                missing += 1
                print(f'{doc.relative_to(root)}:{n}  `{token}` not found')

print(f'{missing} missing path(s) in {len(docs)} doc(s).')
