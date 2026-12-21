"""Markdown and PDF renderers for report blocks."""
from __future__ import annotations

from pathlib import Path
from typing import List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from .builder import Block


def _md_cell(v) -> str:
    return str(v).replace("|", "\\|").replace("\n", " ")


def render_markdown(blocks: List[Block], img_rel_to: Path | None = None) -> str:
    out: List[str] = []
    for kind, val in blocks:
        if kind == "title":
            out += [f"# {val['title']}", f"## {val['subtitle']}", ""] + [f"*{l}*  " for l in val["lines"]] + [""]
        elif kind == "h1":
            out += [f"## {val}", ""]
        elif kind == "h2":
            out += [f"### {val}", ""]
        elif kind == "h3":
            out += [f"#### {val}", ""]
        elif kind == "p":
            out += [val, ""]
        elif kind == "bullets":
            out += [f"- {b}" for b in val] + [""]
        elif kind == "kv":
            out += ["| Item | Value |", "|---|---|"] + [f"| {_md_cell(k)} | {_md_cell(v)} |" for k, v in val] + [""]
        elif kind == "table":
            out += ["| " + " | ".join(val["header"]) + " |", "|" + "---|" * len(val["header"])]
            out += ["| " + " | ".join(_md_cell(c) for c in r) + " |" for r in val["rows"]] + [""]
        elif kind == "code":
            out += ["```", val, "```", ""]
        elif kind == "img":
            p = Path(val["path"])
            ref = p.as_posix()
            if img_rel_to is not None:
                try:
                    import os
                    ref = Path(os.path.relpath(p, img_rel_to)).as_posix()
                except ValueError:
                    pass
            out += [f"![{val['caption']}]({ref})", f"*{val['caption']}*", ""]
        elif kind == "pagebreak":
            out += ["---", ""]
    return "\n".join(out)


DARK = colors.HexColor("#0f172a")
ACCENT = colors.HexColor("#f59e0b")
ROW = colors.HexColor("#f1f5f9")


def _styles():
    ss = getSampleStyleSheet()
    st = {
        "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, textColor=DARK, spaceBefore=10, spaceAfter=6,
                             keepWithNext=1),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, textColor=DARK, keepWithNext=1),
        "h3": ParagraphStyle("h3", parent=ss["Heading3"], fontSize=11, textColor=colors.HexColor("#b45309"),
                             keepWithNext=1),
        "p": ParagraphStyle("p", parent=ss["BodyText"], fontSize=9.5, leading=13),
        "cell": ParagraphStyle("cell", parent=ss["BodyText"], fontSize=7.5, leading=9),
        "cellh": ParagraphStyle("cellh", parent=ss["BodyText"], fontSize=7.5, leading=9, textColor=colors.white,
                                fontName="Helvetica-Bold"),
        "code": ParagraphStyle("code", parent=ss["Code"], fontSize=7, leading=8.5, backColor=ROW),
        "cap": ParagraphStyle("cap", parent=ss["BodyText"], fontSize=8, alignment=TA_CENTER,
                              textColor=colors.HexColor("#475569")),
        "title": ParagraphStyle("title", parent=ss["Title"], fontSize=40, leading=48, textColor=DARK, spaceAfter=10),
        "subtitle": ParagraphStyle("subtitle", parent=ss["Title"], fontSize=16, leading=21,
                                   textColor=colors.HexColor("#b45309")),
        "cover": ParagraphStyle("cover", parent=ss["BodyText"], fontSize=11, alignment=TA_CENTER, leading=16),
    }
    return st


def _table(header, rows, widths, avail, st):
    data = [[Paragraph(escape(str(h)), st["cellh"]) for h in header]]
    data += [[Paragraph(escape(str(c)), st["cell"]) for c in r] for r in rows]
    cw = [w * avail for w in widths] if widths else None
    t = Table(data, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def render_pdf(blocks: List[Block], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    st = _styles()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm, title="OTShield Technical Report",
                            author="OTShield")
    avail = doc.width
    story = []
    for kind, val in blocks:
        if kind == "title":
            story += [Spacer(1, 5 * cm), Paragraph("OTShield", st["title"]), Paragraph(escape(val["subtitle"]),
                                                                                    st["subtitle"]), Spacer(1, 1.5 * cm)]
            story += [Paragraph(escape(l), st["cover"]) for l in val["lines"]]
        elif kind in ("h1", "h2", "h3"):
            story.append(Paragraph(escape(val), st[kind]))
        elif kind == "p":
            story.append(Paragraph(escape(val), st["p"]))
            story.append(Spacer(1, 3))
        elif kind == "bullets":
            for b in val:
                story.append(Paragraph("&bull; " + escape(b), st["p"]))
            story.append(Spacer(1, 4))
        elif kind == "kv":
            story.append(_table(["Item", "Value"], [[k, v] for k, v in val], [0.35, 0.65], avail, st))
            story.append(Spacer(1, 6))
        elif kind == "table":
            story.append(_table(val["header"], val["rows"], val.get("widths"), avail, st))
            story.append(Spacer(1, 6))
        elif kind == "code":
            story.append(Preformatted(val, st["code"]))
            story.append(Spacer(1, 6))
        elif kind == "img":
            p = Path(val["path"])
            if p.exists():
                from PIL import Image as PILImage
                with PILImage.open(p) as im:
                    w, h = im.size
                iw = avail
                ih = iw * h / w
                if ih > 15 * cm:
                    ih = 15 * cm
                    iw = ih * w / h
                story += [Image(str(p), width=iw, height=ih), Paragraph(escape(val["caption"]), st["cap"]),
                          Spacer(1, 8)]
        elif kind == "pagebreak":
            story.append(PageBreak())

    def _footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(1.8 * cm, 1 * cm, "OTShield - educational demonstration; simulated lab, no compliance claimed")
        canvas.drawRightString(A4[0] - 1.8 * cm, 1 * cm, f"Page {doc_.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return path
