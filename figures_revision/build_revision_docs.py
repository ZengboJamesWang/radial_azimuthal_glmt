#!/usr/bin/env python3
"""Build the Supplementary Materials, the revised manuscript copy and the
reply to Reviewer 3 point 7.

Run with a Python that has python-docx (e.g. ~/miniconda3/bin/python).
Never overwrites the source manuscript; all inserted manuscript text is
highlighted yellow.
"""

from __future__ import annotations

import copy
import csv
import json
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).resolve().parent
REV = Path("/Volumes/home/BU_OneDrive/Desktop2/LLM_Paper/Revision")
SRC_MS = REV / "photonics-4694177_b.docx"
OUT_MS = REV / "photonics-4694177_b_R3p7.docx"
OUT_SUPP = REV / "photonics-4694177_Supplementary_Materials.docx"
OUT_REPLY = REV / "photonics-4694177_Response_Reviewer3_Point7.docx"
FIG_DIR = REV / "Supplementary_Figures"

TITLE = ("LLM-Assisted Modeling and Simulation of Polarization-Dependent Light Scattering "
         "by Microspheres")
AUTHORS = "Manorajh Arunakiri, Zhen Huang and Zengbo Wang *"

FIGS = {
    "S1": ("Fig_eps_insensitivity_square", "Effect of the regularisation width ε, square input window"),
    "S2": ("Fig_eps_insensitivity", "Effect of the regularisation width ε, circular mask"),
    "S3": ("Fig_S3_square_vs_mask_maps", "Transverse intensity maps, square window versus circular mask"),
    "S4": ("Fig_S4_square_vs_mask_profiles", "Quantitative comparison, square window versus circular mask"),
}
TABLES = {
    "S1": "Parameters of the generalised Lorenz–Mie (GLMT) calculations",
    "S2": "Post-sphere widths versus the regularisation width ε",
    "S3": "Square window versus circular mask (ε = 200 nm)",
}


# --------------------------------------------------------------------------- data
def load_numbers() -> dict:
    def tsv(name: str) -> list[list[str]]:
        with open(HERE / name, newline="", encoding="utf-8") as fh:
            return list(csv.reader(fh, delimiter="\t"))

    m_sq = json.loads((HERE / "data_square" / "eps_metrics.json").read_text())
    s3 = json.loads((HERE / "Fig_S3_square_vs_mask_maps_metrics.json").read_text())
    s4 = json.loads((HERE / "Fig_S4_square_vs_mask_profiles_summary.json").read_text())

    def i_max(metrics, pol, eps, x=1.005):
        rows = metrics[pol][str(eps)]
        return min(rows, key=lambda r: abs(r["x_um"] - x))["I_max"]

    return {
        "tab_square": tsv("Fig_eps_insensitivity_square_table.tsv"),
        "tab_mask": tsv("Fig_eps_insensitivity_table.tsv"),
        "s3": s3,
        "s4": s4,
        "azi_peak_eps1": i_max(m_sq, "azimuthal", 1),
        "azi_peak_eps400": i_max(m_sq, "azimuthal", 400),
    }


def clean_label(lab: str) -> str:
    return (lab.replace("$x=a$", "x = a + 5 nm").replace("$x$", "x").replace("$\\mu$m", "µm")
            .replace("azim.", "Azimuthal").replace("radial spot FWHM", "Radial central-spot FWHM"))


# --------------------------------------------------------------- supplementary
def set_base_style(doc: Document) -> None:
    st = doc.styles["Normal"]
    st.font.name = "Palatino Linotype"
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Palatino Linotype")
    st.font.size = Pt(10)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.line_spacing = 1.15
    for sec in doc.sections:
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin = sec.right_margin = Cm(2.0)
        sec.top_margin = sec.bottom_margin = Cm(2.0)


def heading(doc: Document, text: str, size: float = 11) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)


def para(doc: Document, text: str, italic_terms: tuple[str, ...] = ()) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.add_run(text)


def figure(doc: Document, key: str, caption: str) -> None:
    stem, short = FIGS[key]
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(HERE / f"{stem}.png"), width=Cm(16.5))
    c = doc.add_paragraph()
    c.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = c.add_run(f"Figure {key}. ")
    r.bold = True
    r.font.size = Pt(9)
    r2 = c.add_run(caption)
    r2.font.size = Pt(9)


def table(doc: Document, key: str, rows: list[list[str]], note: str | None = None) -> None:
    c = doc.add_paragraph()
    r = c.add_run(f"Table {key}. ")
    r.bold = True
    r.font.size = Pt(9)
    c.add_run(TABLES[key] + ".").font.size = Pt(9)
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ""
            run = cell.paragraphs[0].add_run(str(val))
            run.font.size = Pt(8.5)
            run.bold = i == 0
            if j > 0:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if note:
        n = doc.add_paragraph()
        n.add_run(note).font.size = Pt(8)


def build_supplement(num: dict) -> None:
    s3, s4 = num["s3"], num["s4"]
    eta = {pol: {k.split("x=")[1]: v["non_axisymmetric_fraction_eta"] * 100
                 for k, v in s3[pol].items() if k.startswith("square")} for pol in s3}
    ringmod = {k.split("x=")[1]: v["brightest_ring_modulation"] * 100
               for k, v in s3["azimuthal"].items() if k.startswith("square")}
    radmod = max(v["brightest_ring_modulation"] for k, v in s3["radial"].items() if k.startswith("square")) * 100
    dw = {pol: {x: s4[pol][f"x={x}"]["difference_percent"] for x in ("1.005", "1.5", "2.0")}
          for pol in ("azimuthal", "radial")}
    pk = {pol: s4[pol]["peak x=1.005"] for pol in ("azimuthal", "radial")}

    doc = Document()
    set_base_style(doc)
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt = t.add_run("Supplementary Materials")
    rt.bold = True
    rt.font.size = Pt(14)
    t2 = doc.add_paragraph()
    t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t2.add_run(TITLE)
    r.bold = True
    r.font.size = Pt(12)
    a = doc.add_paragraph()
    a.alignment = WD_ALIGN_PARAGRAPH.CENTER
    a.add_run(AUTHORS)
    a2 = doc.add_paragraph()
    a2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    a2.add_run("* Correspondence: z.wang@bangor.ac.uk").font.size = Pt(9)

    heading(doc, "Contents")
    para(doc, "Section S1. Independent generalised Lorenz–Mie calculations (Table S1)\n"
              "Section S2. Choice of the regularisation width ε (Figures S1 and S2, Table S2)\n"
              "Section S3. Square input window versus circular mask (Figures S3 and S4, Table S3)\n"
              "References")

    # ---- S1
    heading(doc, "S1. Independent Generalised Lorenz–Mie Calculations")
    para(doc,
         "To verify the influence of the incident-field settings independently of the finite-element "
         "model, we implemented the generalised Lorenz–Mie theory (GLMT) in its angular-spectrum form "
         "[S1,S2]. The transverse field prescribed on the input plane x_in = −2 µm, A(r) ê_r for radial or "
         "A(r) ê_φ for azimuthal polarisation, is decomposed into propagating plane waves (p- and "
         "s-polarised components with polar angles up to 80°). Each plane wave is scattered exactly by "
         "the sphere using Lorenz–Mie theory [S3,S4], and the incident, scattered and internal fields of "
         "all components are summed coherently. Evanescent components of the input field, which decay "
         "within approximately 0.1 µm of the input plane, are not included; they do not reach the sphere, "
         "whose front surface lies 1 µm downstream. The incident field, geometry and material parameters "
         "match the revised COMSOL model (Table S1).")
    para(doc,
         "Numerical convergence. For the square window, the angular spectrum was sampled with "
         "n_θ = n_φ = 48 directions and the window with 64 × 64 Gauss–Legendre points; increasing n_θ or "
         "n_φ to 64, or the window quadrature to 96 × 96 points, changes the intensity by less than 10⁻⁴ "
         "of its maximum, and increasing the maximum polar angle from 80° to 85° changes it by less than "
         "1%. For the circular mask (n_θ = 64, n_φ = 32), "
         "refining to n_θ = 96, n_φ = 48 and 85° changes the azimuthal dark-core widths by ≤0.2% and the "
         "radial central-spot widths by ≤2%. The implementation reproduces three exact symmetry "
         "properties: the on-axis field vanishes identically for azimuthal input; circular apertures give "
         "rotationally symmetric intensity to machine precision; and the square-window intensity has "
         "C4v symmetry to within 2 × 10⁻¹⁵ (relative).")
    para(doc,
         "Measurements. Dark-core widths use the inverted-FWHM definition of the main text "
         "(Section 4.1), taken between the axis and the nearest ring maximum; the radial focal spot is "
         "characterised by its FWHM. The plane at the rear surface of the sphere is evaluated at "
         "x = a + 5 nm. Exactly at x = a the field component normal to the surface, which is the on-axis "
         "field for radial polarisation, is discontinuous by the factor (n_p/n_m)² ≈ 2.04, so a cut plane "
         "placed exactly on the interface is ill-defined. The departure from rotational symmetry is "
         "quantified by the non-axisymmetric fraction η = [∬(I − ⟨I⟩_φ)² dA / ∬I² dA]^1/2, where ⟨I⟩_φ is "
         "the azimuthal average of the intensity I at each radius; η = 0 for a rotationally symmetric "
         "field.")
    table(doc, "S1", [
        ["Quantity", "Value"],
        ["Vacuum wavelength λ₀", "1000 nm"],
        ["Medium index n_m (water)", "1.33 (λ₀/n_m = 752 nm)"],
        ["Sphere index n_p; diameter", "1.90; 2 µm (radius a = 1 µm)"],
        ["Geometry", "Sphere centred at the origin; propagation along +x; transverse plane y–z"],
        ["Input plane", "x_in = −2 µm"],
        ["Incident amplitude", "A(r) = E₀ r/(r² + ε²)^1/2 × M(r), E₀ = 1"],
        ["Polarisation", "Radial (ê_r) or azimuthal (ê_φ)"],
        ["Regularisation width ε", "200 nm (1–400 nm in Section S2)"],
        ["Square window (COMSOL model)", "4 × 4 µm, M = 1 inside, 0 outside (no apodisation)"],
        ["Circular mask (reference)", "M(r) = flc2hs(R_ap − r, d_ap), R_ap = 2.5 µm, d_ap = 1.0 µm"],
        ["Observation planes", "x = a + 5 nm to 2.5 µm"],
    ], note="flc2hs is the COMSOL smoothed Heaviside step with a continuous second derivative.")

    # ---- S2
    heading(doc, "S2. Choice of the Regularisation Width ε")
    para(doc,
         "The polarisation unit vectors ê_r and ê_φ are undefined on the optical axis. The amplitude "
         "A(r) = E₀ r/(r² + ε²)^1/2 removes this singularity, producing a nearly constant amplitude outside "
         "a central core of width ≈2ε. A very small ε (e.g., 1 nm) is not resolved by the finite-element "
         "mesh and is problematic physically: a radially polarised field with a sharp core requires a "
         "strong longitudinal (x-directed) component on the axis to satisfy ∇·E = 0, and its "
         "sub-wavelength structure cannot be carried by propagating waves. In the GLMT model, the on-axis "
         "intensity of this longitudinal component at the input plane is |E_x|²/|E₀|² ≈ 2.6 for ε = 1 nm "
         "and ≈ 1.5 for ε = 200 nm (it vanishes identically for azimuthal input). We therefore use "
         "ε = 200 nm, which is resolved by the mesh.")
    para(doc,
         "Figures S1 and S2 test whether this choice affects the dark-core analysis, for the square window "
         "of the COMSOL model and for a rotationally symmetric circular mask, respectively. Although the "
         "incident core width (2ε) changes 400-fold between ε = 1 and 400 nm, the azimuthal dark-core width "
         "and the radial central-spot width behind the sphere change by at most 1.6% (Table S2). The dark "
         "core behind the sphere is therefore formed by the microsphere and is not inherited from the "
         "incident core. Peak intensities depend more strongly on ε; for example, the azimuthal ring "
         f"maximum at the rear surface decreases from {num['azi_peak_eps1']:.1f} to "
         f"{num['azi_peak_eps400']:.1f} |E₀|² between ε = 1 and 400 nm (square window). Widths, not peak "
         "intensities, are therefore used for comparison.")
    figure(doc, "S1",
           "Effect of the regularisation width ε on the field behind a 2 µm microsphere for the square "
           "input window of the COMSOL model (4 × 4 µm, no apodisation), calculated with GLMT "
           "(n_p = 1.90, n_m = 1.33, λ₀ = 1000 nm, x_in = −2 µm). (a) Prescribed incident intensity along y "
           "(z = 0) at the input plane for ε = 1–400 nm; shading marks the sphere radius. (b) Azimuthal "
           "polarisation: transverse intensity along y at the rear surface (x = a + 5 nm, solid) and at "
           "x = 2.0 µm (dashed). (c) Azimuthal dark-core width (inverted FWHM) versus x. (d) Radial "
           "polarisation: on-axis intensity versus x. (e) Radial central-spot FWHM, shown while the axis "
           "remains an intensity maximum. (f) Widths versus ε compared with the incident core width 2ε; "
           "the dashed line marks the selected ε = 200 nm.")
    figure(doc, "S2",
           "As Figure S1, but with the incident field apodised by the smooth circular mask "
           "M(r) = flc2hs(R_ap − r, d_ap), with R_ap = 2.5 µm and d_ap = 1.0 µm, which removes the square "
           "truncation and restores rotational symmetry. Panel (a) shows the radial profile of the "
           "incident intensity.")
    eps_hdr = ["Quantity"] + num["tab_square"][0][1:-1] + ["Max. change"]
    rows = [eps_hdr]
    for label_, tab in (("Square window", num["tab_square"]), ("Circular mask", num["tab_mask"])):
        rows.append([label_] + [""] * (len(eps_hdr) - 1))
        for r_ in tab[1:]:
            rows.append(["  " + clean_label(r_[0])] + r_[1:-1] + [r_[-1]])
    table(doc, "S2", rows, note="Widths in nm. Maximum change is relative to ε = 200 nm. "
                                 "Incident core width 2ε ranges from 2 to 800 nm.")

    # ---- S3
    heading(doc, "S3. Square Input Window versus Circular Mask")
    para(doc,
         "In the COMSOL model, the radial and azimuthal fields are prescribed over the entire 4 × 4 µm "
         "square input boundary, so the incident beam is truncated by a square window. This window has "
         "fourfold (C4v) rather than continuous rotational symmetry. Because the window is only a few "
         "wavelengths wide and lies close to the sphere (Fresnel number w²/(λ_m L) ≈ 2 for the half-width "
         "w = 2 µm and the distance L ≈ 3 µm from the window to the rear surface), light diffracted at "
         "its edges reaches the focal region and imprints a fourfold modulation on the transverse field "
         "behind the sphere (Figure S3). The non-axisymmetric fraction increases with propagation, from "
         f"η = {eta['azimuthal']['1.005']:.1f}% (azimuthal) and {eta['radial']['1.005']:.1f}% (radial) at "
         f"the rear surface to {eta['azimuthal']['2.000']:.1f}% and {eta['radial']['2.000']:.1f}% at "
         "x = 2.0 µm. The modulation is concentrated in the weaker outer rings. Around the brightest "
         f"azimuthal ring the intensity varies by {ringmod['1.005']:.1f}% at the rear surface and "
         f"{ringmod['2.000']:.1f}% at x = 2.0 µm, and the radial central spot varies by less than "
         f"{max(radmod, 0.1):.1f}%. With the circular mask, the field is rotationally symmetric (η = 0).")
    para(doc,
         "The square window has little effect on the quantities analysed in the main text (Figure S4, "
         "Table S3). The azimuthal dark-core widths with the square window and the circular mask agree "
         f"within {abs(dw['azimuthal']['1.005']):.1f}%, {abs(dw['azimuthal']['1.5']):.1f}% and "
         f"{abs(dw['azimuthal']['2.0']):.1f}% at x = a, 1.5 µm and 2.0 µm, and the radial central-spot "
         f"widths agree within {abs(dw['radial']['1.005']):.1f}% at the rear surface. Farther downstream, "
         "where light diffracted at the window edges contributes more strongly, the radial spot width "
         f"differs by {abs(dw['radial']['1.5']):.0f}% at x = 1.5 µm. Peak intensities at the rear surface "
         f"differ by about 10–13% ({pk['azimuthal']['square']:.1f} versus {pk['azimuthal']['mask']:.1f} "
         f"|E₀|² for azimuthal and {pk['radial']['square']:.1f} versus {pk['radial']['mask']:.1f} |E₀|² "
         "for radial polarisation). For the circular mask, varying R_ap from 2.0 to 3.0 µm with "
         "d_ap = 1.0 µm changes the azimuthal dark-core width by at most 1% at the rear surface, 2% at "
         "x = 1.5 µm and 7% at x = 2.0 µm. Narrower edges (d_ap = 0.2 µm) give an oscillatory dependence on R_ap "
         "caused by edge diffraction, which motivated the choice d_ap = 1.0 µm.")
    para(doc,
         "The square window therefore (i) accounts for the non-circular features of the transverse maps "
         "in the main text, (ii) leaves the reported near-sphere dark-core widths essentially unchanged, "
         "and (iii) shows that the symmetry of the field focused by the microsphere can be tailored by "
         "the shape of the illuminating aperture.")
    figure(doc, "S3",
           "Transverse intensity behind the 2 µm sphere (ε = 200 nm) for the circular mask (a,f) and the "
           "square window (b–d, g–i) at x = a + 5 nm, 1.5 µm and 2.0 µm; top row, azimuthal; bottom row, "
           "radial polarisation. Each map is normalised to its maximum (value given in units of |E₀|²) and "
           "displayed with a power-law colour scale (exponent 0.5) to reveal the weaker outer rings; η is "
           "the non-axisymmetric fraction. (e,j) Cuts at x = 2.0 µm along 0° (solid) and 45° (dashed) for "
           "the square window, compared with the circular mask.")
    figure(doc, "S4",
           "Quantitative comparison of the square window and the circular mask (ε = 200 nm). "
           "(a,b,d,e) Transverse profiles at the rear surface and at x = 2.0 µm; for the square window, "
           "cuts along 0° (solid) and 45° (dashed). (c) Azimuthal dark-core width and (f) radial "
           "central-spot FWHM versus x, measured along y.")
    rows3 = [["Quantity", "Square window", "Circular mask", "Difference"]]
    for pol, name, unit in (("azimuthal", "Azimuthal dark-core width", "nm"),
                            ("radial", "Radial central-spot FWHM", "nm")):
        for x, xl in (("1.005", "x = a + 5 nm"), ("1.5", "x = 1.5 µm"), ("2.0", "x = 2.0 µm")):
            d = s4[pol][f"x={x}"]
            if d["mask_nm"] != d["mask_nm"]:  # NaN: axis no longer a maximum
                continue
            rows3.append([f"{name}, {xl} ({unit})", f"{d['square_nm']:.0f}", f"{d['mask_nm']:.0f}",
                          f"{d['difference_percent']:+.1f}%"])
    for pol, name in (("azimuthal", "Azimuthal"), ("radial", "Radial")):
        for x, xl in (("1.005", "x = a + 5 nm"), ("2.000", "x = 2.0 µm")):
            rows3.append([f"{name}, η at {xl}", f"{eta[pol][x]:.1f}%", "0", "—"])
        p_ = s4[pol]["peak x=1.005"]
        rows3.append([f"{name}, peak |E|²/|E₀|² at x = a + 5 nm", f"{p_['square']:.1f}", f"{p_['mask']:.1f}",
                      f"{100 * (p_['square'] - p_['mask']) / p_['mask']:+.0f}%"])
    table(doc, "S3", rows3)

    heading(doc, "References")
    for ref in [
        "S1. Gouesbet, G.; Gréhan, G. Generalized Lorenz–Mie Theories, 2nd ed.; Springer: Cham, "
        "Switzerland, 2017.",
        "S2. Novotny, L.; Hecht, B. Principles of Nano-Optics, 2nd ed.; Cambridge University Press: "
        "Cambridge, UK, 2012.",
        "S3. Bohren, C.F.; Huffman, D.R. Absorption and Scattering of Light by Small Particles; Wiley: "
        "New York, NY, USA, 1983.",
        "S4. Prahl, S. miepython: Mie scattering of a plane wave by a sphere, version 3.3.0. Available "
        "online: https://github.com/scottprahl/miepython.",
    ]:
        p = doc.add_paragraph()
        p.add_run(ref).font.size = Pt(9)
    doc.save(OUT_SUPP)


# ------------------------------------------------------------------ manuscript
def add_highlighted(paragraph, text: str, like_run=None) -> None:
    run = paragraph.add_run(text)
    if like_run is not None and like_run.font.size is not None:
        run.font.size = like_run.font.size
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def find_para(doc: Document, startswith: str):
    hits = [p for p in doc.paragraphs if p.text.strip().startswith(startswith)]
    if len(hits) != 1:
        raise RuntimeError(f"expected one paragraph starting with {startswith!r}, found {len(hits)}")
    return hits[0]


def build_manuscript() -> list[str]:
    shutil.copyfile(SRC_MS, OUT_MS)
    doc = Document(OUT_MS)
    log = []

    p = find_para(doc, "Here A(r) denotes the transverse amplitude")
    add_highlighted(p,
        " In this work, A(r) = E₀r/(r² + ε²)^1/2, where the regularisation width ε = 200 nm removes this "
        "singularity (ε is denoted epsRP and epsAP in the radial and azimuthal COMSOL models, "
        "respectively). This idealised, regularised constant-amplitude field isolates the effect of the "
        "polarisation state from that of a finite beam waist. Independent generalised Lorenz–Mie "
        "calculations confirm that the dark-core and focal-spot widths behind the sphere change by less "
        "than 2% when ε is varied from 1 to 400 nm, although the incident core width changes 400-fold "
        "(Supplementary Section S2, Figures S1 and S2, Table S2).", p.runs[-1] if p.runs else None)
    log.append("Section 2.1: explicit A(r), ε = 200 nm, ε-insensitivity (Figures S1, S2, Table S2)")

    p = find_para(doc, "Boundary conditions:")
    add_highlighted(p,
        " The radial and azimuthal fields were prescribed over the entire square input boundary "
        "(4 × 4 µm for the 2 µm sphere) without apodisation, so the incident beam is truncated by a square "
        "window. Because this window has fourfold rather than continuous rotational symmetry, diffraction "
        "from its edges imprints a weak fourfold modulation on the transverse field behind the sphere. "
        "This effect, and a comparison with a rotationally symmetric circular mask, is analysed in "
        "Supplementary Section S3 (Figures S3 and S4, Table S3).", p.runs[-1] if p.runs else None)
    log.append("Section 3.1, Boundary conditions: square input window and its fourfold symmetry (Section S3)")

    p = find_para(doc, "Three-dimensional finite-element simulations were performed")
    add_highlighted(p,
        " The transverse maps in Figures 5–11 show a weak fourfold modulation inherited from the square "
        "input window (Section 3.1). It is concentrated in the outer rings, whereas the central dark cores "
        "and focal spots remain nearly circular close to the sphere (Supplementary Figures S3 and S4).",
        p.runs[-1] if p.runs else None)
    log.append("Section 4 introduction: origin of the non-circular transverse maps (Figures S3, S4)")

    anchor = find_para(doc, "Generative AI Use:")
    new_p = copy.deepcopy(anchor._p)
    for r in list(new_p):
        if r.tag != qn("w:pPr"):
            new_p.remove(r)
    anchor._p.addprevious(new_p)
    from docx.text.paragraph import Paragraph
    sp = Paragraph(new_p, anchor._parent)
    lead = sp.add_run("Supplementary Materials: ")
    lead.bold = True
    lead.font.highlight_color = WD_COLOR_INDEX.YELLOW
    items = "; ".join([f"Figure {k}: {v[1]}" for k, v in FIGS.items()] +
                      [f"Table {k}: {v}" for k, v in TABLES.items()])
    add_highlighted(sp, "The following supporting information can be downloaded at: "
                        f"www.mdpi.com/xxx/s1, {items}. References [S1–S4] are cited in the "
                        "Supplementary Materials.")
    log.append("Back matter: Supplementary Materials statement listing Figures S1–S4 and Tables S1–S3")
    doc.save(OUT_MS)
    return log


# ---------------------------------------------------------------------- reply
def build_reply(num: dict) -> None:
    s3, s4 = num["s3"], num["s4"]
    eta = {pol: {k.split("x=")[1]: v["non_axisymmetric_fraction_eta"] * 100
                 for k, v in s3[pol].items() if k.startswith("square")} for pol in s3}
    dw = s4["azimuthal"]
    doc = Document()
    set_base_style(doc)
    h = doc.add_paragraph()
    rr = h.add_run("Response to Reviewer 3, Comment 7")
    rr.bold = True
    rr.font.size = Pt(12)
    doc.add_paragraph("Manuscript ID: photonics-4694177")
    q = doc.add_paragraph()
    rq = q.add_run(
        "Comment 7: The radially and azimuthally polarized incident field and the potential (the "
        "scattering sphere) are rotationally symmetric. Therefore, the scattered field should also possess "
        "rotational symmetry, but due to figures 5, 6, 7, 9, 10, and 11, it does not. It seems that the "
        "simulation is incorrect.")
    rq.italic = True
    paras = [
        "Response: We thank the reviewer for this careful observation. We agree with the principle: a "
        "rotationally symmetric incident field and scatterer must produce a rotationally symmetric "
        "scattered field. In our model, however, the incident field is not fully rotationally symmetric. "
        "It is an idealised, regularised constant-amplitude radially (or azimuthally) polarised field, "
        "E_t = E₀ r/(r² + ε²)^1/2 ê_r (or ê_φ) with ε = 200 nm, prescribed over the entire 4 × 4 µm square "
        "input boundary of the computational domain. The incident beam is therefore truncated by a square "
        "window, which has fourfold (C4v) rather than continuous rotational symmetry. Because this window "
        "is only a few wavelengths wide and lies close to the sphere, diffraction from its edges imprints "
        "a fourfold modulation on the field focused by the microsphere. The non-circular features in "
        "Figures 5–11 are therefore a consequence of the square input window, not of an error in the "
        "simulation. This also explains why our y- and z-cut profiles coincide: the square window is "
        "identical along y and z, so only a diagonal cut reveals the modulation.",
        "To confirm this independently of COMSOL, we implemented the generalised Lorenz–Mie theory in "
        "its angular-spectrum form and computed the field behind a 2 µm sphere for the same incident "
        "field (new Supplementary Section S3). With the square window, GLMT reproduces the fourfold "
        "pattern (Supplementary Figure S3b–d, g–i), whereas a smooth circular mask yields a rotationally "
        "symmetric field (Figure S3a,f). The non-axisymmetric fraction of the intensity increases from "
        f"{eta['azimuthal']['1.005']:.1f}% (azimuthal) and {eta['radial']['1.005']:.1f}% (radial) at the "
        f"rear surface to {eta['azimuthal']['2.000']:.1f}% and {eta['radial']['2.000']:.1f}% at x = 2.0 µm, "
        "and is concentrated in the weaker outer rings. The quantities analysed in the manuscript are "
        "only weakly affected: the azimuthal dark-core widths obtained with the square window and the "
        f"circular mask agree within {abs(dw['x=1.005']['difference_percent']):.1f}%, "
        f"{abs(dw['x=1.5']['difference_percent']):.1f}% and {abs(dw['x=2.0']['difference_percent']):.1f}% "
        "at x = a, 1.5 µm and 2.0 µm (Supplementary Figure S4 and Table S3). We further show that the "
        "dark-core and focal-spot widths are insensitive to the regularisation width ε (changes below 2% "
        "for ε = 1–400 nm), for both the square window and the circular mask (Supplementary Figures S1 "
        "and S2, Table S2).",
        "Rather than removing the square window, we retain it in the COMSOL model and now state it "
        "explicitly as part of the incident-field definition. The analysis shows that the shape of the "
        "illuminating aperture provides a simple means of converting a rotationally symmetric focused "
        "field into a fourfold-symmetric one, which may be useful for tailoring structured near fields.",
        "Changes in manuscript: Section 2.1 (explicit amplitude A(r), regularisation width ε and its "
        "verification); Section 3.1, Boundary conditions (square input window and its fourfold "
        "symmetry); introduction of Section 4 (origin of the non-circular transverse maps); new "
        "Supplementary Materials statement; new Supplementary Materials, Sections S1–S3, Figures S1–S4 "
        "and Tables S1–S3. All changes are highlighted in yellow.",
    ]
    for t in paras:
        p = doc.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.add_run(t)
    doc.save(OUT_REPLY)


def export_figures() -> None:
    FIG_DIR.mkdir(exist_ok=True)
    for key, (stem, _) in FIGS.items():
        for ext in ("pdf", "tiff", "png"):
            shutil.copyfile(HERE / f"{stem}.{ext}", FIG_DIR / f"Figure_{key}.{ext}")


def main() -> None:
    num = load_numbers()
    export_figures()
    build_supplement(num)
    log = build_manuscript()
    build_reply(num)
    print("wrote", OUT_SUPP.name, OUT_MS.name, OUT_REPLY.name, "and", FIG_DIR.name)
    print("\n".join("  - " + x for x in log))


if __name__ == "__main__":
    main()
