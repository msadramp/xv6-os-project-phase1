# build_slides.py -- builds deliverables/Presentation.pptx from slides_data.py
import sys
sys.path.insert(0, "/home/user/deliverables/src")
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from PIL import Image
from slides_data import SLIDES

FIG = "/tmp/claude-0/s/436632134015/scratchpad/figpng/"
FIGS = {2: "states", 4: "states", 6: "architecture", 7: "syscall_path", 8: "lock_order", 9: "mlfq_queues",
        10: "sjf_tree", 11: "bars_sjf", 12: "vruntime_chart", 13: "bars_cfs"}
ACCENT = RGBColor(0x17, 0x57, 0xAC)
INK = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x52, 0x60, 0x6D)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
blank = prs.slide_layouts[6]
W, H = prs.slide_width, prs.slide_height


def rect(s, x, y, w, h, color):
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    r.fill.solid(); r.fill.fore_color.rgb = color; r.line.fill.background()
    return r


def textbox(s, x, y, w, h, text, size, color=INK, bold=False, align=None):
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = text
    p.font.size = Pt(size); p.font.bold = bold; p.font.color.rgb = color; p.font.name = "Calibri"
    if align:
        p.alignment = align
    return tf


def add_picture_fit(s, path, x, y, maxw, maxh):
    im = Image.open(path); iw, ih = im.size
    scale = min(maxw / iw, maxh / ih)
    w, h = int(iw * scale), int(ih * scale)
    s.shapes.add_picture(path, x + (maxw - w) // 2, y + (maxh - h) // 2, w, h)


for i, sd in enumerate(SLIDES, 1):
    s = prs.slides.add_slide(blank)
    if i == 1:
        rect(s, 0, 0, W, H, ACCENT)
        textbox(s, Inches(0.9), Inches(2.0), Inches(11.5), Inches(1.8), sd["title"], 40, RGBColor(255, 255, 255), True)
        textbox(s, Inches(0.9), Inches(3.9), Inches(11.5), Inches(0.8), sd["subtitle"], 20, RGBColor(0xDB, 0xEA, 0xFE))
        tf = textbox(s, Inches(0.9), Inches(5.2), Inches(11.5), Inches(1.5), sd["bullets"][0], 16, RGBColor(255, 255, 255))
        for line in sd["bullets"][1:]:
            p = tf.add_paragraph(); p.text = line; p.font.size = Pt(16)
            p.font.color.rgb = RGBColor(255, 255, 255); p.font.name = "Calibri"
    else:
        rect(s, 0, 0, Inches(0.18), H, ACCENT)
        textbox(s, Inches(0.6), Inches(0.35), Inches(12.2), Inches(0.9), sd["title"], 30, ACCENT, True)
        rect(s, Inches(0.6), Inches(1.2), Inches(1.4), Emu(38000), ACCENT)
        fig = FIGS.get(i)
        bw = Inches(6.3) if fig else Inches(12.0)
        tb = s.shapes.add_textbox(Inches(0.6), Inches(1.55), bw, Inches(5.4))
        tf = tb.text_frame; tf.word_wrap = True
        first = True
        for line in sd["bullets"]:
            sub = line.startswith("   ")
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.text = ("– " if sub else "• ") + line.strip()
            p.level = 1 if sub else 0
            p.font.size = Pt(16 if sub else (19 if fig else 21))
            p.font.color.rgb = MUTED if sub else INK
            p.font.name = "Calibri"
            p.space_after = Pt(9)
        if fig:
            add_picture_fit(s, FIG + fig + ".png", Inches(7.1), Inches(1.5), Inches(5.9), Inches(5.3))
        textbox(s, Inches(0.6), Inches(7.0), Inches(8), Inches(0.35), "OS Project Phase 1 – xv6 schedulers", 10, MUTED)
        textbox(s, Inches(11.8), Inches(7.0), Inches(1.0), Inches(0.35), str(i), 10, MUTED, align=PP_ALIGN.RIGHT)
    notes = s.notes_slide.notes_text_frame
    notes.text = ("SAY: " + sd["say"] + "\n\nEMPHASISE: " + "; ".join(sd["emph"]) +
                  "\n\nLIKELY QUESTIONS:\n" + "\n".join("- " + q for q in sd["qs"]))

prs.save("/home/user/deliverables/Presentation.pptx")
print("slides:", len(prs.slides))
