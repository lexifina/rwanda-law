"""Adds the Kinyarwanda and French texts of the Constitution (as revised in 2023) beside the English text, as one
commit on top of main (append-only; git plumbing, the working tree is never checked out).

    python -X utf8 tools/constitution/append_languages.py --repo DIR --src DIR [--dry-run]

The Official Gazette n° Special of 04/08/2023 prints the Constitution in three columns (Kinyarwanda | English |
French). The English column is already in constitution/ (read by tools/extract.py). This script reads the same
PDF (amategeko.gov.rw document file 3939; the signed download link comes from the API, see tools/source.py) and
applies tools/extract.py's positional and textual rules to the left and right columns, with the headings of each
language (LANG in tools/constitution/lang.py; "Ingingo 152" is printed without "ya" and is read as an article
heading). Word boxes come from pypdfium2 (tools/constitution/cols.py). It writes constitution/rw/ and
constitution/fr/ in the English folder's layout: enacting-formula.md, preamble.md and art-NNN.md ("# <heading as
printed>", then Chapter/Section/Subsection lines, a blank line and one line per paragraph).

Checks, printed: 176 articles in order in each language; the paragraphs written, in order, hold exactly the
column's body words; each article has the same number of paragraphs as the English article (a cross-check of the
column split). The signature block, which runs across the columns, starts at the English column's first
"(Sé)"; the Kinyarwanda and French columns are read up to that point. Commit: authored by the 2023 revision (as the English text's commit), noon Kigali time on
2023-08-04; committer Lexifina <rwanda-law@lexifina.com>, now. main is moved locally; nothing is pushed.
Needs pypdfium2.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import extract as X  # noqa: E402
import cols  # noqa: E402
import lang  # noqa: E402

META_URL = 'https://apis.amategeko.gov.rw/v1/site/documents-files/3939'


def git(repo, *a, inp=None, env=None):
    import subprocess
    r = subprocess.run(['git', '-C', repo, *a], input=inp, capture_output=True, env=env)
    if r.returncode:
        sys.exit('git %s: %s' % (a[0], r.stderr.decode('utf-8', 'replace')))
    return r.stdout.decode('utf-8').strip()


def put(repo, tree, parts, obj, kind='100644 blob '):
    entries = {}
    if tree:
        for ln in git(repo, 'ls-tree', '-z', tree).split('\0'):
            if ln:
                meta, name = ln.split('\t', 1)
                entries[name] = meta
    if len(parts) == 1:
        entries[parts[0]] = kind + obj
    else:
        sub = entries.get(parts[0])
        entries[parts[0]] = '040000 tree ' + put(repo, sub.split()[2] if sub else None, parts[1:], obj, kind)
    data = ''.join('%s\t%s\0' % (m, n) for n, m in entries.items())
    return git(repo, 'mktree', '-z', '--missing', inp=data.encode('utf-8'))


def read(pdf, code, cutoff=None):
    import importlib
    importlib.reload(X)
    doc = cols.open_doc(pdf)
    L = lang.setup(code, doc, cutoff)
    st = X.structure(doc)
    sig = min(((l[0], l[1] - 2) for l in st['lines'] if l[5] == '(Sé)'), default=None)
    pre_key = L.get('PRE', 'PREAMBLE')
    intro = st['enacting'] + st['preamble']
    k = intro.index(pre_key) if pre_key in intro else len(intro)
    files = {'enacting-formula.md': '\n'.join(intro[:k]) + '\n', 'preamble.md': '\n'.join(intro[k:]) + '\n'}
    counts = {}
    for kind, it in st['items']:
        if kind != 'article':
            continue
        head = ['# ' + ' '.join(it['printed'].split())]
        for lab, key in (('Chapter', 'chapter'), ('Section', 'section'), ('Subsection', 'subsection')):
            if it[key]:
                head.append('%s: %s' % (lab, ' '.join(it[key].split())))
        files['art-%03d.md' % it['key']] = '\n'.join(head) + '\n\n' + '\n'.join(it['paras']) + '\n'
        counts[it['key']] = len(it['paras'])
    words = ' '.join(X.flatten(st)).split()
    return files, counts, st['top'], words == st['body_words'], sig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--src', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    pdf = os.path.join(a.src, 'c2023.pdf')
    if not os.path.exists(pdf):
        meta = json.load(urllib.request.urlopen(urllib.request.Request(META_URL, headers={'User-Agent': 'Mozilla/5.0'}),
                                                timeout=60))['data']
        with urllib.request.urlopen(urllib.request.Request(meta['file_url'], headers={'User-Agent': 'Mozilla/5.0'}),
                                    timeout=120) as r:
            open(pdf, 'wb').write(r.read())
    sha = hashlib.sha256(open(pdf, 'rb').read()).hexdigest()
    out = {}
    en_files, en_counts, _, _, cut = read(pdf, 'en')
    print('signature block starts at page %d, y %.0f (English column); the other columns are read up to there' % cut)
    for code in ('rw', 'fr'):
        files, counts, top, words_ok, _ = read(pdf, code, cut)
        same = sum(1 for n in en_counts if counts.get(n) == en_counts[n])
        print('%s: %d articles (top %d); body words exact: %s; paragraph counts equal to English: %d/%d'
              % (code, len(counts), top, words_ok, same, len(en_counts)))
        if sorted(counts) != list(range(1, 177)) or not words_ok:
            sys.exit('check failed for ' + code)
        out[code] = files
    print('source sha256', sha)
    if a.dry_run:
        return
    names = {'rw': 'Kinyarwanda', 'fr': 'French'}
    repo = os.path.abspath(a.repo)
    head = git(repo, 'rev-parse', 'refs/remotes/origin/main')
    floor = int(git(repo, 'log', '-1', '--format=%ct', head))
    stamp = max(int(time.time()), floor + 1)
    tree = git(repo, 'rev-parse', head + '^{tree}')
    for code, files in out.items():
        files['README.md'] = (
            '# Constitution of the Republic of Rwanda (%s text)\n\nThe %s column of the Official Gazette n° Special '
            'of 04/08/2023 (the Constitution as revised in 2023), from amategeko.gov.rw (document file 3939, PDF '
            'sha256 %s). The English text is in the parent folder. Reproduce with '
            'tools/constitution/append_languages.py.\n' % (names[code], names[code], sha))
        ent = ''.join('100644 blob %s\t%s\0' % (git(repo, 'hash-object', '-w', '--stdin', inp=s.encode('utf-8')), k)
                      for k, s in files.items())
        tree = put(repo, tree, ['constitution', code], git(repo, 'mktree', '-z', inp=ent.encode('utf-8')),
                   '040000 tree ')
    for f in ('append_languages.py', 'lang.py', 'cols.py'):
        s = open(os.path.join(HERE, f), encoding='utf-8').read()
        tree = put(repo, tree, ['tools', 'constitution', f], git(repo, 'hash-object', '-w', '--stdin', inp=s.encode('utf-8')))
    env = dict(os.environ, GIT_AUTHOR_NAME='Revision of 2023 of the Constitution',
               GIT_AUTHOR_EMAIL='og-special-2023-08-04@amategeko.invalid', GIT_AUTHOR_DATE='2023-08-04T12:00:00+02:00',
               GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='rwanda-law@lexifina.com',
               GIT_COMMITTER_DATE='%d +0000' % stamp)
    msg = ('Constitution: Kinyarwanda and French texts (Official Gazette n° Special of 04/08/2023)\n\n'
           'Kind: constitution\nLanguage: rw, fr\nIn-force: 2023-08-04\n'
           'In-force-basis: Article 176: in force on promulgation; published in the Official Gazette n° Special of '
           '04/08/2023\nSource: %s\nSource-sha256: %s\n' % (META_URL, sha))
    c = git(repo, 'commit-tree', tree, '-p', head, '-F', '-', inp=msg.encode('utf-8'), env=env)
    git(repo, 'update-ref', 'refs/heads/main', c)
    print(c)


if __name__ == '__main__':
    main()
