"""CV and cover letter generator, driven by a Profile.

The layout is Neela's approved master CV (A4, Calibri, blue section rules,
dates right-aligned), with every personal detail taken from the profile instead
of being hardcoded. Each build runs the hygiene rules and reports the page count.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips

from . import hygiene
from .models import Profile, SkillRow

BLUE = RGBColor(0x1F, 0x4E, 0x79)
CONTENT_WIDTH = 10106  # twips: A4 width minus 900-twip margins


# ── Layout helpers (unchanged from generate_cv.py) ───────────────────────────
def _set_cell_margins(cell, top=0, start=0, bottom=0, end=0):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for side, val in [('top', top), ('start', start), ('bottom', bottom), ('end', end)]:
        node = OxmlElement(f'w:{side}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def _no_border_table(doc, left_w, right_w):
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.style = 'Table Grid'
    tbl = table._tbl
    tblPr = tbl.find(qn('w:tblPr'))
    if tblPr is None:
        tblPr = OxmlElement('w:tblPr')
    tblBorders = OxmlElement('w:tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        b = OxmlElement(f'w:{side}')
        b.set(qn('w:val'), 'none')
        tblBorders.append(b)
    tblPr.append(tblBorders)
    for i, w in enumerate([left_w, right_w]):
        cell = table.rows[0].cells[i]
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        tcW = OxmlElement('w:tcW')
        tcW.set(qn('w:w'), str(w))
        tcW.set(qn('w:type'), 'dxa')
        tcPr.append(tcW)
        _set_cell_margins(cell)
    return table

def _add_hr(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after  = Pt(1)
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'),   'single')
    bottom.set(qn('w:sz'),    '6')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), '1F4E79')
    pBdr.append(bottom)
    p._p.get_or_add_pPr().append(pBdr)

def _section_header(doc, text):
    _add_hr(doc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after  = Pt(0)
    run = p.add_run(text.upper())
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(9)
    run.font.color.rgb = BLUE

def _tight_para(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after  = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 1.0
    return p

def _bullet_para(doc, text, bold=False, size=10):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after  = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.left_indent  = Twips(300)
    r = p.add_run(text)
    r.bold = bold
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    return p

def _desc_para(doc, text):
    p = _tight_para(doc)
    p.paragraph_format.left_indent = Twips(300)
    r = p.add_run(text)
    r.italic = True
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    return p

def _href(para, text, url, size=9):
    """Append a clickable hyperlink run to an existing paragraph."""
    r_id = para.part.relate_to(
        url,
        'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
        is_external=True,
    )
    hl = OxmlElement('w:hyperlink')
    hl.set(qn('r:id'), r_id)
    wr = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    rf = OxmlElement('w:rFonts')
    rf.set(qn('w:ascii'), 'Calibri')
    rf.set(qn('w:hAnsi'), 'Calibri')
    rPr.append(rf)
    sz = OxmlElement('w:sz')
    sz.set(qn('w:val'), str(int(size * 2)))
    rPr.append(sz)
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rPr.append(u)
    wr.append(rPr)
    t = OxmlElement('w:t')
    t.set(qn('xml:space'), 'preserve')
    t.text = text
    wr.append(t)
    hl.append(wr)
    para._p.append(hl)

def _two_col_row(doc, left_text, right_text, left_bold=True, cw=10106, size=10):
    right_w = 1700
    left_w  = cw - right_w
    table = _no_border_table(doc, left_w, right_w)
    lc = table.rows[0].cells[0]
    rc = table.rows[0].cells[1]
    lp = lc.paragraphs[0]
    lp.paragraph_format.space_before = Pt(0)
    lp.paragraph_format.space_after  = Pt(0)
    lp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    lp.paragraph_format.line_spacing = 1.0
    lr = lp.add_run(left_text)
    lr.bold = left_bold
    lr.font.name = "Calibri"
    lr.font.size = Pt(size)
    rc.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    rp = rc.paragraphs[0]
    rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rp.paragraph_format.space_before = Pt(0)
    rp.paragraph_format.space_after  = Pt(0)
    rp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    rp.paragraph_format.line_spacing = 1.0
    rr = rp.add_run(right_text)
    rr.font.name = "Calibri"
    rr.font.size = Pt(size)
    return table



def _add_mixed_runs(para, text, size=9, default_bold=False):
    """Add runs to para, bolding text wrapped in **...**."""
    parts = re.split(r'(\*\*.*?\*\*)', text)
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            r = para.add_run(part[2:-2])
            r.bold = True
        else:
            r = para.add_run(part)
            r.bold = default_bold
        r.font.name = "Calibri"
        r.font.size = Pt(size)


# ── CV ───────────────────────────────────────────────────────────────────────
@dataclass
class BuildResult:
    docx: str
    pdf: str | None
    pages: int | None
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def _header_row(doc, items, space_after):
    """items = [(icon, text, url_or_None)], centred, icons in blue."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    for i, (icon, text, url) in enumerate(items):
        if icon:
            ri = p.add_run(icon)
            ri.bold = True
            ri.font.color.rgb = BLUE
            ri.font.size = Pt(9)
            p.add_run("  ").font.size = Pt(9)
        if url:
            _href(p, text, url, size=9)
        else:
            p.add_run(text).font.size = Pt(9)
        if i < len(items) - 1:
            p.add_run("       ").font.size = Pt(9)


def build_cv(profile: Profile, out_path: str, skills: list[SkillRow] | None = None,
             pdf: bool = True) -> BuildResult:
    """Write the CV as .docx (and .pdf). `skills` overrides the profile's rows."""
    skills = skills if skills is not None else profile.skills
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Twips(11906), Twips(16838)
    for attr in ["top_margin", "bottom_margin", "left_margin", "right_margin"]:
        setattr(sec, attr, Twips(900))

    # Name
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(profile.name.upper())
    r.bold, r.font.name, r.font.size, r.font.color.rgb = True, "Calibri", Pt(22), BLUE

    # Contact rows
    row1 = [("✉", profile.email, f"mailto:{profile.email}")]
    if profile.phone:
        row1.append(("✆", profile.phone, None))
    if profile.linkedin:
        row1.append(("LinkedIn", profile.linkedin.label, profile.linkedin.url))
    row2 = []
    if profile.location:
        row2.append(("◉", profile.location, None))
    row2 += [(h.icon, h.text, h.url) for h in profile.header_extra]
    if profile.github:
        row2.append(("GitHub", profile.github.label, profile.github.url))
    _header_row(doc, row1, 1)
    if row2:
        _header_row(doc, row2, 3)

    if profile.education:
        _section_header(doc, "Education")
        for e in profile.education:
            _two_col_row(doc, e.title, e.date, size=10)
            if e.institution:
                q = _tight_para(doc)
                q.paragraph_format.left_indent = Twips(300)
                rr = q.add_run(e.institution)
                rr.bold, rr.font.name, rr.font.size = True, "Calibri", Pt(10)
            if e.subtitle:
                _desc_para(doc, e.subtitle)
            if e.coursework:
                _desc_para(doc, e.coursework)

    if skills:
        _section_header(doc, "Skills")
        for s in skills:
            q = _tight_para(doc)
            rb = q.add_run(f"{s.label}:  ")
            rb.bold, rb.font.name, rb.font.size = True, "Calibri", Pt(9)
            ri = q.add_run(s.items)
            ri.font.name, ri.font.size = "Calibri", Pt(9)

    if profile.experience:
        _section_header(doc, "Work Experience")
        for x in profile.experience:
            head = f"{x.role}  |  {x.employer}" + (f"  ({x.tech})" if x.tech else "")
            q = _tight_para(doc)
            q.paragraph_format.tab_stops.add_tab_stop(Twips(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
            rb = q.add_run(head)
            rb.bold, rb.font.name, rb.font.size = True, "Calibri", Pt(9.5)
            rd = q.add_run("\t" + x.date)
            rd.font.name, rd.font.size = "Calibri", Pt(9.5)
            for b in x.bullets:
                bp = doc.add_paragraph(style="List Bullet")
                bf = bp.paragraph_format
                bf.space_before, bf.space_after = Pt(0), Pt(0)
                bf.line_spacing_rule, bf.line_spacing = WD_LINE_SPACING.MULTIPLE, 1.08
                bf.left_indent = Twips(300)
                _add_mixed_runs(bp, b, size=9)
            if x.links:
                rp = _tight_para(doc)
                rp.paragraph_format.left_indent = Twips(480)
                rr = rp.add_run(x.result_pre)
                rr.italic, rr.font.name, rr.font.size = True, "Calibri", Pt(8.5)
                for k, link in enumerate(x.links):
                    if k:
                        sx = rp.add_run(", ")
                        sx.font.name, sx.font.size = "Calibri", Pt(8.5)
                    _href(rp, link.label, link.url, size=8.5)

    if profile.projects:
        _section_header(doc, "Projects")
        for pr in profile.projects:
            _two_col_row(doc, pr.title, pr.date)
            if pr.tools:
                q = _tight_para(doc)
                q.paragraph_format.left_indent = Twips(300)
                rt = q.add_run(pr.tools)
                rt.bold, rt.font.name, rt.font.size = True, "Calibri", Pt(9.5)
            for b in pr.bullets:
                _bullet_para(doc, b)

    if profile.certifications:
        _section_header(doc, "Certifications")
        for c in profile.certifications:
            _bullet_para(doc, c.title, bold=True)
            if c.desc:
                _desc_para(doc, c.desc)

    # Page fill: scale body line spacing, a little air above section headings
    scale = profile.layout.line_spacing_scale
    heads = {"EDUCATION", "SKILLS", "WORK EXPERIENCE", "PROJECTS", "CERTIFICATIONS"}
    paras = list(doc.paragraphs) + [q for t in doc.tables for row in t.rows for c in row.cells for q in c.paragraphs]
    n_header = 3 if row2 else 2
    for q in paras[n_header:]:
        qf = q.paragraph_format
        base = qf.line_spacing if isinstance(qf.line_spacing, float) else 1.0
        qf.line_spacing = base * scale
        if scale != 1.0 and q.text.strip() in heads:
            qf.space_before = Pt((qf.space_before.pt if qf.space_before else 0) + 4)

    return _finish(doc, out_path, profile.name, f"CV - {profile.name}", pdf, max_pages=1)


# ── Cover letter ─────────────────────────────────────────────────────────────
def _cl_para(doc, text, align=WD_ALIGN_PARAGRAPH.LEFT, bold=False, after=0, justify=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else align
    pf = p.paragraph_format
    pf.space_before, pf.space_after = Pt(0), Pt(after)
    pf.line_spacing = Pt(14 if justify else 13)
    r = p.add_run(text)
    r.bold, r.font.name, r.font.size = bold, "Calibri", Pt(11)
    return p


def build_cover_letter(profile: Profile, company: str, role: str, location: str,
                       paragraphs: list[str], out_path: str, pdf: bool = True,
                       today: date | None = None) -> BuildResult:
    """Neela's approved letter layout: sender right, date right, 'Re:' line, body justified."""
    if not 1 <= len(paragraphs) <= 5:
        raise ValueError("give 1 to 5 body paragraphs")
    role_clean = re.sub(r"\s*[–—-]\s*", " ", role).strip()
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    for attr in ["top_margin", "bottom_margin", "left_margin", "right_margin"]:
        setattr(s, attr, Cm(2.54))
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    st.paragraph_format.space_before = st.paragraph_format.space_after = Pt(0)

    R = WD_ALIGN_PARAGRAPH.RIGHT
    _cl_para(doc, profile.name, R, bold=True)
    if profile.location:
        _cl_para(doc, profile.location, R)
    if profile.phone:
        _cl_para(doc, profile.phone, R)
    _cl_para(doc, profile.email, R, after=6)
    _cl_para(doc, (today or date.today()).strftime("%d.%m.%Y"), R, after=8)
    _cl_para(doc, "Hiring Manager", bold=True)
    _cl_para(doc, company, bold=True)
    _cl_para(doc, location, after=8)
    _cl_para(doc, f"Re: Application for {role_clean}", bold=True, after=8)
    for i, text in enumerate(paragraphs):
        _cl_para(doc, text, after=10 if i < len(paragraphs) - 1 else 8, justify=True)
    _cl_para(doc, "Kind regards,")
    _cl_para(doc, "")
    _cl_para(doc, profile.name, bold=True)
    return _finish(doc, out_path, profile.name, f"Cover Letter - {profile.name}", pdf, max_pages=1)


# ── Shared finish: hygiene, PDF, checks ──────────────────────────────────────
def _finish(doc, out_path, author, title, pdf, max_pages) -> BuildResult:
    hygiene.sanitize_doc(doc, author=author, title=title)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    doc.save(out_path)
    pdf_path, pages, notes = None, None, []
    if pdf:
        try:
            pdf_path = hygiene.convert_to_pdf(out_path)
            hygiene.clean_pdf(pdf_path, author=author, title=title)
            pages = hygiene.pdf_pages(pdf_path)
        except RuntimeError as e:   # LibreOffice missing: Word file is still fine
            pdf_path, notes = None, [str(e)]
    problems = hygiene.check_files(out_path, pdf_path, author)
    if pages is not None and pages > max_pages:
        problems.append(f"{pages} pages, must be {max_pages}: shorten text or lower line_spacing_scale")
    return BuildResult(out_path, pdf_path, pages, problems, notes)


# ── Tailoring (honest: reorder, never invent) ────────────────────────────────
def _split_items(items: str) -> list[str]:
    """Split 'A, B (x, y), C' on top-level commas only."""
    out, depth, cur = [], 0, ""
    for ch in items:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip().rstrip("."))
    return out


def tailor_skills(profile: Profile, ad_text: str) -> list[SkillRow]:
    """Skill rows reordered so what the ad asks for comes first.

    Items inside each row that share keywords with the ad move to the front,
    and rows with more matches move up. Nothing is added: keywords the profile
    lacks are reported by the fit score for the user to decide on.
    """
    from .scoring import _extract_keywords
    ad_kw = set(_extract_keywords(ad_text))

    def hits(text: str) -> int:
        return len(ad_kw & set(_extract_keywords(text)))

    rows = []
    for s in profile.skills:
        items = _split_items(s.items)
        ranked = sorted(items, key=lambda it: -hits(it))  # stable: ties keep order
        rows.append(SkillRow(label=s.label, items=", ".join(ranked)))
    # language row stays last wherever it was
    lang = [r for r in rows if r.label.lower().startswith(("language", "sprache"))]
    rest = [r for r in rows if r not in lang]
    rest.sort(key=lambda r: -hits(r.items))
    return rest + lang
