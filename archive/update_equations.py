#!/usr/bin/env python3
"""Targeted edits: modelling formulas for the square-window case.

Manuscript (photonics-4694177_b_R3p7.docx)
  * replaces the earlier inline "A(r) = ..." sentence by display Equations (7)-(9):
      (7) A(rho) = E0 rho / sqrt(rho^2 + eps^2),  |y| <= w, |z| <= w
      (8) radial components entered in COMSOL
      (9) azimuthal components entered in COMSOL
  * one sentence pointing to the circularly masked case in the Supplementary
    Materials (no mask formula in the main text)
  * "Equations (1)-(6)" -> "Equations (1)-(9)"
Supplementary Materials
  * mask formulas (S1), (S2) as display equations; r -> rho notation
Reply to Reviewer 3: notation r -> rho, cite Equations (7)-(9).
Backups go to Revision/bak/.  Inserted text is highlighted yellow.
"""

from __future__ import annotations

import copy
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import parse_xml
from docx.text.paragraph import Paragraph
from docx.text.run import Run

REV = Path("/Volumes/home/BU_OneDrive/Desktop2/LLM_Paper/Revision")
MS = REV / "photonics-4694177_b_R3p7.docx"
SUPP = REV / "photonics-4694177_Supplementary_Materials.docx"
REPLY = REV / "photonics-4694177_Response_Reviewer3_Point7.docx"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS = f'xmlns:w="{W}" xmlns:m="{M}"'
HL = '<w:rPr><w:highlight w:val="yellow"/></w:rPr>'


# ------------------------------------------------------------------ OMML helpers
def mr(text: str, upright: bool = False) -> str:
    from xml.sax.saxutils import escape
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if upright else ""
    return f'<m:r>{sty}{HL}<m:t xml:space="preserve">{escape(text)}</m:t></m:r>'


def sub(base: str, s: str) -> str:
    return f"<m:sSub><m:e>{base}</m:e><m:sub>{s}</m:sub></m:sSub>"


def sup(base: str, s: str) -> str:
    return f"<m:sSup><m:e>{base}</m:e><m:sup>{s}</m:sup></m:sSup>"


def frac(num: str, den: str) -> str:
    return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"


def sqrt(e: str) -> str:
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{e}</m:e></m:rad>'


def paren(e: str, beg: str = "(", end: str = ")") -> str:
    return (f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr>'
            f"<m:e>{e}</m:e></m:d>")


def eqarr(rows: list[str]) -> str:
    return "<m:eqArr>" + "".join(f"<m:e>{r}</m:e>" for r in rows) + "</m:eqArr>"


def omath(content: str) -> str:
    return f"<m:oMath {NS}>{content}</m:oMath>"


E0 = sub(mr("E"), mr("0", upright=True))
RHO, EPS = mr("ρ"), mr("ε")
SQ = lambda v: sup(mr(v), mr("2", upright=True))  # noqa: E731
DEN_YZ = sqrt(SQ("y") + mr("+") + SQ("z") + mr("+") + SQ("ε"))
GAP = mr(",   ")

EQ7 = omath(mr("A") + paren(RHO) + mr("=") + frac(E0 + RHO, sqrt(SQ("ρ") + mr("+") + SQ("ε")))
            + GAP + paren(mr("y"), "|", "|") + mr("≤") + mr("w") + mr(",  ")
            + paren(mr("z"), "|", "|") + mr("≤") + mr("w"))
EQ8 = omath(sub(mr("E"), mr("y")) + mr("=") + frac(E0 + mr("y"), DEN_YZ) + GAP
            + sub(mr("E"), mr("z")) + mr("=") + frac(E0 + mr("z"), DEN_YZ))
EQ9 = omath(sub(mr("E"), mr("y")) + mr("=") + mr("−") + frac(E0 + mr("z"), DEN_YZ) + GAP
            + sub(mr("E"), mr("z")) + mr("=") + frac(E0 + mr("y"), DEN_YZ))

RHO_M = mr("ρ")
EQS1 = omath(sup(sub(mr("E"), mr("t")), mr("mask", upright=True)) + paren(mr("y,z")) + mr("=")
             + mr("M") + paren(RHO_M) + sub(mr("E"), mr("t")) + paren(mr("y,z")) + GAP
             + mr("M") + paren(RHO_M) + mr("=") + mr("flc2hs", upright=True)
             + paren(sub(mr("R"), mr("ap", upright=True)) + mr("−") + RHO_M + mr(", ")
                     + sub(mr("d"), mr("ap", upright=True))))
U = frac(mr("u"), mr("d"))
EQS2 = omath(mr("flc2hs", upright=True) + paren(mr("u,d")) + mr("=") + paren(eqarr([
    mr("0,") + mr("        ") + mr("u≤−d"),
    frac(mr("1", True), mr("2", True)) + mr("+") + frac(mr("15", True), mr("16", True)) + U + mr("−")
    + frac(mr("5", True), mr("8", True)) + sup(paren(U), mr("3", True)) + mr("+")
    + frac(mr("3", True), mr("16", True)) + sup(paren(U), mr("5", True)) + mr(",  ") + mr("|u|<d"),
    mr("1,") + mr("        ") + mr("u≥d"),
]), "{", ""))


# ------------------------------------------------------------- docx helpers
def backup(path: Path, stamp: str) -> Path:
    dst = REV / "bak" / f"{path.stem}_before-equations_{stamp}{path.suffix}"
    shutil.copyfile(path, dst)
    return dst


def para_starting(doc, prefix: str) -> Paragraph:
    hits = [p for p in doc.paragraphs if p.text.strip().startswith(prefix)]
    if len(hits) != 1:
        raise RuntimeError(f"{len(hits)} paragraphs start with {prefix!r}")
    return hits[0]


def new_paragraph_after(anchor: Paragraph, style_source: Paragraph) -> Paragraph:
    p = copy.deepcopy(style_source._p)
    for child in list(p):
        if not child.tag.endswith("}pPr"):
            p.remove(child)
    anchor._p.addnext(p)
    return Paragraph(p, anchor._parent)


def add_text(paragraph: Paragraph, text: str, highlight: bool = True, italic: bool | None = None) -> Run:
    run = paragraph.add_run(text)
    if highlight:
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    if italic is not None:
        run.italic = italic
    return run


def equation_paragraph(anchor: Paragraph, eq_source: Paragraph, math_xml: str, number: str) -> Paragraph:
    p = new_paragraph_after(anchor, eq_source)
    p.add_run("\t")
    p._p.append(parse_xml(math_xml))
    p.add_run("\t")
    add_text(p, number)
    return p


def text_paragraph(anchor: Paragraph, style_source: Paragraph, text: str) -> Paragraph:
    p = new_paragraph_after(anchor, style_source)
    add_text(p, text)
    return p


def replace_in_runs(paragraph: Paragraph, old: str, new: str, highlight: bool = True) -> bool:
    for run in paragraph.runs:
        if old in run.text:
            before, after = run.text.split(old, 1)
            run.text = before
            mid_r = copy.deepcopy(run._r)
            run._r.addnext(mid_r)
            mid = Run(mid_r, run._parent)
            mid.text = new
            if highlight:
                mid.font.highlight_color = WD_COLOR_INDEX.YELLOW
            if after:
                tail_r = copy.deepcopy(run._r)
                mid_r.addnext(tail_r)
                Run(tail_r, run._parent).text = after
            return True
    return False


def replace_everywhere(doc, old: str, new: str) -> int:
    """Replace text inside single runs of all paragraphs and table cells."""
    n = 0
    paras = list(doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                paras.extend(cell.paragraphs)
    for p in paras:
        while old in p.text and replace_in_runs(p, old, new):
            n += 1
    return n


# ------------------------------------------------------------------- manuscript
def edit_manuscript() -> list[str]:
    doc = Document(MS)
    log = []
    p41 = para_starting(doc, "Here A(r) denotes the transverse amplitude")
    old = [r for r in p41.runs if r.text.startswith(" In this work, A(r)")]
    assert len(old) == 1, "earlier inserted sentence not found"
    old[0]._r.getparent().remove(old[0]._r)
    add_text(p41, " In the present models, this singularity is removed by using the regularised "
                  "constant-amplitude profile")
    log.append("Section 2.1: replaced inline A(r) sentence by Equations (7)–(9) and text")

    eq_src = next(p for p in doc.paragraphs if p.style.name == "MTDisplayEquation")
    no_indent = next(p for p in doc.paragraphs if p.style.name == "MDPI_3.2_text_no_indent")
    e7 = equation_paragraph(p41, eq_src, EQ7, "(7)")
    t1 = text_paragraph(e7, no_indent,
        "where ε = 200 nm is the regularisation width (denoted epsRP and epsAP in the radial and "
        "azimuthal COMSOL models, respectively) and w is the half-width of the square input boundary "
        "(w = 2 µm, i.e., a 4 × 4 µm window, for the 2 µm sphere). The incident field is zero outside "
        "this window, and the linearly polarised field of Equation (1) is prescribed over the same window. "
        "Substituting Equation (7) into Equations (2) and (5) gives the singularity-free transverse "
        "components entered at the input boundary in COMSOL; for radial polarisation,")
    e8 = equation_paragraph(t1, eq_src, EQ8, "(8)")
    t2 = text_paragraph(e8, no_indent, "and for azimuthal polarisation,")
    e9 = equation_paragraph(t2, eq_src, EQ9, "(9)")
    text_paragraph(e9, no_indent,
        "with Eₓ = 0 in both cases. Both fields vanish on the axis and approach the uniform amplitude E₀ "
        "for ρ ≫ ε. This idealised, regularised constant-amplitude field isolates the effect of the "
        "polarisation state from that of a finite beam waist. Independent generalised Lorenz–Mie "
        "calculations confirm that the dark-core and focal-spot widths behind the sphere change by less "
        "than 2% when ε is varied from 1 to 400 nm, although the incident core width (≈2ε) changes "
        "400-fold (Supplementary Section S2, Figures S1 and S2, Table S2). Because the square window has "
        "fourfold rather than continuous rotational symmetry, the Supplementary Materials (Section S3, "
        "Figures S3 and S4, Table S3) also provide results for a rotationally symmetric reference in "
        "which the same field is smoothly apodised by a circular mask. These show that the square window "
        "imprints a weak fourfold modulation on the field behind the sphere but leaves the reported "
        "dark-core widths essentially unchanged.")

    bc = para_starting(doc, "Boundary conditions:")
    assert replace_in_runs(bc, "Equations (1)–(6)", "Equations (1)–(9)")
    log.append("Boundary conditions: Equations (1)–(6) → (1)–(9)")
    doc.save(MS)
    return log


# ------------------------------------------------------------------ supplement
def edit_supplement() -> list[str]:
    doc = Document(SUPP)
    log = []
    pairs = [
        ("A(r) ê_r for radial or A(r) ê_φ for azimuthal polarisation",
         "A(ρ) ρ̂ for radial or A(ρ) φ̂ for azimuthal polarisation (main-text Equations (2), (5) and "
         "(7)–(9))"),
        ("ê_r and ê_φ", "ρ̂ and φ̂"),
        ("A(r) = E₀ r/(r² + ε²)^1/2 removes", "A(ρ) = E₀ρ/(ρ² + ε²)^1/2 (main-text Equation (7)) removes"),
        ("M(r) = flc2hs(R_ap − r, d_ap), with", "M(ρ) of Equation (S1), with"),
        ("A(r) = E₀ r/(r² + ε²)^1/2 × M(r), E₀ = 1",
         "A(ρ) = E₀ρ/(ρ² + ε²)^1/2, E₀ = 1 (main-text Equation (7)); masked case M(ρ)A(ρ)"),
        ("Radial (ê_r) or azimuthal (ê_φ)", "Radial (ρ̂) or azimuthal (φ̂)"),
        ("M(r) = flc2hs(R_ap − r, d_ap), R_ap", "M(ρ) = flc2hs(R_ap − ρ, d_ap), Equations (S1)–(S2), R_ap"),
        ("flc2hs is the COMSOL smoothed Heaviside step with a continuous second derivative.",
         "flc2hs is the COMSOL smoothed Heaviside step with a continuous second derivative "
         "(Equation (S2))."),
    ]
    for old, new in pairs:
        n = replace_everywhere(doc, old, new)
        log.append(f"{n}× {old[:45]}…")
        if n == 0:
            print("WARNING: not found:", old)

    heading = para_starting(doc, "S3. Square Input Window versus Circular Mask")
    body = para_starting(doc, "In the COMSOL model, the radial and azimuthal fields are prescribed")
    eq_src = body  # plain body paragraph style; equations are centred with tabs below
    t0 = text_paragraph(heading, body,
        "Circularly masked incident field. To obtain a rotationally symmetric reference, the square-window "
        "field of main-text Equations (8) and (9) is multiplied by a smooth circular mask M(ρ):")
    e1 = new_paragraph_after(t0, body)
    e1.alignment = 1  # centre
    e1._p.append(parse_xml(EQS1))
    add_text(e1, "      (S1)")
    t1 = text_paragraph(e1, body,
        "where ρ = (y² + z²)^1/2 and flc2hs is the smoothed Heaviside step of COMSOL Multiphysics, which "
        "has a continuous second derivative:")
    e2 = new_paragraph_after(t1, body)
    e2.alignment = 1
    e2._p.append(parse_xml(EQS2))
    add_text(e2, "      (S2)")
    text_paragraph(e2, body,
        "With R_ap = 2.5 µm and d_ap = 1.0 µm, the field is unmodified (M = 1) for ρ ≤ 1.5 µm and vanishes "
        "for ρ ≥ 3.5 µm, so the transverse half-width of the computational domain must exceed "
        "R_ap + d_ap = 3.5 µm. In COMSOL, the mask is implemented by multiplying both transverse "
        "components of Equations (8) and (9) by flc2hs(Rap − rp, dap), with "
        "rp = sqrt((y − y0)^2 + (z − z0)^2).")
    log.append("S3: masked-field Equations (S1)–(S2) with implementation note")
    doc.save(SUPP)
    return log


def edit_reply() -> list[str]:
    doc = Document(REPLY)
    n = replace_everywhere(doc, "E_t = E₀ r/(r² + ε²)^1/2 ê_r (or ê_φ) with ε = 200 nm",
                           "E_t = E₀ρ/(ρ² + ε²)^1/2 ρ̂ (or φ̂) with ε = 200 nm (new Equations (7)–(9))")
    n += replace_everywhere(doc, "Section 2.1 (explicit amplitude A(r),",
                            "Section 2.1 (new Equations (7)–(9): explicit amplitude A(ρ),")
    doc.save(REPLY)
    return [f"reply: {n} notation/citation updates"]


def main() -> None:
    import sys
    steps = sys.argv[1:] or ["manuscript", "supplement", "reply"]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    files = {"manuscript": (MS, edit_manuscript), "supplement": (SUPP, edit_supplement),
             "reply": (REPLY, edit_reply)}
    for step in steps:
        path, fn = files[step]
        print("backup:", backup(path, stamp).name)
        for line in fn():
            print("  -", line)


if __name__ == "__main__":
    main()
