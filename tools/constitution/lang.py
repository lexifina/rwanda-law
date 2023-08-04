"""Kinyarwanda and French columns of the trilingual Official Gazette, with tools/extract.py's positional rules."""
import re
import sys
import extract as X
import cols

LANG = {
    'en': dict(col='mid'),
    'rw': dict(col='left',
               ART=r'^Ingingo (?:ya )?(mbere|\d+)\s*:\s*(.*)$',
               CHAP=r'^UMUTWE WA ([A-Z’\']+|[IVXL]+)\s*:\s*(.*)$',
               SECT=r'^Icyiciro cya (mbere|\d+)\s*:\s*(.*)$',
               SUBS=r'^Akiciro ka (mbere|\d+)\s*:\s*(.*)$',
               SIGN=r'^(Kigali, ku wa |Kigali, \d|Bikorewe i Kigali|\(Sé\)|\(sé\))',
               PRE='IRANGASHINGIRO'),
    'fr': dict(col='right',
               ART=r'^Article (premier|\d+)\s*:\s*(.*)$',
               CHAP=r'^CHAPITRE ([IVXL]+|PREMIER)\s*:\s*(.*)$',
               SECT=r'^Section (première|\d+)\s*:\s*(.*)$',
               SUBS=r'^Sous-[Ss]ection (première|\d+)\s*:\s*(.*)$',
               SIGN=r'^(Kigali, le |\(Sé\)|\(sé\))',
               PRE='PRÉAMBULE'),
}


def setup(lang, doc, cutoff=None):
    X.PAGE_NO = re.compile(r'^[\d ]{1,8}$')
    X.LETTERS = re.compile(r'(?:^| )(?:[^\s….,] ){5,}')
    L = LANG[lang]
    pages = [X.page_words(p) for p in doc]
    left, right = X.gutters(pages, int(doc[0].rect.width))
    if lang != 'en':
        X.ART = re.compile(L['ART'], re.S)
        X.CHAP = re.compile(L['CHAP'], re.S)
        X.SECT = re.compile(L['SECT'], re.S)
        X.SUBS = re.compile(L['SUBS'], re.S)
        X.SIGN = re.compile(L['SIGN'])
        X.UNIT = re.compile('|'.join('(?:%s)' % p.replace('\\s*(.*)$', '').replace('\\s*:\\s*', '\\s*:').rstrip('$')
                                     for p in (L['ART'], L['CHAP'], L['SECT'], L['SUBS'])) +
                            r'|^(\d+°|[a-z]\) |\([a-z]\) |\(\d+\) [A-Z])')
        X.HEADING = re.compile('|'.join('(?:%s)' % L[k].split('\\s*(.*)')[0] for k in ('ART', 'CHAP', 'SECT', 'SUBS')))
        X.artnum = lambda s: 1 if s in ('mbere', 'premier', 'One', 'one') else int(s)

    def lines(_doc):
        out = []
        for pn, words in enumerate(pages):
            if L['col'] == 'mid':
                ws_ = [w for w in words if left < (w[0] + w[2]) / 2 < right]
            elif L['col'] == 'left':
                ws_ = [w for w in words if (w[0] + w[2]) / 2 < left]
            else:
                ws_ = [w for w in words if (w[0] + w[2]) / 2 > right]
            for y, ws in X.rows_of(ws_):
                if cutoff and (pn + 1, y) >= cutoff:
                    continue
                text = ' '.join(w[4] for w in ws).replace(X.SHY, '')
                if text.strip():
                    out.append((pn + 1, y, max(w[3] for w in ws), ws[0][0], max(w[2] for w in ws),
                                ' '.join(text.split())))
        return out
    X.lines = lines
    return L


if __name__ == '__main__':
    doc = cols.open_doc(sys.argv[1])
    L = setup(sys.argv[2], doc)
    st = X.structure(doc)
    arts = [a for k, a in st['items'] if k == 'article']
    print(sys.argv[2], 'articles', len(arts), 'top', st['top'], 'intro', len(st['enacting']), 'sig', st['signature'][:2])
    for t in st['enacting'][:6]:
        print('  I', t[:100])
    for a in arts[:2] + arts[-1:]:
        print('  A', a['printed'][:80], '|', a['paras'][0][:80])
