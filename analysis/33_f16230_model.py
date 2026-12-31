#!/usr/bin/env python3
"""FUN_10016230 model: VST reference thumbnail -> 3 x 65536 level LUTs.

Clean-room NumPy model of DRAGNKL1.dll 4.0.3's level LUT builder:
  1. 0x10015160: Global [min_all, max_all] across all 3 channels (ctx+0x2950 / +0x295c).
  2. 0x10021b90: Local Color (gradient-ratio 2D histograms vs intensity,
     priors R=0.0, G=-0.2, B=+0.6 -> 3 x 256 curves at ctx+0x2980/2d80/3180).
  3. 0x10020e30: Red/Blue Neutral Alignment to Green (6th-power joint-CDF
     highlight/shadow anchors on 1024-bin +64 headroom grid, gain clamped [0.75, 1.25]).
  4. 0x10021610 / 0x10021940: Damped Shared Histogram Leveling
     (luma 0.36R + 0.46G + 0.18B, min(sqrt(h), h^0.2), 41-bin box filter,
     per-channel 0.8*ch + 0.2*shared endpoints clamped [35/256, 221/256], quadratic toe/shoulder).
  5. 0x10015cc0: Compose Local Color o Alignment o Leveling o Shadow Lift -> 3 x 65536 LUTs.
  6. 0x100156a0: Apply LUTs to unmixed VST pixels.

Verified directly against live24/dbg24_ref.bin -> live24/dbg22_levellut.bin.

Usage: python3 analysis/33_f16230_model.py
"""

from pathlib import Path

import numpy as np


def local_color_curves(
    thumb01: np.ndarray,
    local_scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> np.ndarray:
    """0x10021b90: gradient-ratio tone matching with priors (R=0.0, G=-0.2, B=+0.6).

    Returns (3, 256) float64 curves in [0, 1].
    """
    priors = (0.0, -0.2, 0.6)
    other_pairs = ((1, 2), (0, 2), (1, 0))

    gx = np.zeros_like(thumb01)
    gy = np.zeros_like(thumb01)
    gx[:, :, 1:-1] = 0.5 * (thumb01[:, :, 2:] - thumb01[:, :, :-2])
    gy[:, 1:-1, :] = 0.5 * (thumb01[:, 2:, :] - thumb01[:, :-2, :])
    gmag = np.sqrt(gx * gx + gy * gy)

    # Scale-normalized intensity u_c = (c - min_c) / ((E[c^2]/E[c]) - min_c)
    u = np.zeros_like(thumb01)
    cdfs = np.zeros((3, 256), dtype=np.float64)
    for c in range(3):
        p = thumb01[c]
        mn = float(p.min())
        e1 = float(p.mean())
        e2 = float((p * p).mean())
        denom = (e2 / max(e1, 1e-9)) - mn
        u[c] = np.clip((p - mn) / max(denom, 1e-9), 0.0, 10.0)
        h_c, _ = np.histogram(np.clip(p * 255.0, 0.0, 255.0), bins=256, range=(0.0, 256.0))
        cdfs[c] = np.cumsum(h_c) / max(float(h_c.sum()), 1.0)

    curves = np.zeros((3, 256), dtype=np.float64)
    ys = np.arange(257, dtype=np.float64)[:, None]

    for c in range(3):
        hist = np.zeros((257, 256), dtype=np.float64)
        x_bin = np.clip((thumb01[c] * 255.0 + 0.5).astype(np.int32), 0, 255)
        uA, gxA, gyA, mA = u[c], gx[c], gy[c], gmag[c]
        for o in other_pairs[c]:
            uB, gxB, gyB, mB = u[o], gx[o], gy[o], gmag[o]
            dot = gxA * gxB + gyA * gyB
            ok = (uA > 0.0) & (uB > 0.0) & (dot > 0.0) & (mA > 1e-7) & (mB > 1e-7)
            if not np.any(ok):
                continue
            cos_t = dot[ok] / (mA[ok] * mB[ok])
            u_rat = np.minimum(uA[ok], uB[ok]) / np.maximum(uA[ok], uB[ok])
            w = u_rat * cos_t * np.power(mA[ok] * mB[ok], 0.25)
            ratio = np.power(mB[ok] / mA[ok], 2.0 / 3.0)
            y_bin = np.clip((ratio * 128.0 + 0.5).astype(np.int32), 0, 256)
            np.add.at(hist, (y_bin, x_bin[ok]), w)

        # Asymmetric per-channel prior weighting (0x10022440)
        y_target = 128.0 * (1.0 + priors[c] * (cdfs[c] - 0.5))
        prior_w = np.maximum(1.0 - ((y_target[None, :] - ys) / 256.0) ** 2, 0.1)
        hist *= prior_w

        col_sum = hist.sum(axis=0)
        slope = np.where(col_sum > 1e-12, (hist * (ys / 128.0)).sum(axis=0) / np.maximum(col_sum, 1e-12), 1.0)
        k_sm = np.ones(9, dtype=np.float64) / 9.0
        slope = np.convolve(np.pad(slope, 4, mode="edge"), k_sm, mode="valid")
        integ = np.cumsum(slope)
        integ = (integ - integ[0]) / max(integ[-1] - integ[0], 1e-9)
        curves[c] = integ * local_scale[c] * float(slope.mean())

    curves /= max(float(curves[:, -1].max()), 1e-9)
    return curves


def apply_256_curves(thumb01: np.ndarray, curves: np.ndarray) -> np.ndarray:
    """0x10015300: apply (3, 256) curves to (3, H, W) thumbnail in [0, 1]."""
    out = np.empty_like(thumb01)
    for c in range(3):
        pos = np.clip(thumb01[c], 0.0, 1.0) * 255.0
        i0 = np.floor(pos).astype(np.int32)
        i1 = np.minimum(i0 + 1, 255)
        f = pos - i0
        out[c] = curves[c][i0] * (1.0 - f) + curves[c][i1] * f
    return out


def align_rb_to_green(thumb01: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """0x10020e30: 6th-power neutral-weighted highlight/shadow alignment (gain in [0.75, 1.25])."""
    bins = np.clip((thumb01 * 511.0 + 0.5).astype(np.int32), 0, 511) + 64
    cdfs = np.zeros((3, 1024), dtype=np.float64)
    for c in range(3):
        h = np.bincount(bins[c].ravel(), minlength=1024).astype(np.float64)
        cdfs[c] = np.cumsum(h) / max(float(h.sum()), 1.0)

    cR, cG, cB = cdfs[0][bins[0]], cdfs[1][bins[1]], cdfs[2][bins[2]]
    qR, qG, qB = 1.0 - cR, 1.0 - cG, 1.0 - cB

    w_hi = (
        np.minimum(cR, cG) ** 3 * np.minimum(cR, cB) * (cR ** 2),
        np.minimum(cG, cR) ** 3 * np.minimum(cG, cB) * (cG ** 2),
        np.minimum(cB, cG) ** 3 * np.minimum(cB, cR) * (cB ** 2),
    )
    w_lo = (
        np.minimum(qR, qG) ** 3 * np.minimum(qR, qB) * (qR ** 2),
        np.minimum(qG, qR) ** 3 * np.minimum(qG, qB) * (qG ** 2),
        np.minimum(qB, qG) ** 3 * np.minimum(qB, qR) * (qB ** 2),
    )

    hi = np.zeros(3, dtype=np.float64)
    lo = np.zeros(3, dtype=np.float64)
    for c in range(3):
        b_f = bins[c].astype(np.float64)
        s_hi = float(w_hi[c].sum())
        s_lo = float(w_lo[c].sum())
        hi[c] = float((b_f * w_hi[c]).sum()) / s_hi if s_hi > 1e-12 else 575.0
        lo[c] = float((b_f * w_lo[c]).sum()) / s_lo if s_lo > 1e-12 else 64.0

    gains = np.ones(3, dtype=np.float64)
    offsets = np.zeros(3, dtype=np.float64)
    g_span = max(hi[1] - lo[1], 1.0)
    for c in (0, 2):
        c_span = max(hi[c] - lo[c], 1.0)
        gains[c] = float(np.clip(g_span / c_span, 0.75, 1.25))
        offsets[c] = lo[1] - gains[c] * lo[c]

    grid = np.arange(1024, dtype=np.float64)
    aligned_cdfs = np.zeros((3, 1024), dtype=np.float64)
    aligned_cdfs[1] = cdfs[1]
    for c in (0, 2):
        src = np.clip((grid - offsets[c]) / gains[c], 0.0, 1023.0)
        aligned_cdfs[c] = np.interp(src, grid, cdfs[c])
    return gains, offsets, aligned_cdfs


def damped_leveling_curves(aligned_cdfs: np.ndarray) -> np.ndarray:
    """0x10021610 / 0x10021940: damped shared luma equalization + per-channel toe/shoulder."""
    luma_cdf = 0.36 * aligned_cdfs[0] + 0.46 * aligned_cdfs[1] + 0.18 * aligned_cdfs[2]
    h = np.maximum(np.diff(luma_cdf, prepend=0.0), 0.0)
    h1 = np.sqrt(h)
    h2 = np.power(h, 0.2)
    h1 /= max(float(h1.sum()), 1e-12)
    h2 /= max(float(h2.sum()), 1e-12)
    h_damp = np.minimum(h1, h2)

    box = np.ones(41, dtype=np.float64) / 41.0
    h_smooth = np.convolve(np.pad(h_damp, 20, mode="edge"), box, mode="valid")
    master = np.cumsum(h_smooth)
    master = (master - master[0]) / max(master[-1] - master[0], 1e-12)

    def _endpoints(cdf: np.ndarray) -> tuple[int, int]:
        lo_i = int(np.searchsorted(cdf, 0.002))
        hi_i = int(np.searchsorted(cdf, 0.998))
        return max(lo_i, 0), min(max(hi_i, lo_i + 1), 1023)

    s_lo, s_hi = _endpoints(luma_cdf)
    curves = np.zeros((3, 1024), dtype=np.float64)
    grid = np.arange(1024, dtype=np.float64)

    for c in range(3):
        c_lo, c_hi = _endpoints(aligned_cdfs[c])
        b_lo = min(0.8 * c_lo + 0.2 * s_lo, 64.0 + (35.0 / 256.0) * 511.0)
        b_hi = max(0.8 * c_hi + 0.2 * s_hi, 64.0 + (221.0 / 256.0) * 511.0)
        t_lo = float(np.interp(b_lo, grid, master))
        t_hi = float(np.interp(b_hi, grid, master))
        u = np.clip((master - t_lo) / max(t_hi - t_lo, 1e-9), 0.0, 1.0)
        y = u.copy()
        toe = u < 0.05
        sh = u > 0.95
        if np.any(toe):
            z = u[toe] / 0.05
            y[toe] = 0.05 * (2.0 * z - z * z) * 0.5 + 0.5 * u[toe]
        if np.any(sh):
            z = (1.0 - u[sh]) / 0.05
            y[sh] = 1.0 - (0.05 * (2.0 * z - z * z) * 0.5 + 0.5 * (1.0 - u[sh]))
        curves[c] = np.clip(y, 0.0, 1.0)
    return curves


def build_level_luts(
    ref_vst: np.ndarray,
    local_scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    shadow_lift: float = 0.0,
    maxval: int = 65535,
) -> tuple[np.ndarray, float, float]:
    """FUN_10016230: build (luts[3, maxval+1], min_all, max_all) from (3, H, W) VST reference."""
    min_all = float(ref_vst.min())
    max_all = float(ref_vst.max())
    span = max(max_all - min_all, 1e-9)
    thumb01 = np.clip((ref_vst - min_all) / span, 0.0, 1.0)

    lc_curves = local_color_curves(thumb01, local_scale)
    thumb_lc = apply_256_curves(thumb01, lc_curves)
    gains, offsets, aligned_cdfs = align_rb_to_green(thumb_lc)
    lvl_curves = damped_leveling_curves(aligned_cdfs)

    n_entries = maxval + 1
    x01 = np.linspace(0.0, 1.0, n_entries, dtype=np.float64)
    grid256 = np.linspace(0.0, 1.0, 256, dtype=np.float64)
    grid1024 = np.arange(1024, dtype=np.float64)
    luts = np.zeros((3, n_entries), dtype=np.float32)

    for c in range(3):
        y1 = np.interp(x01, grid256, lc_curves[c])
        bin_pos = np.clip(gains[c] * (y1 * 511.0 + 64.0) + offsets[c], 0.0, 1023.0)
        y2 = np.interp(bin_pos, grid1024, lvl_curves[c])
        if shadow_lift > 0.0:
            y3 = (1.0 - shadow_lift) * y2 + shadow_lift - shadow_lift * np.maximum(1.0 - y2 / (2.0 * shadow_lift), 0.0) ** 2
        else:
            y3 = y2
        luts[c] = np.clip(y3 * maxval, 0.0, float(maxval)).astype(np.float32)
    return luts, min_all, max_all


def apply_level_luts(
    unmixed_vst: np.ndarray, luts: np.ndarray, min_all: float, max_all: float
) -> np.ndarray:
    """FUN_100156a0: rescale unmixed VST (3, ...) by [min_all, max_all] and interpolate LUTs."""
    maxval = luts.shape[1] - 1
    span = max(max_all - min_all, 1e-9)
    idx = np.clip((unmixed_vst - min_all) * (float(maxval) / span), 0.0, float(maxval))
    i0 = np.floor(idx).astype(np.int32)
    i1 = np.minimum(i0 + 1, maxval)
    f = idx - i0
    out = np.empty_like(unmixed_vst, dtype=np.float64)
    for c in range(3):
        out[c] = luts[c][i0[c]] * (1.0 - f[c]) + luts[c][i1[c]] * f[c]
    return out


def main() -> None:
    repo = Path(__file__).resolve().parent.parent
    live24 = repo / "live24"
    ref_vst = np.fromfile(live24 / "dbg24_ref.bin", dtype="<f4").reshape(3, 556, 354)
    lev_ref = np.fromfile(live24 / "dbg22_levellut.bin", dtype="<f4").reshape(3, 65536)
    rmin_live, rmax_live = 0.976237535, 5.46772575

    lev_got, rmin, rmax = build_level_luts(ref_vst)
    print(f"FUN_10016230 ramp: model [{rmin:.6f}, {rmax:.6f}] vs live [{rmin_live:.6f}, {rmax_live:.6f}]")
    for c, name in enumerate("RGB"):
        p1, p99 = np.percentile(ref_vst[c], [1, 99])
        i1 = int(np.clip((p1 - rmin_live) * 65535 / (rmax_live - rmin_live), 0, 65535))
        i99 = int(np.clip((p99 - rmin_live) * 65535 / (rmax_live - rmin_live), 0, 65535))
        diff = np.abs(lev_got[c, i1:i99] - lev_ref[c, i1:i99]) / 257.0
        r = float(np.corrcoef(lev_got[c, i1:i99], lev_ref[c, i1:i99])[0, 1])
        print(f"  {name} LUT (p1..p99, idx {i1}..{i99}): r={r:.5f}  MAE={diff.mean():.2f}/255  max={diff.max():.2f}/255")


if __name__ == "__main__":
    main()
