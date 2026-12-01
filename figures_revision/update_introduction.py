#!/usr/bin/env python3
"""Revise the Introduction (literature positioning, square-aperture motivation)
and write a response document for the reviewer comments it addresses.

* Existing EndNote citation fields are preserved; only plain-text runs between
  them are replaced.  New citations are EndNote temporary citations
  {Author, Year}; their records are written to an .ris file for import.
* All new text is highlighted yellow; backups go to Revision/bak/.
"""

from __future__ import annotations

import copy
import json
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from docx.text.run import Run

REV = Path("/Volumes/home/BU_OneDrive/Desktop2/LLM_Paper/Revision")
MS = REV / "photonics-4694177_b_R3p7.docx"
R3P7 = REV / "photonics-4694177_Response_Reviewer3_Point7.docx"
OUT_RESP = REV / "photonics-4694177_Response_to_Reviewers_Intro_and_R3.docx"
OUT_RIS = REV / "photonics-4694177_new_references_for_EndNote.ris"
REFS = json.loads(Path("/tmp/refs_verified.json").read_text())
AUTHOR, INITIALS = "Revision assistant", "RA"

# ----------------------------------------------------------------- new text
P1_NEW = (
    "Photonic nanojets (PNJs), the narrow, high-intensity beams that emerge from the shadow side of "
    "illuminated dielectric microspheres, were identified two decades ago {Chen, 2004} and underpin "
    "microsphere-assisted super-resolution imaging, sensing and nanofabrication {Heifetz, 2009; Wang, 2011; "
    "Darafsheh, 2021}. Their width, peak intensity and working distance depend on the particle size, the "
    "refractive-index contrast and the wavelength, and also on the amplitude, phase and polarisation "
    "structure of the illumination {Luk'yanchuk, 2017; Darafsheh, 2021}.")

PARA_A = (
    "Cylindrical-vector beams are of particular interest because their polarisation shares the rotational "
    "symmetry of a spherical scatterer. Under tight focusing, a radially polarised beam develops a strong "
    "longitudinal electric-field component, i.e., a component parallel to the propagation axis, which forms a "
    "compact bright spot on the axis, whereas an azimuthally polarised beam remains transverse and retains an "
    "on-axis intensity null {Youngworth, 2000; Dorn, 2003; Zhan, 2009}. The same distinction appears when a "
    "dielectric microsphere acts as the focusing element. Radially polarised illumination yields a compact "
    "PNJ that can be narrowed further with higher-order radially polarised beams {Xing, 2021}, whereas "
    "azimuthally polarised illumination yields a hollow, doughnut-shaped PNJ {Liu, 2011; Chen, 2020}. Kim et "
    "al. measured photonic nanojets in amplitude and phase with a high-resolution interference microscope and "
    "showed that the wavelength, the amplitude distribution and polarisation of the illumination, and breaks "
    "in the axial symmetry of the structure or the illumination can all be used to engineer the nanojet "
    "{Kim, 2011}. Chen et al. likewise showed numerically that the polarisation and amplitude profile of the "
    "illuminating beam strongly modulate the shape, size and location of the PNJ {Chen, 2020}. The formation "
    "of a subwavelength central dark region behind a microsphere under azimuthally polarised illumination is "
    "therefore established, and it is not claimed here as a new phenomenon.")

PARA_B = (
    "Two aspects have, however, received comparatively little attention. First, quantitative comparisons of "
    "how the central low-intensity region evolves with propagation distance under radial and azimuthal "
    "illumination, particularly for wavelength-scale microspheres immersed in water, remain limited. Second, "
    "the illumination in practical experiments is spatially truncated. This work is motivated by our "
    "experimental research on microsphere-assisted super-resolution imaging {Wang, 2011}, in which the "
    "structured beam is shaped by a square aperture (a square apodiser) that defines the illuminated region. "
    "Such truncation replaces the continuous rotational symmetry of a cylindrical-vector beam by fourfold "
    "symmetry. Although symmetry breaking has been recognised as a means of engineering PNJs {Kim, 2011}, the "
    "effect of a square aperture on radially and azimuthally polarised illumination of wavelength-scale "
    "microspheres, on both the dark core and the symmetry of the focused field, has, to the best of our "
    "knowledge, not been reported. We therefore model an idealised, regularised constant-amplitude radially or "
    "azimuthally polarised field truncated by a square window, and we examine the axial evolution of the near "
    "field behind 1–3 µm microspheres in water, distinguishing deep azimuthal dark cores from the shallow "
    "minima that develop under radial illumination. Independent generalised Lorenz–Mie calculations "
    "{Gouesbet, 2017} for the same square window, and for a smoothly apodised circular reference, are used to "
    "verify the results and to separate the effect of the aperture from that of the microsphere "
    "(Supplementary Materials).")

P2_RUN1 = ("Although the extension of electromagnetic models from two to three dimensions is well documented in "
           "textbooks and software manuals ")
P2_RUN7 = (
    ", implementing structured incident fields, appropriate boundary conditions and independent verification "
    "in a full three-dimensional finite-element model remains a practical barrier for learners with limited "
    "modelling experience. The second, methodological contribution of this work is therefore an exploratory "
    "single-learner case study of how a large language model (LLM) can support the progression from a "
    "two-dimensional baseline to three-dimensional structured-light simulations. The scientific findings on "
    "microsphere scattering and the LLM-assisted workflow are presented and evaluated separately, and the "
    "educational observations are not intended as evidence of general effectiveness.")

P13_RUN1 = ("Polarisation plays a crucial role in determining the near-field intensity distribution around "
            "microspheres. For a sphere, the scattered field for any incident polarisation can be predicted "
            "with Lorenz–Mie theory {Mie, 1908}")
P13_RUN7 = (" and its generalisations to shaped beams {Gouesbet, 1988; Gouesbet, 2017}. The near fields "
            "nevertheless differ qualitatively: radially and azimuthally polarised beams produce focal "
            "structures, such as a longitudinal on-axis focus or an on-axis null, that linear polarisation "
            "does not")
P13_RUN22 = (
    ". Generalised Lorenz–Mie theories are the most efficient route for an isolated sphere, and they are used "
    "here as an independent check. We nevertheless use a full-wave finite-element model as the primary tool, "
    "because the experimental configurations that motivate this work, including microspheres on substrates or "
    "in thin films under truncated illumination, ultimately require general geometries, and because the case "
    "study concerns learning to construct and verify such models. This requires careful consideration of "
    "electromagnetic theory, numerical stability and computational efficiency")

C_ENDNOTE = ("New citations are EndNote temporary citations {Author, Year}. Import "
             "photonics-4694177_new_references_for_EndNote.ris into the EndNote library (all records verified "
             "against Crossref), then run 'Update Citations and Bibliography' to number and format them. Records "
             "already in the library (Heifetz 2009, Dorn 2003, Zhan 2009, Liu 2011) are not in the .ris file.")
C_KIM = ("The deep-research report states that Kim et al. reported a central dark region of ≈200 nm FWHM at "
         "642 nm for a 10 µm sphere. I could not access the full text to confirm this, so the number is not "
         "included. If confirmed, consider adding it here or in the Discussion, normalised to wavelength "
         "(≈0.31 λ₀) and noting the different definition and plane.")
C_EXP = ("Please check that this describes your experimental configuration correctly (aperture type, size and "
         "position relative to the microsphere). The novelty statement is deliberately limited 'to the best of "
         "our knowledge'; it is based on the literature in the deep-research report and a Crossref search, not "
         "an exhaustive review.")
C_SUB = "Please check that these examples match the experimental configurations used in your group."


# ------------------------------------------------------------------- helpers
def backup(path: Path, stamp: str) -> None:
    shutil.copyfile(path, REV / "bak" / f"{path.stem}_before-intro_{stamp}{path.suffix}")


def set_child_run_text(paragraph: Paragraph, index: int, expected_start: str, text: str) -> Run:
    child = list(paragraph._p)[index]
    assert child.tag == qn("w:r"), f"child {index} is not a run"
    run = Run(child, paragraph)
    assert run.text.startswith(expected_start), f"unexpected text in run {index}: {run.text[:60]!r}"
    run.text = text
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return run


def new_paragraph_after(anchor: Paragraph, text: str) -> Paragraph:
    p = copy.deepcopy(anchor._p)
    for child in list(p):
        if not child.tag.endswith("}pPr"):
            p.remove(child)
    anchor._p.addnext(p)
    para = Paragraph(p, anchor._parent)
    run = para.add_run(text)
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return para


def para_starting(doc, prefix: str) -> Paragraph:
    hits = [p for p in doc.paragraphs if p.text.strip().startswith(prefix)]
    assert len(hits) == 1, f"{len(hits)} paragraphs start with {prefix!r}"
    return hits[0]


# ---------------------------------------------------------------- manuscript
def edit_manuscript() -> list[str]:
    doc = Document(MS)
    log = []
    p10 = para_starting(doc, "Polarization-dependent light scattering by micro- and nano-particles")
    r = set_child_run_text(p10, 13, "While previous studies have reported", P1_NEW)
    doc.add_comment(r, text=C_ENDNOTE, author=AUTHOR, initials=INITIALS)
    pa = new_paragraph_after(p10, PARA_A)
    doc.add_comment(pa.runs[0], text=C_KIM, author=AUTHOR, initials=INITIALS)
    pb = new_paragraph_after(pa, PARA_B)
    doc.add_comment(pb.runs[0], text=C_EXP, author=AUTHOR, initials=INITIALS)
    log += ["Intro ¶1: replaced over-broad novelty claim by PNJ background (pioneering refs)",
            "Intro new ¶A: cylindrical-vector physics, microsphere literature, 'longitudinal' defined",
            "Intro new ¶B: narrowed novelty, square-aperture experimental motivation, approach + GLMT check"]

    p11 = para_starting(doc, "At the same time, modeling these complex scattering effects")
    set_child_run_text(p11, 1, "At the same time", P2_RUN1)
    set_child_run_text(p11, 7, ". A second novelty", P2_RUN7)
    log.append("Intro ¶2: 2D→3D reframed (R3-3); scientific vs LLM contributions separated (R1-1/R2-1)")

    p13 = para_starting(doc, "Polarization plays a crucial role")
    set_child_run_text(p13, 1, "Polarization plays a crucial role", P13_RUN1)
    set_child_run_text(p13, 7, ", while radially", P13_RUN7)
    r = set_child_run_text(p13, 22, ". However, transitioning", P13_RUN22)
    doc.add_comment(r, text=C_SUB, author=AUTHOR, initials=INITIALS)
    log.append("Section 1.1: Mie/GLMT predictability (R3-2); why COMSOL rather than GLMT (R3-4)")
    doc.save(MS)
    return log


# ---------------------------------------------------------------------- RIS
def write_ris() -> int:
    keys = ["ChenTaflove2004", "Wang2011", "Darafsheh2021", "Lukyanchuk2017", "Youngworth2000", "Xing2021",
            "Chen2020", "Kim2011", "Mie1908", "Gouesbet1988", "GouesbetBook2017"]
    lines = []
    for k in keys:
        r = REFS[k]
        book = r["type"] == "book"
        lines.append("TY  - " + ("BOOK" if book else "JOUR"))
        for a in r["authors"].split("; "):
            lines.append(f"AU  - {a.replace('’', chr(39))}")
        lines.append(f"TI  - {r['title']}")
        if not book:
            lines.append(f"JO  - {r['journal']}")
            if r["volume"]:
                lines.append(f"VL  - {r['volume']}")
            if r["issue"]:
                lines.append(f"IS  - {r['issue']}")
            pages = r["page"] or r["article"]
            if pages:
                sp, *ep = pages.split("-")
                lines.append(f"SP  - {sp}")
                if ep:
                    lines.append(f"EP  - {ep[0]}")
        else:
            lines.append(f"PB  - {r['publisher']}")
            lines.append("CY  - Cham")
            lines.append("ET  - 2")
        lines.append(f"PY  - {r['year']}")
        lines.append(f"DO  - {r['doi']}")
        lines.append("ER  - ")
        lines.append("")
    OUT_RIS.write_text("\n".join(lines), encoding="utf-8")
    return len(keys)


# ----------------------------------------------------------------- response
def read_comment(label_start: str, stop: str) -> str:
    txt = Path("/tmp/rev4.txt").read_text(encoding="utf-8")
    i = txt.index(label_start)
    j = txt.index(stop, i + len(label_start)) if stop else len(txt)
    import re
    return re.sub(r"\s*\d+\.?\s*$", "", " ".join(txt[i:j].split()))


RESPONSES = [
    ("Academic Editor",
     "In addition, references are not considering very earlier pioneering work on these studies.",
     "We thank the editor for this comment. The Introduction has been substantially expanded. It now cites the "
     "pioneering work on which this study builds: Mie's original theory (1908), the generalised Lorenz–Mie "
     "theory for shaped beams (Gouesbet et al., 1988; Gouesbet and Gréhan, 2017), the first report of photonic "
     "nanojets (Chen, Taflove and Backman, 2004), the focusing of cylindrical-vector beams (Youngworth and "
     "Brown, 2000; Dorn et al., 2003) and microsphere-assisted super-resolution imaging (Wang et al., 2011). It "
     "also cites the directly relevant microsphere studies under radially and azimuthally polarised "
     "illumination (Liu et al., 2011; Kim et al., 2011; Chen et al., 2020; Xing et al., 2021) and recent "
     "reviews (Luk'yanchuk et al., 2017; Darafsheh, 2021). The expanded Introduction gives the background, "
     "positions the work against this literature, states the experimental motivation and outlines the "
     "approach. The remaining editorial points (three-dimensional visualisations, polar diagrams and a "
     "separate Discussion section) are addressed elsewhere in the revision.",
     "Introduction, paragraphs 1–3 and Section 1.1; reference list."),
    ("Reviewer 1, Comment (1)", None,
     "We agree. The Introduction now states explicitly that hollow photonic nanojets with a subwavelength "
     "central dark region under azimuthally polarised illumination are established (Liu et al., 2011; Kim et "
     "al., 2011; Chen et al., 2020), and that radially polarised illumination yields a compact longitudinal "
     "focus (Xing et al., 2021). We no longer claim that dark-spot evolution has not been examined. The "
     "contribution is narrowed to (i) a quantitative comparison of how the central low-intensity region "
     "evolves with propagation distance under radial and azimuthal illumination for wavelength-scale "
     "microspheres in water; (ii) the effect of a square aperture, motivated by our experimental "
     "configuration, which replaces the rotational symmetry of the illumination by fourfold symmetry and has, "
     "to the best of our knowledge, not been reported; and (iii) the LLM-assisted workflow, now described "
     "explicitly as an exploratory single-learner case study.",
     "Introduction, paragraphs 1–4."),
    ("Reviewer 2, Comment 1", None,
     "We thank the reviewer. The Introduction now separates the two contributions. The scientific findings "
     "(paragraphs 1–3) are positioned against previous studies of polarisation-dependent photonic nanojets, "
     "and the specific gap addressed (axial evolution of the dark core and the effect of a square aperture) is "
     "stated. The methodological contribution (paragraph 4) is described as an exploratory single-learner "
     "case study of LLM-assisted modelling, and we state that the two are presented and evaluated separately.",
     "Introduction, paragraphs 1–4."),
    ("Reviewer 3, Comment 1", None,
     "We thank the reviewer and agree that the original literature review was insufficient. The Introduction "
     "now reviews the scattering of polarised and shaped beams by spheres, from Lorenz–Mie theory and its "
     "generalisations to the photonic-nanojet literature for radially and azimuthally polarised illumination "
     "(Liu et al., 2011; Kim et al., 2011; Chen et al., 2020; Xing et al., 2021). It also positions the present "
     "work against these studies.",
     "Introduction, paragraphs 1–3 and Section 1.1; reference list."),
    ("Reviewer 3, Comment 2", None,
     "We agree that the original sentence was logically incorrect: for a sphere, the scattered field for any "
     "polarisation can be predicted with Lorenz–Mie theory and its generalisations. The sentence now reads: "
     "\"For a sphere, the scattered field for any incident polarisation can be predicted with Lorenz–Mie theory "
     "and its generalisations to shaped beams. The near fields nevertheless differ qualitatively: radially and "
     "azimuthally polarised beams produce focal structures, such as a longitudinal on-axis focus or an on-axis "
     "null, that linear polarisation does not.\"",
     "Section 1.1, first paragraph."),
    ("Reviewer 3, Comment 3", None,
     "We agree that the transition from 2D to 3D models is well documented. The Introduction now acknowledges "
     "this and limits the claim to the practical difficulty, for a learner with limited modelling experience, "
     "of implementing structured incident fields, appropriate boundary conditions and independent "
     "verification in a full 3D finite-element model. This difficulty is the subject of the exploratory case "
     "study.",
     "Introduction, paragraph 4."),
    ("Reviewer 3, Comment 4", None,
     "We agree that generalised Lorenz–Mie theories (GLMTs) are the most efficient route for an isolated "
     "sphere. We have therefore implemented a GLMT and use it as an independent check of the radial and "
     "azimuthal results (Supplementary Materials, Sections S1–S3). The finite-element model remains the primary "
     "tool for two reasons. The experimental configurations that motivate this work, including microspheres on "
     "substrates or in thin films under truncated illumination, ultimately require general geometries. In "
     "addition, the case study concerns learning to construct and verify such general full-wave models. This "
     "justification is now stated in Section 1.1.",
     "Section 1.1; Supplementary Materials, Sections S1–S3."),
    ("Reviewer 3, Comment 6", None,
     "We agree that each plane-wave component of a field in a homogeneous, source-free region is transverse to "
     "its own wavevector. A focused beam, however, is a superposition of plane waves travelling in different "
     "directions, so the total field can have a component parallel to the beam axis. Following the "
     "cylindrical-vector-beam literature (Youngworth and Brown, 2000; Dorn et al., 2003), we use "
     "\"longitudinal\" in this sense, i.e., the electric-field component E_x parallel to the propagation axis "
     "x. This definition is now stated in the Introduction.",
     "Introduction, paragraph 2."),
]


def build_response() -> None:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Palatino Linotype"
    st.font.size = Pt(10)

    def para(text, bold=False, italic=False, size=None):
        p = doc.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        return p

    para("Response to Reviewer Comments: Introduction Revision and Reviewer 3", bold=True, size=12)
    para("Manuscript ID: photonics-4694177")
    para("This document covers the comments addressed by the revised Introduction (Academic Editor; Reviewer 1, "
         "Comment 1; Reviewer 2, Comment 1; Reviewer 3, Comments 1–4 and 6) and Reviewer 3, Comment 7. "
         "Responses to Reviewer 1, Comment 1 and Reviewer 2, Comment 1 update those in the earlier working "
         "response document. All manuscript changes are highlighted in yellow.", italic=True)
    stops = {
        "Reviewer 1, Comment (1)": ("(1) The manuscript needs a clearer", "(2) The conclusions"),
        "Reviewer 2, Comment 1": ("1. The Introduction highlights", "In Section 2.1, Equations"),
        "Reviewer 3, Comment 1": ("1. The literature review in the introduction", "2. In section 1.1"),
        "Reviewer 3, Comment 2": ("2. In section 1.1", "3. The transition"),
        "Reviewer 3, Comment 3": ("3. The transition", "4. It is not clear"),
        "Reviewer 3, Comment 4": ("4. It is not clear", "5. Analysis of some"),
        "Reviewer 3, Comment 6": ("6. The authors use the term", "7. The radially"),
    }
    for head, comment, response, changes in RESPONSES:
        para(head, bold=True, size=11)
        if comment is None:
            a, b = stops[head]
            comment = read_comment(a, b)
        para("Comment: " + comment, italic=True)
        para("Response: " + response)
        para("Changes in manuscript: " + changes)

    para("Reviewer 3, Comment 7", bold=True, size=11)
    old = Document(R3P7)
    started = False
    for p in old.paragraphs:
        t = p.text.strip()
        if t.startswith("Comment 7:"):
            started = True
        if started and t:
            para(t, italic=t.startswith("Comment 7:"))
    doc.save(OUT_RESP)


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup(MS, stamp)
    for line in edit_manuscript():
        print("  -", line)
    print("RIS records:", write_ris())
    build_response()
    print("wrote", OUT_RESP.name, "and", OUT_RIS.name)


if __name__ == "__main__":
    main()
