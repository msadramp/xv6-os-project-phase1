# engine.py -- tiny document engine on top of reportlab used to build the
# study guide and the project report. Content is a list of "blocks".
import re
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, Table, TableStyle, PageBreak, KeepTogether,
                                Preformatted, CondPageBreak)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon, Circle
from reportlab.lib.fonts import addMapping

F = "/usr/share/fonts/truetype/dejavu/"
L = "/usr/share/fonts/truetype/liberation/"
pdfmetrics.registerFont(TTFont("Sans", L + "LiberationSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("Sans-B", L + "LiberationSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-I", L + "LiberationSans-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Sans-BI", L + "LiberationSans-BoldItalic.ttf"))
pdfmetrics.registerFont(TTFont("Mono", F + "DejaVuSansMono.ttf"))
pdfmetrics.registerFont(TTFont("Mono-B", F + "DejaVuSansMono-Bold.ttf"))
addMapping("Sans", 0, 0, "Sans"); addMapping("Sans", 1, 0, "Sans-B")
addMapping("Sans", 0, 1, "Sans-I"); addMapping("Sans", 1, 1, "Sans-BI")
addMapping("Mono", 0, 0, "Mono"); addMapping("Mono", 1, 0, "Mono-B")

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#52606d")
ACCENT = colors.HexColor("#1757ac")
BLUE = colors.HexColor("#257de0")
ORANGE = colors.HexColor("#f47230")
LINE = colors.HexColor("#cbd2d9")
CODEBG = colors.HexColor("#f5f7fa")

S = {}
S["body"] = ParagraphStyle("body", fontName="Sans", fontSize=9.6, leading=14,
                           textColor=INK, spaceAfter=5)
S["small"] = ParagraphStyle("small", parent=S["body"], fontSize=8.4, leading=11.5)
S["cell"] = ParagraphStyle("cell", parent=S["body"], fontSize=8.3, leading=11, spaceAfter=0)
S["cellh"] = ParagraphStyle("cellh", parent=S["cell"], fontName="Sans-B", textColor=colors.white)
S["h1"] = ParagraphStyle("h1", fontName="Sans-B", fontSize=19, leading=24,
                         textColor=ACCENT, spaceBefore=4, spaceAfter=10)
S["h2"] = ParagraphStyle("h2", fontName="Sans-B", fontSize=13.2, leading=17,
                         textColor=INK, spaceBefore=10, spaceAfter=5)
S["h3"] = ParagraphStyle("h3", fontName="Sans-B", fontSize=10.6, leading=14,
                         textColor=ACCENT, spaceBefore=7, spaceAfter=3)
S["bullet"] = ParagraphStyle("bullet", parent=S["body"], leftIndent=14,
                             bulletIndent=4, spaceAfter=2.5)
S["code"] = ParagraphStyle("code", fontName="Mono", fontSize=7.6, leading=9.6,
                           textColor=INK)
S["caption"] = ParagraphStyle("caption", parent=S["small"], textColor=MUTED,
                              alignment=TA_CENTER, spaceBefore=2, spaceAfter=8)
S["toc1"] = ParagraphStyle("toc1", fontName="Sans-B", fontSize=10, leading=15, leftIndent=6)
S["toc2"] = ParagraphStyle("toc2", fontName="Sans", fontSize=8.8, leading=12, leftIndent=22,
                           textColor=MUTED)

CALLOUT = {
    "fact": ("VERIFIED FACT", "#e6f4ea", "#1e7b34"),
    "assume": ("ASSUMPTION / INTERPRETATION", "#fff4e0", "#a15c00"),
    "rec": ("RECOMMENDATION", "#e8f0fe", "#1757ac"),
    "tip": ("EXAM TIP", "#f3e8fd", "#6b2fa3"),
    "analogy": ("ANALOGY", "#eef6f8", "#0e6e7e"),
    "warn": ("COMMON MISTAKE", "#fdecea", "#b3261e"),
    "define": ("DEFINITION", "#f5f7fa", "#3e4c59"),
    "say": ("SAY THIS", "#fff8e1", "#8a6d00"),
}


def md(t):
    """very small inline markup: **bold**, *italic*, `code` (code spans are protected)."""
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    codes = []

    def keep(m):
        codes.append(m.group(1))
        return "\x00%d\x00" % (len(codes) - 1)
    t = re.sub(r"`([^`]+)`", keep, t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"\x00(\d+)\x00", lambda m: '<font name="Mono" size="8.4" color="#9a3412">%s</font>'
               % codes[int(m.group(1))], t)
    return t


class Doc(BaseDocTemplate):
    def __init__(self, path, title, **kw):
        super().__init__(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                         topMargin=20 * mm, bottomMargin=18 * mm, title=title,
                         author="Mohammad Sadra Mohammad Pour, Sana Abdali Hassanvand", **kw)
        self.doc_title = title
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate("main", [fr], onPage=self._decor)])

    def _decor(self, c, d):
        if d.page == 1:
            return
        c.saveState()
        c.setFont("Sans", 7.5); c.setFillColor(MUTED)
        c.drawString(20 * mm, 10 * mm, self.doc_title)
        c.drawRightString(A4[0] - 20 * mm, 10 * mm, "Page %d" % d.page)
        c.setStrokeColor(LINE); c.line(20 * mm, 13 * mm, A4[0] - 20 * mm, 13 * mm)
        c.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and getattr(f, "_toc", None):
            lvl, text = f._toc
            key = "h%d_%d" % (lvl, id(f))
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(re.sub("<[^>]+>", "", text), key, level=lvl - 1)
            self.notify("TOCEntry", (lvl - 1, text, self.page, key))


class B:
    """Block builder."""
    def __init__(self):
        self.f = []
        self.n1 = 0
        self.n2 = 0
        self.numbered = True

    def h1(self, t, newpage=True):
        if newpage:
            self.f.append(PageBreak())
        self.n1 += 1; self.n2 = 0
        txt = ("%d. %s" % (self.n1, t)) if self.numbered else t
        p = Paragraph(md(txt), S["h1"]); p._toc = (1, md(txt))
        self.f.append(p)
        self.f.append(Table([[""]], colWidths=[170 * mm], rowHeights=[1.2],
                            style=[("LINEABOVE", (0, 0), (-1, -1), 1.2, ACCENT)]))
        self.f.append(Spacer(1, 4))

    def h2(self, t):
        self.n2 += 1
        txt = ("%d.%d %s" % (self.n1, self.n2, t)) if self.numbered else t
        p = Paragraph(md(txt), S["h2"]); p._toc = (2, md(txt))
        self.f.append(CondPageBreak(65 * mm))
        self.f.append(p)

    def h3(self, t):
        self.f.append(CondPageBreak(25 * mm))
        self.f.append(Paragraph(md(t), S["h3"]))

    def p(self, *ts):
        for t in ts:
            self.f.append(Paragraph(md(t), S["body"]))

    def bl(self, items, style="bullet"):
        for it in items:
            self.f.append(Paragraph(md(it), S[style], bulletText="•"))
        self.f.append(Spacer(1, 3))

    def nl(self, items):
        for i, it in enumerate(items, 1):
            self.f.append(Paragraph(md(it), S["bullet"], bulletText="%d." % i))
        self.f.append(Spacer(1, 3))

    def code(self, text, title=None):
        text = text.strip("\n")
        if text.count("\n") > 48:  # too tall: split into page-friendly chunks
            return self.longcode(text, title, 45)
        pre = Preformatted(text, S["code"])
        cell = []
        if title:
            cell.append(Paragraph('<font name="Sans-B" size="7.6" color="#52606d">%s</font>'
                                  % md(title), S["small"]))
            cell.append(Spacer(1, 3))
        cell.append(pre)
        t = Table([[cell]], colWidths=[170 * mm])  # one cell: title never separated
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODEBG),
                               ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                               ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                               ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        self.f.append(t)
        self.f.append(Spacer(1, 6))

    def longcode(self, text, title=None, chunk=45):
        lines = text.strip("\n").split("\n")
        for i in range(0, len(lines), chunk):
            self.code("\n".join(lines[i:i + chunk]),
                      title if i == 0 else (title + " (continued)" if title else None))

    def call(self, kind, *ts):
        label, bg, fg = CALLOUT[kind]
        inner = [Paragraph('<font name="Sans-B" size="7.4" color="%s">%s</font>' % (fg, label),
                           S["small"])]
        for t in ts:
            if isinstance(t, list):
                for it in t:
                    inner.append(Paragraph(md(it), S["bullet"], bulletText="•"))
            else:
                inner.append(Paragraph(md(t), S["body"]))
        tb = Table([[inner]], colWidths=[170 * mm])
        tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                                ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(fg)),
                                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                                ("TOPPADDING", (0, 0), (-1, -1), 5),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        self.f.append(tb)
        self.f.append(Spacer(1, 7))

    def table(self, rows, widths=None, header=True, font=None):
        st = S["cell"] if font is None else font
        data = []
        for i, r in enumerate(rows):
            data.append([Paragraph(md(str(c)), S["cellh"] if (header and i == 0) else st)
                         for c in r])
        if widths is None:
            widths = [170.0 / len(rows[0])] * len(rows[0])
        t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
        ts = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if header:
            ts.append(("BACKGROUND", (0, 0), (-1, 0), ACCENT))
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                ts.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f9fb")))
        t.setStyle(TableStyle(ts))
        self.f.append(t)
        self.f.append(Spacer(1, 8))

    def qa(self, n, q, a, level=None):
        tag = (' <font size="7.5" color="#52606d">[%s]</font>' % level) if level else ""
        items = [Paragraph('<b>Q%s.</b> %s%s' % (n, md(q), tag), S["body"])]
        for para in (a if isinstance(a, list) else [a]):
            items.append(Paragraph(md(para), ParagraphStyle("ans", parent=S["body"],
                                                            leftIndent=14, textColor=colors.HexColor("#323f4b"))))
        self.f.append(KeepTogether(items))
        self.f.append(Spacer(1, 3))

    def fig(self, drawing, caption):
        self.f.append(KeepTogether([drawing, Paragraph(md(caption), S["caption"])]))

    def sp(self, h=6):
        self.f.append(Spacer(1, h))

    def raw(self, fl):
        self.f.append(fl)


# ---------------------------------------------------------------- drawing helpers
def box(d, x, y, w, h, text, fill="#e8f0fe", stroke="#1757ac", fs=7.5, bold=False, tc="#1f2933"):
    d.add(Rect(x, y, w, h, rx=4, ry=4, fillColor=colors.HexColor(fill),
               strokeColor=colors.HexColor(stroke), strokeWidth=0.8))
    lines = text.split("\n")
    lh = fs + 2
    y0 = y + h / 2 + (len(lines) - 1) * lh / 2 - fs / 3
    for i, ln in enumerate(lines):
        d.add(String(x + w / 2, y0 - i * lh, ln, fontName="Sans-B" if (bold and i == 0) else "Sans",
                     fontSize=fs, fillColor=colors.HexColor(tc), textAnchor="middle"))


def arrow(d, x1, y1, x2, y2, label=None, color="#3e4c59", fs=6.8, dx=0, dy=3, dash=None):
    import math
    c = colors.HexColor(color)
    ln = Line(x1, y1, x2, y2, strokeColor=c, strokeWidth=0.9)
    if dash:
        ln.strokeDashArray = dash
    d.add(ln)
    a = math.atan2(y2 - y1, x2 - x1)
    s = 5
    p1 = (x2 - s * math.cos(a - 0.4), y2 - s * math.sin(a - 0.4))
    p2 = (x2 - s * math.cos(a + 0.4), y2 - s * math.sin(a + 0.4))
    d.add(Polygon([x2, y2, p1[0], p1[1], p2[0], p2[1]], fillColor=c, strokeColor=c))
    if label:
        d.add(String((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, label, fontName="Sans",
                     fontSize=fs, fillColor=colors.HexColor("#323f4b"), textAnchor="middle"))


def text(d, x, y, t, fs=7, color="#323f4b", anchor="start", bold=False):
    d.add(String(x, y, t, fontName="Sans-B" if bold else "Sans", fontSize=fs,
                 fillColor=colors.HexColor(color), textAnchor=anchor))


def grouped_bars(title_left, cats, s1, s2, n1, n2, w=470, h=190, ymax=None, unit="%"):
    """Two-series grouped bar chart with value labels (accessible: labels + legend)."""
    d = Drawing(w, h)
    left, bottom, top = 40, 34, h - 22
    ph = top - bottom
    ymax = ymax or max(s1 + s2) * 1.18
    # recessive grid
    for k in range(5):
        v = ymax * k / 4
        yy = bottom + ph * k / 4
        d.add(Line(left, yy, w - 10, yy, strokeColor=colors.HexColor("#e4e7eb"), strokeWidth=0.5))
        text(d, left - 4, yy - 2.5, "%.0f%s" % (v, unit), 6.5, "#52606d", "end")
    gw = (w - 10 - left) / len(cats)
    bw = min(26, gw * 0.3)
    for i, cname in enumerate(cats):
        cx = left + gw * i + gw / 2
        for j, (vals, col) in enumerate(((s1, BLUE), (s2, ORANGE))):
            v = vals[i]
            bh = ph * v / ymax
            x = cx - bw - 1 + j * (bw + 2)  # 2px gap between adjacent bars
            d.add(Rect(x, bottom, bw, bh, fillColor=col, strokeColor=None, rx=2, ry=2))
            text(d, x + bw / 2, bottom + bh + 3, ("%.1f" % v), 6.6, "#1f2933", "middle")
        text(d, cx, bottom - 12, cname, 7.2, "#1f2933", "middle")
    d.add(Line(left, bottom, w - 10, bottom, strokeColor=colors.HexColor("#9aa5b1"), strokeWidth=0.7))
    # legend
    lx = left
    for name, col in ((n1, BLUE), (n2, ORANGE)):
        d.add(Rect(lx, h - 12, 9, 9, fillColor=col, strokeColor=None, rx=2, ry=2))
        text(d, lx + 13, h - 10.5, name, 7.2, "#1f2933")
        lx += 13 + len(name) * 4.6 + 18
    text(d, w - 10, h - 10.5, title_left, 7.2, "#52606d", "end")
    return d
