"""Earlier versions of the Constitution of the Republic of Rwanda (2003-2010), as dated commits.

Usage (from the repository root, Python 3 with pypdfium2; Tesseract 5 with its English language data for step 2):

    python tools/constitution/append.py --src <download dir> [--base-from <commit>] [--commit]

What it does:
 1. Downloads from amategeko.gov.rw (official portal of Rwandan law) the Official Gazette issues holding
    the Constitution of 04/06/2003 (file 10837, OG n° special du 04/06/2003) and its four amendments:
    n° 1 of 02/12/2003 (file 5149), n° 02 of 08/12/2005 (file 5131), of 13/08/2008 (file 5132) and
    n° 04 of 17/06/2010 (file 11489), and checks their sha256 (SOURCES below).
 2. The 2003 issue is an image scan. Its English part (pdf pages 58-113) is read with Tesseract
    (page rendered at scale 4 in grey, --psm 4) and the corrections in FIX / HEADDROP / DROP are applied;
    each correction was read off the scan image (a second pass at scale 3, --psm 6, was compared word by
    word and every disagreeing line checked against the image). Amendment n° 1 is also a scan (pages 5-8,
    corrections FIX_A1). OCR output can differ between Tesseract versions; --base-from <commit> instead
    takes the 2003 text from the files committed for 2003-06-04 (and Amendment n° 1's text is still read
    by OCR only if --base-from is not given; with it, a1.txt must be present in --src).
 3. The amendments of 2005, 2008 and 2010 have a text layer: the English column is read from the word
    boxes (tools/constitution/cols.py). Each amending article that replaces an article ("Article N of the
    Constitution ... is amended as follows:") replaces that article's text with the quoted text; the other
    amending articles (headings of Titles, Chapters and points, inserted articles 155 bis, 186 bis,
    188 bis, repealed articles 75, 171, 186 bis and 194-199, Title IX, the new chapters of Title VIII,
    points 1°, 4° and 9° of the Preamble) are applied in build() below, each citing its amending article.
 4. Writes constitution/ for each version in the layout of the later texts (art-NNN.md, preamble.md,
    enacting-formula.md; headings as Title/Chapter/Section/Subsection/Item lines) and, with --commit,
    makes one commit per version on top of HEAD (author = the instrument, author date noon Africa/Kigali on
    its in-force day), then two commits restoring the 2015 and 2023 texts exactly as held before
    (constitution/ trees of RESTORE_2015 and of HEAD), so the latest text is unchanged.
The Kinyarwanda and French texts of 2003-2010 are not included: constitution/rw and constitution/fr are
absent from these commits and come back with the 2023 text.
"""
import argparse, hashlib, os, re, subprocess, sys, copy, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

API = 'https://apis.amategeko.gov.rw/v1/site/documents-files/%d'
SOURCES = {  # file id: (name, sha256)
    10837: ('f10837.pdf', '2400b45422c156f47904d6f493e486a7bb3ce91a6b11d40e1bfb4ad94e04547b'),
    5149: ('f5149.pdf', '958af62f3db9277b0b05750a7424fa0fa5ce91e3a6e2c8e61aea57f80bd48794'),
    5131: ('f5131.pdf', '1a217a844121a4231856e9203972059de48b65f739dc9d3b2ee652342c5d1f29'),
    5132: ('f5132.pdf', 'a8fd8666232e5fd36596387a75db450d3c7f59205afec1b90134d1ba6a892353'),
    11489: ('f11489.pdf', '085ee8d2b911632ff376607caa70ab0255e477bd83a004ac802f585ad61bc8f8'),
}
RESTORE_2015 = '4672fb6c7f826a3a3d52679774e8b16cf46b26e4'


def fetch(src):
    os.makedirs(src, exist_ok=True)
    for fid, (name, sha) in SOURCES.items():
        path = os.path.join(src, name)
        if not os.path.exists(path):
            req = urllib.request.Request(API % fid, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=120) as r, open(path, 'wb') as fh:
                fh.write(r.read())
        got = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        if got != sha:
            raise SystemExit('%s: sha256 %s, expected %s' % (name, got, sha))


# ---- OCR of the scanned issues
def ocr_pages(pdf, outdir, first, last, scale=4.0, psm='4'):
    import pypdfium2 as pdfium
    os.makedirs(outdir, exist_ok=True)
    doc = pdfium.PdfDocument(pdf)
    tess = os.environ.get('TESSERACT', 'tesseract')
    for i in range(first, last + 1):
        base = os.path.join(outdir, 'p%03d' % i)
        if os.path.exists(base + '.txt'):
            continue
        bm = doc[i - 1].render(scale=scale, grayscale=True)
        w, h, stride = bm.width, bm.height, bm.stride
        buf = bytes(bm.buffer)
        with open(base + '.pgm', 'wb') as fh:
            fh.write(b'P5\n%d %d\n255\n' % (w, h) + b''.join(buf[y * stride:y * stride + w] for y in range(h)))
        subprocess.run([tess, base + '.pgm', base, '-l', 'eng', '--psm', psm], capture_output=True,
                       env=dict(os.environ, OMP_THREAD_LIMIT='1'), timeout=600)


def transcribe(d, first, last, out):
    """corrected OCR pages -> one paragraph per line (headings and 'Article N' on their own lines)."""
    UNIT = re.compile(r'^(PREAMBLE|TITLE\b|CHAPTER\b|Section\b|Sub-section\b|[A-H]\.\s|Article\s+(one|\d+)\s*$|\d{1,2}\s?°|[a-z]\)\s)')
    HEAD = re.compile(r'^(PREAMBLE|TIT(LE|RE)\b|CHAPTER\b|Section\b|Sub-section\b|[A-H]\.\s|Article\s+(one|\d+)\s*$)')
    paras = []
    for p in range(first, last + 1):
        L = open(os.path.join(d, 'p%03d.txt' % p), encoding='utf-8').read().split('\n')
        for i, l in enumerate(L):
            if l.strip():
                if len(l) < 90 and re.search(r'J\.\s?O|sp[ée]cial|^\W*-\s?\d+\s?-\W*$|/06/2003', l):
                    L = L[i + 1:]
                break
        blocks, cur = [], []
        for l in L + ['']:
            l = l.strip()
            if not l or UNIT.match(l):
                if cur:
                    blocks.append(cur)
                cur = [l] if l else []
            else:
                if cur and re.fullmatch(r'Article\s+(one|\d+)|PREAMBLE', cur[0]) and len(cur) == 1:
                    blocks.append(cur)
                    cur = []
                cur.append(l)
        for b in blocks:
            s = ''
            for l in b:
                if re.search(r'[A-Za-z]-$', s):
                    s = s + l  # compound split at line end (decree-law, Vice-Presidents)
                elif s.endswith(' -'):
                    s = s[:-2] + ' ' + l  # stray dash
                else:
                    s = s + ' ' + l if s else l
            s = re.sub(r'\s+', ' ', s)
            if paras and not UNIT.match(s) and not HEAD.match(paras[-1]) and (s[:1].islower() or not re.search(r'[.;:!?]["”»]?$', paras[-1])):
                paras[-1] += ' ' + s
            else:
                paras.append(s)
    paras = [re.sub(r'^\|\)', 'l)', re.sub(r"^[_'‘]\s+", '', p)).replace('_', ' ') for p in paras]
    open(out, 'w', encoding='utf-8', newline='\n').write('\n'.join(paras) + '\n')


# ---- text layers of the 2005, 2008 and 2010 issues
def attach_superscripts(lines):
    """an ordinal suffix set as superscript (a line holding only 'st', 'nd', 'rd' or 'th') joins the word of the
    next line that ends just left of it: '1' + 'st' -> '1st'."""
    out = []
    for i, (y, l) in enumerate(lines):
        if len(l) == 1 and l[0][4] in ('st', 'nd', 'rd', 'th') and i + 1 < len(lines):
            sup = l[0]
            nxt = lines[i + 1][1]
            cands = [k for k, w in enumerate(nxt) if w[2] <= sup[0] + 2]
            if cands:
                k = max(cands, key=lambda k: nxt[k][2])
                w = nxt[k]
                nxt[k] = (w[0], w[1], max(w[2], sup[2]), w[3], w[4] + sup[4])
                continue
        out.append((y, l))
    return out


def column_text(pdf, out, middle=True):
    """English text of a gazette issue: the middle column of a three-column issue (middle=True) or the whole
    page; running heads and page numbers dropped; a blank line where the line step exceeds 1.45 x the median."""
    import pypdfium2 as pdfium
    from cols import Page
    doc = pdfium.PdfDocument(pdf)
    pages = [Page(doc[i]) for i in range(len(doc))]
    W = int(max(p.rect.width for p in pages)) + 1
    cov = [0] * W
    for p in pages:
        for (x0, y0, x1, y1, w) in p.get_text('words'):
            for x in range(max(0, int(x0)), min(W, int(x1) + 1)):
                cov[x] += 1

    def gutter(lo, hi):
        return min(range(int(W * lo), int(W * hi)), key=lambda x: (cov[x], x))
    g1, g2 = (gutter(0.25, 0.42), gutter(0.58, 0.75)) if middle else (-1, 10 ** 6)
    allpl, steps = [], []
    for p in pages:
        ws = sorted((w for w in p.get_text('words') if g1 < (w[0] + w[2]) / 2 < g2), key=lambda w: (round(w[1]), w[0]))
        lines = []
        for w in ws:
            if lines and abs(lines[-1][0] - w[1]) <= 3:
                lines[-1][1].append(w)
            else:
                lines.append([w[1], [w]])
        lines = attach_superscripts(lines)
        pl = []
        for y, l in lines:
            txt = ' '.join(w[4] for w in sorted(l, key=lambda w: w[0]))
            if re.fullmatch(r'\d{1,3}|-?\d{1,3}-?|Official Gazette n\S* [Ss]pecial (of|du) .*', txt.strip()):
                continue
            pl.append((y, txt))
        steps += [b[0] - a[0] for a, b in zip(pl, pl[1:])]
        allpl.append(pl)
    steps.sort()
    med = steps[len(steps) // 2]
    res = []
    for i, pl in enumerate(allpl):
        res.append('\f== page %d' % (i + 1))
        prev = None
        for y, txt in pl:
            if prev is not None and y - prev > 1.45 * med:
                res.append('')
            res.append(txt)
            prev = y
    open(out, 'w', encoding='utf-8').write('\n'.join(res))


# ---- versions as ordered units
LEVELS = ['Title', 'Chapter', 'Section', 'Subsection', 'Item', 'Subitem']
WORDS = {1: 'One'}


def level_of(h):
    for pat, lv in ((r'TIT(LE|RE)\b', 0), (r'CHAPTER\b', 1), (r'Section\b', 2), (r'Sub-section\b', 3), (r'[A-H][.:]\s', 4), (r'\d\.\s', 5)):
        if re.match(pat, h, re.I if lv < 2 else 0):
            return lv
    raise ValueError(h)


class Version:
    def __init__(self, formula, preamble, units):
        self.formula, self.preamble, self.units = formula, preamble, units  # units: ['H', level, text] | ['A', num, heading, paras]

    def copy(self):
        return copy.deepcopy(self)

    def idx(self, num):
        for i, u in enumerate(self.units):
            if u[0] == 'A' and u[1] == num:
                return i
        raise KeyError(num)

    def replace(self, num, paras, heading=None):
        u = self.units[self.idx(num)]
        if heading:
            u[2] = heading
        u[3] = paras

    def delete(self, num):
        del self.units[self.idx(num)]

    def insert_after(self, ref, units):
        i = self.idx(ref) + 1 if ref else 0
        self.units[i:i] = units

    def head_idx(self, level, startswith, after=0):
        for i, u in enumerate(self.units):
            if i >= after and u[0] == 'H' and u[1] == level and u[2].upper().startswith(startswith.upper()):
                return i
        raise KeyError((level, startswith))

    def set_head(self, level, startswith, new, after=0):
        self.units[self.head_idx(level, startswith, after)][2] = new

    def files(self):
        out = {}
        ctx = [None] * 6
        for u in self.units:
            if u[0] == 'H':
                ctx[u[1]] = u[2]
                for k in range(u[1] + 1, 6):
                    ctx[k] = None
                continue
            num, heading, paras = u[1], u[2], u[3]
            m = re.fullmatch(r'(\d+)( bis| ter)?', num)
            fn = 'art-%03d%s.md' % (int(m.group(1)), ('-' + m.group(2).strip()) if m.group(2) else '')
            label = 'Article ' + (WORDS.get(int(num), num) if num.isdigit() else num)
            lines = ['# ' + label + (': ' + heading if heading else '')]
            for k in range(6):
                if ctx[k]:
                    lines.append('%s: %s' % (LEVELS[k], ctx[k]))
            lines.append('')
            lines.extend(paras)
            out[fn] = '\n'.join(lines) + '\n'
        out['preamble.md'] = '\n'.join(self.preamble) + '\n'
        out['enacting-formula.md'] = '\n'.join(self.formula) + '\n'
        return out


# ---- amending acts
OPEN = '“"«'
CLOSE = '”"»'


def paragraphs(path, start, end):
    t = open(path, encoding='utf-8').read()
    t = re.sub(r'\f== page \d+\n', '\n', t)
    i = t.find(start)
    j = t.find(end, i)
    t = t[i:j]
    paras = []
    blocks = []
    for block in re.split(r'\n\s*\n', t):
        cur = []
        for l in block.split('\n'):
            if re.fullmatch(r'\s*(-?\d{1,3}-?\s+)?J\.\s?[O0]\..*|\s*\d{1,3}\s+Official Gazette n.*|\s*[?]\s*', l):
                continue
            if re.match(r'\s*(Article|Artilce)\s+(One|one|\d+)\s*[:;j]?\s*$', l):
                if cur:
                    blocks.append(cur)
                blocks.append([l.rstrip(' ;j')])
                cur = []
            else:
                cur.append(l)
        blocks.append(cur)
    for lines in blocks:
        lines = [l.strip() for l in lines if l.strip()]
        if not lines:
            continue
        s = ''
        for l in lines:
            if s.endswith('-') and not s.endswith(' -') and l[:1].islower():
                s = s[:-1] + l
            elif s:
                s += ' ' + l
            else:
                s = l
        s = re.sub(r'\s+', ' ', s)
        if paras and s[:1].islower() and not re.match(r'[a-z][.)]\s', s):
            paras.extend(split_list_items([paras.pop() + ' ' + s]))
        else:
            paras.extend(split_list_items([s]))
    return paras


def split_list_items(paras):
    out = []
    for p in paras:
        parts = re.split(r'(?<=[;:.])\s+(?=(?:\d{1,2}\s?°|[a-z]\)|[a-z]\.)\s)', p)
        out.extend(parts)
    return out


def articles(paras):
    """amending articles: list of (number, [paragraphs]) by sequential numbering."""
    arts, k = [], 0
    for p in paras:
        m = re.match(r'(?:Article|Artilce|Aricle|Atricle)\s+(One|one|\d+)\s*:?\s*(.*)$', p)
        if m:
            n = 1 if m.group(1).lower() == 'one' else int(m.group(1))
            if n == k + 1:
                k = n
                arts.append((n, [m.group(2)] if m.group(2) else []))
                continue
        if arts:
            arts[-1][1].append(p)
    return arts


REPL = re.compile(r'^(?:The )?[Aa]rticle (\d+(?: bis| ter)?) of the Constitution.{0,140}?(?:is|are) (?:hereby )?(?:amended|modified|replaced)(?: as follows)?\s*:?\s*(.*)$')


UNIT = re.compile(r'(\d{1,2}\s?°|[a-z][.)]\s|[A-H][.:]\s|Article\s|Chapter\s|CHAPTER\s|TITLE\s|[“"«]\s*\d{1,2}\s?°)')


HEADING = re.compile(r'(Article\s|Chapter\s|CHAPTER\s|TITLE\s|[A-H][.:]\s|[“"«]?\s*[A-H][.:]\s)')


def join_fragments(ps):
    out = []
    for p in ps:
        if out and not re.search(r'[.;:!?”"»)]$', out[-1]) and not UNIT.match(p) and not HEADING.match(out[-1]):
            out[-1] += ' ' + p
        else:
            out.append(p)
    return out


def unquote(ps):
    ps = list(ps)
    if ps and ps[0][:1] in OPEN:
        ps[0] = ps[0][1:].lstrip()
    ps = join_fragments(ps)
    last = ps[-1]
    m = re.search(r'[”"»]\s*([.;]?)\s*$', last)
    if m:
        text = last[:m.start()].rstrip()
        if m.group(1) and not re.search(r'[.;:!?]$', text):
            text += m.group(1)
        last = text
    ps[-1] = last.rstrip()
    return ps


def find_op(ps):
    for i in range(min(4, len(ps))):
        for j in range(i, min(i + 3, len(ps))):
            s = ' '.join(ps[i:j + 1])
            m = REPL.match(s)
            if m and re.search(r'(follows|amended|modified)\s*:?\s*$', s[:m.start(2)] if m.group(2) else s):
                return m, j
    return None, None


def split_trailing(body):
    """drop paragraphs after the closing quote (e.g. a new chapter heading); return (body, trailing)."""
    k = len(body)
    while k > 0 and re.match(r'(Chapter|CHAPTER)\s+([IVX]+|One|ONE)\s*:', body[k - 1]):
        k -= 1
    return body[:k], body[k:]


def ops(arts):
    res = []
    for n, ps in arts:
        m, j = find_op(ps)
        if m is None:
            res.append((n, 'manual', None, ps, []))
            continue
        body = ([m.group(2)] if m.group(2) else []) + ps[j + 1:]
        body, trailing = split_trailing(body)
        res.append((n, 'replace', m.group(1), unquote(body), trailing))
    return res


# ---- 2003 text
def parse_base(path):
    L = [l.rstrip('\n') for l in open(path, encoding='utf-8')]
    i = L.index('PREAMBLE')
    j = next(k for k, l in enumerate(L) if re.match(r'TITLE\b', l))
    formula = [l for l in L[:i] if l.strip()]
    preamble = L[i:j]
    units, k = [], j
    while k < len(L):
        l = L[k]
        m = re.fullmatch(r'Article (one|\d+)', l)
        if m:
            units.append(['A', '1' if m.group(1) == 'one' else m.group(1), None, []])
        elif re.match(r'(TITLE|TITRE|CHAPTER|Section|Sub-section)\b|[A-H]\. ', l) and (not units or units[-1][0] == 'H' or units[-1][3] or True) and _is_head(l):
            lv = level_of(l)
            if lv == 0 and k + 1 < len(L) and not re.match(r'(CHAPTER|Article)\b', L[k + 1]):
                l = l + ': ' + L[k + 1]
                k += 1
            units.append(['H', lv, l])
        elif re.fullmatch(r'[12]\. The Military (Tribunal|High Court)', l):
            units.append(['H', 5, l])
        elif units[-1][1] == '203' and re.match(r'Kigali, on 04/06/2003', l):
            break  # signatures follow
        else:
            units[-1][3].append(l)
        k += 1
    return Version(formula, preamble, units)


def _is_head(l):
    return bool(re.match(r'(TIT(?:LE|RE) [IVXL]+|TITLE ONE|CHAPTER (ONE|[IVX]+) ?:|Section (one|\d+) ?:|Sub-section (one|\d+) ?:|[A-H]\. [A-Z])', l))


# ---- corrections to the OCR of the scans
FIX = {
63: [('October 1°, 1990 to December 31%, 1994', 'October 1st, 1990 to December 31st, 1994'), ('TITLE If', 'TITLE II')],
70: [('such a- manner', 'such a manner'), ('TITLE 111', 'TITLE III')],
72: [('the rigours. of the law', 'the rigours of the law'), ('1° __ the legislature', '1° the legislature'), ('2° ‘the executive', '2° the executive'), ('Ceecccccccreseseceseseeseese\n\nsolemiy swear to the Nation that I shall:', '« I,........................... solemnly swear to the Nation that I shall:'),
     ('ditigently', 'diligently'),
     ('aiscrimination whatsoever,', 'discrimination whatsoever;'), ('national unity,', 'national unity;'), ('Should I fall to', 'Should I fail to')],
73: [('CRAPIER if: THE LEGISLATURE', 'CHAPTER II : THE LEGISLATURE')],
75: [('Chambers.of', 'Chambers of'), ('February 5" ;', 'February 5th ;'), ('June 5" ;', 'June 5th ;'), ('October 5".', 'October 5th.'), ('ANY Member OF Farllament Convicted of a felony by a court Of law Of last INStance IS', 'Any Member of Parliament convicted of a felony by a court of law of last instance is')],
78: [('June 30"', 'June 30th'), ('the ete epee', 'the Cabinet shall submit to'), ('financial age pee', 'financial year with a report on the'),
     ('State Fin\n', 'State Finances.\n'), ('31°t', '31st')],
79: [('/araribonye', 'inararibonye')],
80: [('modifi cation', 'modification'), ('parastatal risa e which', 'parastatal organisations which')],
84: [('\nsolemnly swear to the Nation that I shall:', '\n« I,........................... solemnly swear to the Nation that I shall:'),
     ('L° diligently', '1° diligently'), ('sateguard', 'safeguard'), ('Should f fail', 'Should I fail'), ('Office. |', 'office.'), ('rigours of law.\nSo help', 'rigours of law.\n\nSo help')],
86: [('h) . the head', 'h) the head'), ('Cc) commissioners', 'c) commissioners')],
91: [('on-a vote', 'on a vote')],
93: [('conscience anc\n', 'conscience and\n'), ('the State anc\n', 'the State and\n'), ('thirty days afte\n', 'thirty days after\n'), ('faces grave danger:', 'faces grave dangers'), ('national territory wher\n', 'national territory where\n'), ('the Chamber of Deputie:', 'the Chamber of Deputies'), ('emergency the Chamber o\n', 'emergency the Chamber of\n'), ('the powers of. Parliamen\n', 'the powers of Parliament\n'), ('by the Senaté.', 'by the Senate.'), ('executive branches o\n', 'executive branches of\n'), ('principle o!', 'principle of')],
94: [('own\nCause.', 'own\ncause.'), ('its ees', 'its entirety'), ('courts-and', 'courts and')],
95: [('Supreme Court upor\n', 'Supreme Court upon\n'), ('if the efficien\n', 'if the efficient\n'), ('all parties concernec\n', 'all parties concerned\n'), ('the prerogative o\n', 'the prerogative of\n'), ('judicial officers o\n', 'judicial officers or\n'), ('and/oi', 'and/or'), ('laws anc', 'laws and'), ('supervising thet', 'supervising their'), ('Speaker of thi', 'Speaker of the'),
     ('Deputies or thi', 'Deputies or the'), ('the President c\n', 'the President of\n'), ('Military Hig}', 'Military High'), ('establishing the interne', 'establishing the internal'),
     ('agreements an\n', 'agreements and\n'), ('opinion befor\n', 'opinion before\n'), ('different stat\n', 'different state\n'),
     ('the Prim\n', 'the Prime\n'), ('and deliberat\n', 'and deliberate\n'), ('against th\n', 'against the\n'), ('vote of bot!', 'vote of both'),
     ('President of the Republic\nthe President of the Senate', 'President of the Republic,\nthe President of the Senate')],
99: [('peers; |\n', 'peers;\n'), ('persons whg', 'persons who')],
100: [('in Rwanda. t\n', 'in Rwanda.\n')],
101: [('Prosecutor eletted', 'Prosecutor elected'), ('_ CHAPTER IIT :', 'CHAPTER III :')],
59: [('in its Article 22:', 'in its Article 22;'), ('promote. national', 'promote national')],
60: [('The territory. of', 'The territory of')],
89: [('a 1:ew Cabinet', 'a new Cabinet'), ('consideration, by the Cabinet', 'consideration by the Cabinet')],
96: [('#he organisation', 'the organisation')],
98: [('which-constitute', 'which constitute'), ('October 1* 1990 and December 31* 1994', 'October 1st 1990 and December 31st 1994')],
102: [('TITLE VI,', 'TITLE VI :')],
103: [('TITLE VIL', 'TITLE VII')],
105: [('CHAPTER ITI :', 'CHAPTER III :'), ('TITLE VIIT', 'TITLE VIII')],
111: [('Period remain ir\n', 'Period remain in\n'), ('Const.tution.', 'Constitution.'), ('National Transitiona\n', 'National Transitional\n'), ('TITLE XLT', 'TITLE XI'), ('sitall', 'shall'), ('Chamber ot\n', 'Chamber of\n'), ('Parliament upon. a', 'Parliament upon a')],
71: [('consultative forum. nae', 'consultative forum.')],
110: [('relate-to', 'relate to'), ('part of ahother', 'part of another')],
113: [('replaced by writte\n', 'replaced by written\n'), ('does not violat\n', 'does not violate\n'), ('Republic of Rwand.', 'Republic of Rwanda.'), ('contrary to thi\n', 'contrary to this\n')],
61: [('Separated by.a', 'separated by a')],
69: [('Every.citizen', 'Every citizen')],
67: [('determined by law. 3\n', 'determined by law.\n')],
104: [('\nIII : RWANDA DEFENCE FORCES', '\nCHAPTER III : RWANDA DEFENCE FORCES')],
112: [('in Article 82,\n2° and 82, 3°', 'in Article 82, 2° and 82, 3°')],
107: [('itself-in', 'itself in')],
}
HEADDROP = {59: 1, 62: 1, 69: 1, 74: 1, 76: 1, 83: 1, 84: 1, 85: 1, 87: 1, 89: 2, 91: 1, 93: 1, 95: 1, 97: 1, 99: 1,
            109: 1, 111: 1, 112: 1, 113: 1}  # running heads read as noise
DROP = [(98, 'oO'), (104, '“')]  # whole lines (bleed-through, running heads) dropped: (page, exact line)


def apply_fixes(d_in, d_out, first, last):
    for p in range(first, last + 1):
        t = open(os.path.join(d_in, 'p%03d.txt' % p), encoding='utf-8').read()
        for a, b in FIX.get(p, []):
            if a not in t:
                raise SystemExit('fix not found p%d: %r' % (p, a))
            t = t.replace(a, b)
        L = t.split('\n')
        n = HEADDROP.get(p, 0)
        while n:
            i = next(k for k, l in enumerate(L) if l.strip())
            del L[i]
            n -= 1
        L = [l for l in L if (p, l) not in DROP]
        open(os.path.join(d_out, 'p%03d.txt' % p), 'w', encoding='utf-8', newline='\n').write('\n'.join(L))



# Amendment n° 1 of 02/12/2003 (OG n° special du 02/12/2003, pdf pages 5-8), English part, OCR pass A corrections
FIX_A1 = {
5: [('‘The jurisdiction', '“The jurisdiction'), ('organic laws. laws', 'organic laws, laws'), ('joint session, by-a', 'joint session, by a')],
6: [('is amended as follows 2', 'is amended as follows :'), ('shal! submit', 'shall submit'), ('ut the level', 'at the level'), ('Prosecutor General! of', 'Prosecutor General of')],
7: [('d._ the President', 'd. the President'), ('€ommissioners', 'Commissioners'), ('lL. District', 'l. District'), ('vo. those', 'o. those'), ('J. Leaders of the National', 'j. Leaders of the National')],
}


def build_a1(d_in, out):
    parts = []
    for p in range(5, 9):
        t = open(os.path.join(d_in, 'p%03d.txt' % p), encoding='utf-8').read()
        for a, b in FIX_A1.get(p, []):
            if a not in t:
                raise SystemExit('A1 fix not found p%d: %r' % (p, a))
            t = t.replace(a, b)
        L = t.split('\n')
        i = next(k for k, l in enumerate(L) if l.strip())
        if re.search(r'J\.\s?[O0]\.|sp[ée]cial', L[i]):
            del L[i]
        parts.append('\n'.join(L))
    open(out, 'w', encoding='utf-8', newline='\n').write('\n'.join(parts))


# ---- versions
SRC = {
    'a1': ('a1.txt', 'ADOPTS', 'Kigali, on'),
    'a2': ('a2.txt', 'ADOPTS', 'Kigali, on'),
    'a3': ('a3.txt', 'ADOPTS', 'Kigali, on'),
    'a4': ('a4.txt', 'ADOPTS', 'Kigali, on 17/06/2010'),
}
WORK = '.'


def norm_head(h):
    h = re.sub(r'(\s*:)+\s*', ': ', h.strip())
    h = re.sub(r'^(TIT(?:LE|RE) (?:[IVXL]+|ONE))\s+(?=[A-Z]{2})', r'\1: ', h)
    return h.rstrip('.') if h.endswith('.') and not re.match(r'[A-H]\.', h) else h


def load_ops(key):
    f, s, e = SRC[key]
    f = os.path.join(WORK, f)
    arts = articles(paragraphs(f, s, e))
    return {o[0]: o for o in ops(arts)}, dict(arts)


def quoted(ps):
    i = next(k for k, p in enumerate(ps) if p[:1] in '“"«')
    return unquote(ps[i:])


def heading_of_quoted(paras):
    """'Article 150: Establishment of ...' at the start of a quoted text -> (num, heading, rest)."""
    m = re.match(r'Article (\d+(?: bis)?)\s*:?\s*(.*)$', paras[0])
    return (m.group(1), m.group(2).strip() or None, paras[1:]) if m else (None, None, paras)


def apply_replacements(v, ops, skip=()):
    done = []
    for n, o in sorted(ops.items()):
        if o[1] != 'replace' or n in skip:
            continue
        num, paras = o[2], o[3]
        v.replace(num, paras)
        done.append(num)
    return done


def build(base, a1=None):
    v0 = parse_base(base) if isinstance(base, str) else base
    for u in v0.units:
        if u[0] == 'H':
            u[2] = norm_head(u[2])
    out = [('2003-06-04', v0)]
    # Amendment 1 of 02/12/2003
    v = v0.copy()
    if a1:  # texts of the six articles as committed for 2003-12-02
        for n, paras in a1.items():
            v.replace(n, paras)
    else:
        ops, arts = load_ops('a1')
        apply_replacements(v, ops)
    out.append(('2003-12-02', v))
    # Amendment 2 of 08/12/2005
    v = v.copy()
    ops, arts = load_ops('a2')
    apply_replacements(v, ops)
    v.set_head(4, 'C.', 'C: The Higher Instance Court', after=v.head_idx(3, 'Sub-section one: Ordinary'))
    v.set_head(4, 'D.', 'D: Lower Instance Court', after=v.head_idx(3, 'Sub-section one: Ordinary'))
    out.append(('2005-12-08', v))
    # Amendment of 13/08/2008
    v = v.copy()
    ops, arts = load_ops('a3')
    apply_replacements(v, ops)
    pre = join_fragments(arts[1][2:])
    pre[0] = re.sub(r'^[“"]\s*', '', pre[0])
    if not pre[0].startswith('1°'):
        pre[0] = '1° ' + pre[0]
    pre[-1] = re.sub(r'[”"]\s*$', '', pre[-1])
    pts = {}
    for p in pre:
        m = re.match(r'(\d+)°', p)
        if m:
            pts[m.group(1)] = p
        else:
            pts[list(pts)[-1]] += ' ' + p
    for i, p in enumerate(v.preamble):
        m = re.match(r'(\d+)°', p)
        if m and m.group(1) in pts:
            v.preamble[i] = pts[m.group(1)]
    sub1 = v.head_idx(3, 'Sub-section one: Ordinary')
    for art, pt in ((32, 'C'), (33, 'D')):
        q = quoted(arts[art])
        head = norm_head(q[0])
        num, h, rest = heading_of_quoted(q[1:])
        v.set_head(4, pt, head, after=sub1)
        v.replace(num, rest, h)
    q = quoted(arts[34])
    num, h, rest = heading_of_quoted(q[1:])
    v.insert_after('155', [['H', 4, norm_head(q[0])], ['A', num, h, rest]])
    v.set_head(1, 'CHAPTER ONE', norm_head(quoted(arts[38])[0]), after=v.head_idx(0, 'TITLE V:'))
    v.set_head(0, 'TITLE IX', norm_head(arts[50][2]))
    q = quoted(arts[51])
    t9 = v.head_idx(0, 'TITLE IX')
    v.units[t9 + 1:t9 + 1] = [['A', '186 bis', None, q[1:]]]
    # Article 54: Chapter One of Title XII (transitional provisions) repealed
    t12 = v.head_idx(0, 'TITRE XII')
    ch1 = v.head_idx(1, 'CHAPTER ONE', after=t12)
    ch2 = v.head_idx(1, 'CHAPTER II', after=ch1)
    repealed = [u[1] for u in v.units[ch1 + 1:ch2]]
    del v.units[ch1:ch2]
    out.append(('2008-08-13', v))
    # Amendment 4 of 17/06/2010
    v = v.copy()
    ops, arts = load_ops('a4')
    apply_replacements(v, ops)
    v.delete('75')
    v.delete('171')
    sub1 = v.head_idx(3, 'Sub-section one: Ordinary')
    v.set_head(4, 'B.', norm_head(quoted(arts[36])[0]), after=sub1)
    t8 = v.head_idx(0, 'TITLE VIII')
    v.units[t8][2] = norm_head(re.sub(r'^[“"]|[”"]\.?$', '', arts[50][2]))
    t9 = v.head_idx(0, 'TITLE IX')
    body = [u for u in v.units[t8 + 1:t9] if u[0] == 'A']
    t9u = [u for u in v.units[t9 + 1:] if u[0] == 'A' and u[1] in ('187', '188')]
    end9 = v.head_idx(0, 'TITLE X:')
    chap = {'176': 'CHAPTER ONE: GENERAL PROVISIONS', '177': 'CHAPTER II: NATIONAL COMMISSIONS',
            '182': 'CHAPTER III: SPECIAL ORGANS', '187': 'CHAPTER IV: NATIONAL COUNCILS'}
    new = []
    for u in body + t9u:
        if u[1] == '186 bis':
            continue
        if u[1] in chap:
            new.append(['H', 1, chap[u[1]]])
        new.append(u)
        if u[1] == '188':
            q = quoted(arts[66])
            new.append(['A', '188 bis', None, q])
    v.units[t8 + 1:end9] = new
    out.append(('2010-06-17', v))
    return out, repealed


# ---- reading a version back from a commit (for --base-from / --a1-from)
def version_from_commit(commit):
    names = git('ls-tree', '--name-only', commit + ':constitution/').split('\n')
    def key(n):
        m = re.match(r'art-(\d+)(?:-(bis|ter))?\.md$', n)
        return (int(m.group(1)), m.group(2) or '')
    arts = sorted((n for n in names if n.startswith('art-')), key=key)
    show = lambda n: git('show', '%s:constitution/%s' % (commit, n)).split('\n')
    units, ctx = [], [None] * 6
    for n in arts:
        L = show(n)
        m = re.match(r'# Article (\S+(?: bis| ter)?)(?:: (.*))?$', L[0])
        num = '1' if m.group(1) == 'One' else m.group(1)
        new = [None] * 6
        i = 1
        while L[i]:
            lv, text = L[i].split(': ', 1)
            new[LEVELS.index(lv)] = text
            i += 1
        for k in range(6):
            if new[k] != ctx[k] and new[k] is not None:
                units.append(['H', k, new[k]])
        ctx = new
        units.append(['A', num, m.group(2), [l for l in L[i + 1:] if l]])
    pre = [l for l in show('preamble.md') if l]
    form = [l for l in show('enacting-formula.md') if l]
    return Version(form, pre, units)


def git(*a, env=None, inp=None):
    r = subprocess.run(['git'] + list(a), capture_output=True, input=inp, env=env,
                       encoding=None if isinstance(inp, bytes) else 'utf-8')
    if r.returncode:
        raise SystemExit('git %s: %s' % (' '.join(a), r.stderr))
    return r.stdout.strip() if isinstance(r.stdout, str) else r.stdout.decode().strip()


AUTHORS = {
    '2003-06-04': ('Constitution of the Republic of Rwanda of 04/06/2003', 'og-special-2003-06-04', 10837),
    '2003-12-02': ('Amendment n° 1 of 02/12/2003 of the Constitution', 'og-special-2003-12-02', 5149),
    '2005-12-08': ('Amendment n° 02 of 08/12/2005 of the Constitution', 'og-special-2005-12-08', 5131),
    '2008-08-13': ('Amendment of 13/08/2008 of the Constitution', 'og-special-2008-08-13', 5132),
    '2010-06-17': ('Amendment n° 04 of 17/06/2010 of the Constitution', 'og-special-2010-06-17', 11489),
}
BASIS = {
    '2003-06-04': 'Article 203: "This Constitution, adopted by referendum of 26/05/2003 comes into force on the date of its promulgation by the President of the Republic and is duly published in the Official Gazette of the Republic of Rwanda."; promulgated and published 04/06/2003 (Official Gazette n° special of 04/06/2003)',
    '2003-12-02': 'Article 7: in force on promulgation by the President of the Republic; promulgated and published 02/12/2003 (Official Gazette n° special of 02/12/2003)',
    '2005-12-08': 'Article 25: in force on promulgation by the President of the Republic; promulgated and published 08/12/2005 (Official Gazette n° special of 08/12/2005)',
    '2008-08-13': 'Article 55: in force on promulgation by the President of the Republic; promulgated and published 13/08/2008 (Official Gazette n° special of 13/08/2008)',
    '2010-06-17': 'Article 70: in force on promulgation by the President of the Republic; promulgated and published 17/06/2010 (Official Gazette n° special of 17/06/2010)',
}
TITLES = {
    '2003-06-04': 'Constitution: original text of the Constitution of the Republic of Rwanda of 04/06/2003',
    '2003-12-02': 'Constitution: Amendment n° 1 of 02/12/2003 (Articles 145, 147, 148, 161, 182, 192)',
    '2005-12-08': 'Constitution: Amendment n° 02 of 08/12/2005',
    '2008-08-13': 'Constitution: Amendment of 13/08/2008',
    '2010-06-17': 'Constitution: Amendment n° 04 of 17/06/2010',
}
BODIES = {
    '2003-06-04': ('The Constitution of the Republic of Rwanda of 04/06/2003, Official Gazette n° special of 04/06/2003: '
                   'the whole English text (Preamble, Articles 1-203). The issue is an image scan; the text was read '
                   'by OCR and proof-read against the scan (two OCR passes compared word by word, every differing line '
                   'and every unrecognised word checked against the page image). The printed heading "TITRE XII" is kept '
                   'as printed. English only: the Kinyarwanda and French texts of 2003-2010 are not in this record yet '
                   '(constitution/rw and constitution/fr return with the 2023 text).'),
    '2003-12-02': ('Amendment n° 1 of 02/12/2003 of the Constitution of 04/06/2003 (Official Gazette n° special of '
                   '02/12/2003) replaces Articles 145, 147, 148, 161, 182 and 192. The issue is a scan; its English text '
                   'was read by OCR and checked against the scan and the issue\'s own text layer.'),
    '2005-12-08': ('Amendment n° 02 of 08/12/2005 (Official Gazette n° special of 08/12/2005) replaces Articles 3, 52, 76, '
                   '79, 82, 85, 86, 88, 113, 118, 143, 150, 151, 158, 159, 161, 165, 167, 168, 182, 183 and 184 and the '
                   'headings of points C and D of Sub-section one (Ordinary Courts).'),
    '2008-08-13': ('Amendment of 13/08/2008 (Official Gazette n° special of 13/08/2008) amends points 1°, 4° and 9° of the '
                   'Preamble and 44 Articles, renames points C and D of Sub-section one (Articles 150, 151, with headings), '
                   'inserts point C and Article 155 bis (Commercial courts), renames Chapter One of Title V and Title IX, '
                   'inserts Article 186 bis and repeals Chapter One of Title XII (transitional provisions, Articles 194-199).'),
    '2010-06-17': ('Amendment n° 04 of 17/06/2010 (Official Gazette n° special of 17/06/2010) amends 58 Articles, repeals '
                   'Articles 75, 171 and 186 bis and Title IX, renames point B of Sub-section one and Title VIII, replaces '
                   'the chapters of Title VIII by Chapters One-IV (Articles 176-188) and inserts Article 188 bis.'),
}


def make_commits(out, head, dry=False):
    import tempfile, time
    idx = os.path.join(tempfile.mkdtemp(), 'index')
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    parent = head
    now = max(int(time.time()), int(git('log', '-1', '--format=%ct', head)) + 1)
    shas = []

    def commit(tree_fn, author, email, adate, msg):
        nonlocal parent, now
        git('read-tree', parent, env=env)
        git('rm', '-r', '-q', '--cached', '--ignore-unmatch', 'constitution', env=env)
        tree_fn()
        tree = git('write-tree', env=env)
        e = dict(os.environ, GIT_AUTHOR_NAME=author, GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_DATE=adate,
                 GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='rwanda-law@lexifina.com',
                 GIT_COMMITTER_DATE='%d +0000' % now)
        parent = git('commit-tree', tree, '-p', parent, env=e, inp=msg.encode('utf-8'))
        shas.append(parent)
        now += 1

    for date, v in out:
        name, slug, fid = AUTHORS[date]
        files = v.files()

        def add(files=files):
            for fn, text in sorted(files.items()):
                blob = git('hash-object', '-w', '--stdin', inp=text.encode('utf-8'))
                git('update-index', '--add', '--cacheinfo', '100644,%s,constitution/%s' % (blob, fn), env=env)
        msg = '%s\n\n%s\n\nKind: %s\nIn-force: %s\nIn-force-basis: %s\nSource: %s\nSource-sha256: %s\n' % (
            TITLES[date], BODIES[date], 'constitution' if date == '2003-06-04' else 'amendment', date, BASIS[date],
            API % fid, SOURCES[fid][1])
        commit(add, name, '%s@amategeko.invalid' % slug, '%s 12:00:00 +0200' % date, msg)

    def restore(src):
        return lambda: git('read-tree', '--prefix=constitution/', src + ':constitution', env=env)
    commit(restore(RESTORE_2015), 'Constitution of 2003 revised in 2015', 'og-special-2015-12-24@amategeko.invalid',
           '2015-12-24 12:00:00 +0200',
           'Constitution: The Constitution of the Republic of Rwanda of 2003 revised in 2015 (text as held)\n\n'
           'Restores the text of the revision of 2015 exactly as recorded in %s, after the 2003-2010 versions.\n\n'
           'Kind: revision\nIn-force: 2015-12-24\nSource: %s\n' % (RESTORE_2015[:12], API % 5144))
    commit(restore(head), 'Revision of 2023 of the Constitution', 'og-special-2023-08-04@amategeko.invalid',
           '2023-08-04 12:00:00 +0200',
           'Constitution: revision of 2023, text in force (as held)\n\n'
           'Restores the text in force, as revised in 2023 (Official Gazette n° Special of 04/08/2023), exactly as '
           'held before the 2003-2010 versions were added: English, Kinyarwanda and French.\n\n'
           'Kind: revision\nIn-force: 2023-08-04\nSource: %s\n' % (API % 3939))
    return shas


def main():
    global WORK
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, help='download and work directory (outside the repository)')
    ap.add_argument('--base-from', help='commit holding the 2003-06-04 text (skips the OCR of the 2003 scan)')
    ap.add_argument('--a1-from', help='commit holding the 2003-12-02 text (skips the OCR of Amendment n° 1)')
    ap.add_argument('--commit', action='store_true', help='make the commits on top of HEAD and print their ids')
    a = ap.parse_args()
    WORK = a.src
    fetch(a.src)
    if a.base_from:
        base = version_from_commit(a.base_from)
    else:
        ocr_pages(os.path.join(a.src, 'f10837.pdf'), os.path.join(a.src, 'ocr2003'), 58, 113)
        os.makedirs(os.path.join(a.src, 'ocr2003f'), exist_ok=True)
        apply_fixes(os.path.join(a.src, 'ocr2003'), os.path.join(a.src, 'ocr2003f'), 58, 113)
        transcribe(os.path.join(a.src, 'ocr2003f'), 58, 113, os.path.join(a.src, 'en2003.txt'))
        base = os.path.join(a.src, 'en2003.txt')
    a1 = None
    if a.a1_from:
        v1 = version_from_commit(a.a1_from)
        a1 = {n: v1.units[v1.idx(n)][3] for n in ('145', '147', '148', '161', '182', '192')}
    else:
        ocr_pages(os.path.join(a.src, 'f5149.pdf'), os.path.join(a.src, 'ocra1'), 5, 8)
        build_a1(os.path.join(a.src, 'ocra1'), os.path.join(a.src, 'a1.txt'))
    column_text(os.path.join(a.src, 'f5131.pdf'), os.path.join(a.src, 'a2.txt'), middle=False)
    column_text(os.path.join(a.src, 'f5132.pdf'), os.path.join(a.src, 'a3.txt'))
    column_text(os.path.join(a.src, 'f11489.pdf'), os.path.join(a.src, 'a4.txt'))
    out, repealed = build(base, a1)
    for date, v in out:
        print(date, len([u for u in v.units if u[0] == 'A']), 'articles')
    if a.commit:
        for sha in make_commits(out, git('rev-parse', 'HEAD')):
            print(sha)


if __name__ == '__main__':
    main()
