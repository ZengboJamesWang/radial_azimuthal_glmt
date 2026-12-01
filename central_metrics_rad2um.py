#!/usr/bin/env python3
"""Peak value and central-feature width: COMSOL vs GLMT (radial, 2 um sphere).

Reads the saved points CSV from compare_comsol_rad2um.py.
Central feature at y = 0:
  * dark centre (I(0) < 0.5 * max within |y|<=0.05): inverted FWHM,
    threshold I0 + (Ipk - I0)/2, width between the inner crossings.
  * bright centre: ordinary FWHM at 0.5 * Ipk around the central maximum.
Flanking peaks are searched within |y| <= 0.9 um.
"""
import sys
from pathlib import Path
import numpy as np

def local_maxima(y, i):
    idx = np.where((i[1:-1] > i[:-2]) & (i[1:-1] >= i[2:]))[0] + 1
    return idx

def crossings(y, i, thr, k0, direction):
    """First crossing of thr walking from index k0 in direction (-1 or +1)."""
    k = k0
    while 0 <= k + direction < len(y):
        a, b = i[k], i[k + direction]
        if (a - thr) * (b - thr) <= 0 and a != b:
            return y[k] + (thr - a) * (y[k + direction] - y[k]) / (b - a)
        k += direction
    return np.nan

def central_metrics(y, i):
    peak_val = float(np.max(i))
    peak_y = float(y[np.argmax(i)])
    c = int(np.argmin(np.abs(y)))
    i0 = i[c]
    w = np.abs(y) <= 0.9
    maxima = local_maxima(y, i)
    maxima = maxima[np.abs(y[maxima]) <= 0.9]
    left = maxima[y[maxima] < 0]
    right = maxima[y[maxima] > 0]
    near = np.abs(y) <= 0.05
    if len(left) and len(right) and i0 < 0.5 * np.max(i[near]):
        lpk, rpk = left[-1], right[0]           # nearest flanking maxima (dip between them)
        ipk = 0.5 * (i[lpk] + i[rpk])
        if True:
            thr = i0 + 0.5 * (ipk - i0)
            wl = crossings(y, i, thr, c, -1)
            wr = crossings(y, i, thr, c, +1)
            return dict(peak=peak_val, peak_y=peak_y, centre="dark",
                        width_nm=1e3 * (wr - wl), centre_value=float(i0))
    # bright centre: local maximum at/near 0
    cm = maxima[np.argmin(np.abs(y[maxima]))] if len(maxima) else c
    ipk = i[cm]
    thr = 0.5 * ipk
    wl = crossings(y, i, thr, cm, -1)
    wr = crossings(y, i, thr, cm, +1)
    return dict(peak=peak_val, peak_y=peak_y, centre="bright",
                width_nm=1e3 * (wr - wl), centre_value=float(ipk))

def main():
    folder = Path(sys.argv[1])
    data = np.genfromtxt(folder / "comsol_vs_glmt_rad2um_points.csv", delimiter=",", names=True)
    print(f"{'x(um)':>6} {'centre':>6} | {'peak COMSOL':>11} {'peak GLMT':>9} {'diff%':>7} | "
          f"{'width COMSOL nm':>15} {'width GLMT nm':>13} {'diff nm':>8}")
    for x in np.unique(data["x_um"]):
        m = data["x_um"] == x
        y = data["y_um"][m]; ic = data["comsol_E2_over_E0_sq"][m]; ig = data["glmt_E2_over_E0_sq"][m]
        order = np.argsort(y); y, ic, ig = y[order], ic[order], ig[order]
        mc, mg = central_metrics(y, ic), central_metrics(y, ig)
        pd = 100 * (mg["peak"] - mc["peak"]) / mc["peak"]
        wd = mg["width_nm"] - mc["width_nm"]
        print(f"{x:6.2f} {mc['centre']:>6} | {mc['peak']:11.3f} {mg['peak']:9.3f} {pd:+7.1f} | "
              f"{mc['width_nm']:15.1f} {mg['width_nm']:13.1f} {wd:+8.1f}")

if __name__ == "__main__":
    main()
