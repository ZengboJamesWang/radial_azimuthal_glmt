#!/usr/bin/env python3
"""Targeted in-place edits of the user's current manuscript (keeps their edits).

* n_p 1.59 -> 1.90 (Model parameters), add m = n_p/n_m; Figure 3 caption 1.9 -> 1.90
* COMSOL conditions: input-plane position; rear-surface evaluation plane
* Word comments on every result passage that still reflects the n_p = 1.59 runs
A backup is written to bak/ before editing.  Inserted text is highlighted yellow.
"""

from __future__ import annotations

import copy
import shutil
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_COLOR_INDEX

REV = Path("/Volumes/home/BU_OneDrive/Desktop2/LLM_Paper/Revision")
MS = REV / "photonics-4694177_b_R3p7.docx"
AUTHOR, INITIALS = "GLMT check", "GC"

RERUN = ("Result obtained with nₚ = 1.59 (and the earlier ε). Update after the COMSOL re-run with "
         "nₚ = 1.90 and ε = 200 nm.")
RADIAL = (" GLMT prediction for the 2 µm sphere (nₚ = 1.90, square window): the radial field forms an "
          "on-axis focus at the rear surface (|E|²/|E₀|² ≈ 77, FWHM ≈ 261 nm) that widens to ≈511 nm at "
          "x = 1.5 µm; there is no central dark core near the sphere, and downstream minima are shallow "
          "and depend on the input window. The radial dark-core discussion will probably need revision.")
AZIMUTHAL = (" GLMT prediction for the 2 µm sphere (nₚ = 1.90, square window): dark-core width ≈196 nm at "
             "the rear surface (x = a + 5 nm), ≈294 nm at x = 1.5 µm and ≈360 nm at x = 2.0 µm, with an "
             "exact on-axis null.")
HEADLINE = (" The 200 nm (λ₀/5) value is the 3 µm sphere at nₚ = 1.59. GLMT gives ≈196 nm at the rear "
            "surface of the 2 µm sphere at nₚ = 1.90; re-check the headline after the re-run.")


def highlight(run) -> None:
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def insert_run_after(run, text: str):
    """New run after `run`, copying its formatting."""
    new_r = copy.deepcopy(run._r)
    for child in list(new_r):
        if child.tag.endswith("}t") or child.tag.endswith("}tab") or child.tag.endswith("}br"):
            new_r.remove(child)
    run._r.addnext(new_r)
    from docx.text.run import Run
    new = Run(new_r, run._parent)
    new.text = text
    return new


def replace_in_run(paragraph, old: str, new: str) -> bool:
    """Replace `old` inside a single run, isolating and highlighting the new text."""
    for run in paragraph.runs:
        if old in run.text:
            before, after = run.text.split(old, 1)
            run.text = before
            mid = insert_run_after(run, new)
            highlight(mid)
            if after:
                insert_run_after(mid, after).font.highlight_color = run.font.highlight_color
            return True
    return False


def append_highlighted(paragraph, text: str) -> None:
    run = insert_run_after(paragraph.runs[-1], text)
    highlight(run)


def para_starting(doc, prefix: str):
    hits = [p for p in doc.paragraphs if p.text.strip().startswith(prefix)]
    if len(hits) != 1:
        raise RuntimeError(f"{len(hits)} paragraphs start with {prefix!r}")
    return hits[0]


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = REV / "bak" / f"photonics-4694177_b_R3p7_before-np190_{stamp}.docx"
    shutil.copyfile(MS, backup)
    doc = Document(MS)
    log: list[str] = []

    # 1. n_p = 1.59 -> 1.90 (text is split over runs '...= 1.' | '5' | '9 were ...')
    p = para_starting(doc, "Model parameters:")
    if "nₚ = 1.59" not in p.text:
        sys.exit("Model parameters paragraph no longer contains 'nₚ = 1.59' - aborting")
    runs = p.runs
    k = next(i for i, r in enumerate(runs) if r.text.endswith("nₚ = 1."))
    assert runs[k + 1].text == "5" and runs[k + 2].text.startswith("9")
    runs[k + 1].text = "90"
    highlight(runs[k + 1])
    runs[k + 2].text = runs[k + 2].text[1:]
    ok = replace_in_run(p, "(nₘ = 1.33)", "(nₘ = 1.33; relative refractive index m = nₚ/nₘ ≈ 1.43)")
    assert ok and "nₚ = 1.90" in p.text
    log.append("Model parameters: nₚ = 1.59 → 1.90; added m = nₚ/nₘ ≈ 1.43")

    p = para_starting(doc, "Figure 3. Comparison of analytical Mie theory")
    assert replace_in_run(p, "nₚ = 1.9,", "nₚ = 1.90,")
    log.append("Figure 3 caption: nₚ = 1.9 → 1.90 (consistency)")

    # 2. COMSOL modelling conditions
    p = para_starting(doc, "Boundary conditions:")
    append_highlighted(p, " For the 2 µm sphere, the input boundary is located at x_in = −2 µm, 1 µm in front "
                          "of the sphere surface, and the radial and azimuthal fields use ε = 200 nm "
                          "(Section 2.1).")
    log.append("Boundary conditions: input-plane position x_in = −2 µm and ε = 200 nm")

    p = para_starting(doc, "For annular intensity distributions")
    append_highlighted(p, " Planes at the rear surface of the sphere were evaluated 5 nm outside the "
                          "surface (x = a + 5 nm), because the electric-field component normal to the "
                          "surface is discontinuous across the interface by the factor (nₚ/nₘ)² ≈ 2.04.")
    log.append("Section 4.1: rear-surface evaluation plane x = a + 5 nm")

    # 3. Comments on result passages that depend on the re-run
    def comment(prefix: str, text: str) -> None:
        q = para_starting(doc, prefix)
        doc.add_comment(q.runs[0], text=text, author=AUTHOR, initials=INITIALS)
        log.append(f"comment: {prefix[:55]}…")

    comment("This paper investigates the potential", RERUN + HEADLINE)
    comment("Figures 5–7 compare the response", RERUN + RADIAL)
    comment("For the 1 and 2 µm spheres, a central dip", RERUN + RADIAL)
    comment("The 3 µm sphere also develops a central minimum", RERUN)
    comment("Azimuthally polarised illumination produces annular", RERUN + AZIMUTHAL)
    comment("Both the annular spot and its central core", RERUN + AZIMUTHAL)
    comment("The peak-intensity evolution distinguishes", RERUN)
    comment("The 3 µm sphere also produces a double-ring", RERUN)
    comment("The measured central-dip widths are summarised", RERUN + RADIAL)
    comment("Azimuthal polarisation yields clearer annular", RERUN + AZIMUTHAL + HEADLINE)
    comment("Table 1. Reported central-dip", RERUN + " Also re-check the observation planes in the "
            "captions of Figures 5–11, which may shift with the new focal positions.")
    comment("The simulations also reveal distinct", RERUN + HEADLINE)
    comment("Mesh:", "Reviewers 1 and 2 ask for mesh details. Please state the maximum element size (in the "
            "sphere and the medium), the domain size and the sphere-to-boundary distance, and add a brief "
            "mesh-convergence check for one representative case.")

    doc.save(MS)
    print("backup:", backup.name)
    print("\n".join("  - " + x for x in log))


if __name__ == "__main__":
    main()
