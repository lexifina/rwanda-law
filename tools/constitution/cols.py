"""Word boxes from a PDF with pypdfium2, in PyMuPDF's get_text('words') shape: (x0, y0, x1, y1, word) with y from
the top of the page. Used to read the Kinyarwanda (left) and French (right) columns with tools/extract.py's rules."""
import pypdfium2 as pdfium


class Rect:
    def __init__(self, w, h):
        self.width, self.height = w, h


class Page:
    def __init__(self, page):
        w, h = page.get_size()
        self.rect = Rect(w, h)
        tp = page.get_textpage()
        n = tp.count_chars()
        words, cur, box = [], [], None
        for i in range(n):
            ch = tp.get_text_range(i, 1)
            if not ch or ch.isspace() or ch in '\r\n￾\x02':
                if cur:
                    words.append((box[0], box[1], box[2], box[3], ''.join(cur)))
                cur, box = [], None
                continue
            l, b, r, t = tp.get_charbox(i, loose=True)
            y0, y1 = h - t, h - b
            if cur and (l - box[2] > 2.5 or abs(y0 - box[1]) > 4):
                words.append((box[0], box[1], box[2], box[3], ''.join(cur)))
                cur, box = [], None
            if box is None:
                box = [l, y0, r, y1]
            else:
                box = [min(box[0], l), min(box[1], y0), max(box[2], r), max(box[3], y1)]
            cur.append(ch)
        if cur:
            words.append((box[0], box[1], box[2], box[3], ''.join(cur)))
        self.words = words

    def get_text(self, kind):
        return self.words


def open_doc(path):
    return [Page(p) for p in pdfium.PdfDocument(path)]
