#!/usr/bin/env python3
"""Standalone pure-Python Digital ROC (zero DLL / Wine dependency).

Chains every stage of DRAGNKL1.dll 4.0.3:
  1. Opcodes 0-2: exact 16x16 sine window (FUN_100127c0), validity mask (FUN_1001a070),
     block records (FUN_1001a600), 256x256 stat (FUN_100199e0), adaptive noise table
     (FUN_10017140), and float32-trapezoid VST inlut (FUN_100183a0).
  2. Opcodes 3-5: spectral whitening + dual-mask grain-coherence crosstalk (32_opcode5_model.py).
  3. Opcode 6: 4x/8x VST thumbnail + 5x5 median filter (0x10018fd0) + unmix (0x10016e20).
  4. FUN_10016230: Local Color + Red/Blue Neutral Alignment + Damped Histogram Leveling
     + LUT composition (33_f16230_model.py).
  5. Opcode 11: full-frame apply (inlut -> unmix -> FUN_100156a0 level LUT).

Input expectation: (H, W, 3) uint16 gamma-2.2 positive RGB (matching Nikon Scan's
DetermineDownloadGamma when ROC/GEM is enabled).

Usage: python3 analysis/34_roc_standalone.py
"""

from dataclasses import dataclass
import importlib.util
from pathlib import Path
from typing import Optional

import numpy as np

F32 = np.float32
BLOCK = 16


def _load(name: str, filename: str):
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


_m17 = _load("m17", "17_f17140_model.py")
_m32 = _load("m32", "32_opcode5_model.py")
_m33 = _load("m33", "33_f16230_model.py")


def extract_blocks(img_u16: np.ndarray, max_blocks: int = 1024) -> np.ndarray:
    """Power-of-2 strided 16x16 native 1:1 blocks as (N, 3, 16, 16) float64."""
    h, w, _ = img_u16.shape
    nby, nbx = h // BLOCK, w // BLOCK
    total = nby * nbx
    stride = 1
    while total // (stride * stride) > max_blocks:
        stride *= 2
    ys = np.arange(0, nby, stride) * BLOCK
    xs = np.arange(0, nbx, stride) * BLOCK
    blocks = np.empty((len(ys) * len(xs), 3, BLOCK, BLOCK), dtype=np.float64)
    idx = 0
    for y in ys:
        for x in xs:
            blocks[idx] = np.moveaxis(img_u16[y : y + BLOCK, x : x + BLOCK, :], 2, 0)
            idx += 1
    return blocks


def opcode0_records(
    blocks: np.ndarray, mask1: np.ndarray, maxval: int = 65535
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """FUN_1001a070 + FUN_1001a600: (valid, level, noise, weight) per block."""
    lo, hi = int(maxval * 0.005), int(maxval * 0.995)
    bad = ((blocks <= lo) | (blocks >= hi)).reshape(blocks.shape[0], 3, -1).sum(axis=-1)
    valid = bad <= int(0.5 * BLOCK * BLOCK)

    level, G = _m32.block_level_and_spectrum(blocks)
    nb = blocks.shape[0]
    Gf = G.reshape(nb, 3, -1)[:, :, mask1]
    A, B, C = Gf[:, 0], Gf[:, 1], Gf[:, 2]

    AA = (A.real ** 2 + A.imag ** 2).sum(axis=1)
    BB = (B.real ** 2 + B.imag ** 2).sum(axis=1)
    CC = (C.real ** 2 + C.imag ** 2).sum(axis=1)
    BA = (B.real * A.real + B.imag * A.imag).sum(axis=1)
    CA = (C.real * A.real + C.imag * A.imag).sum(axis=1)
    BC = (B.real * C.real + B.imag * C.imag).sum(axis=1)

    BA = np.where(BA == 0.0, 1e-4, BA)
    CA = np.where(CA == 0.0, 1e-4, CA)
    BC = np.where(BC == 0.0, 1e-4, BC)

    d4 = np.clip(CA / (2.0 * BC), 0.0, 0.30)
    d0 = np.clip(BA / (2.0 * BC), 0.0, 0.25)
    cc = np.clip(BC / (2.0 * CA), 0.0, 0.40)
    c8 = np.clip(BA / (2.0 * CA), 0.0, 0.40)
    c4 = np.clip(BC / (2.0 * BA), 0.0, 0.35)
    c0 = np.clip(CA / (2.0 * BA), 0.0, 0.40)

    rA = (A * np.conj(A - (C * d0[:, None] + B * d4[:, None]))).real
    rB = (B * np.conj(B - (C * c8[:, None] + A * cc[:, None]))).real
    rC = (C * np.conj(C - (A * c4[:, None] + B * c0[:, None]))).real

    nvalid = float(mask1.sum())
    noise = np.stack([np.sqrt(np.maximum(r, 0.0)).sum(axis=1) / nvalid for r in (rA, rB, rC)], axis=1)

    tot = AA + BB + CC
    coh = np.divide(CA + BC + BA, tot, out=np.zeros_like(tot), where=tot > 0.0)
    w = np.where(tot <= 0.0, 0.0, np.where(coh < 0.0, 1.0, np.where(coh >= 1.0, 0.0, 1.0 - np.sqrt(np.maximum(coh, 0.0)))))
    return valid, level, noise, w * w


def bin_stat_2d(
    valid: np.ndarray,
    level: np.ndarray,
    noise: np.ndarray,
    weight: np.ndarray,
    ctx40: Optional[float] = None,
    ctx44: Optional[float] = None,
    ctx48: Optional[float] = None,
) -> tuple[np.ndarray, float, float, float]:
    """FUN_100199e0: 3 x 256 x 256 normalized level-by-deviation statistic."""
    k, c = np.nonzero(valid)
    if k.size == 0:
        raise ValueError("No valid blocks for grain calibration")
    if ctx48 is None:
        ctx48 = float(level[k, c].min())
    if ctx44 is None:
        ctx44 = float(level[k, c].max())
    if ctx40 is None:
        ctx40 = max(float(np.percentile(noise[k, c], 99.5)), 1e-3)

    inv44 = 1.0 / (max(ctx44 - ctx48, 1e-6) * (1.0 / 255.0))
    inv40 = 1.0 / (max(ctx40, 1e-6) * (1.0 / 255.0))
    stat = np.zeros((3, 256, 256), dtype=np.float32)
    X = np.clip((((level[k, c] - ctx48) * inv44 + 0.5).astype(np.int32)) & 0xFFFF, 0, 255)
    Y = np.clip(((noise[k, c] * inv40 + 0.5).astype(np.int32)) & 0xFFFF, 0, 255)
    np.add.at(stat, (c, Y, X), weight[k].astype(np.float32))
    for ch in range(3):
        m = stat[ch].max()
        if m > 0:
            stat[ch] /= m
    return stat, ctx40, ctx44, ctx48


def build_inlut_x87(
    noise: np.ndarray,
    ctx40: float,
    ctx44: float,
    ctx48: float,
    f9_scales: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> np.ndarray:
    """FUN_100183a0: exact float32-trapezoid VST input LUT (3, 65536)."""
    inv255 = float(F32(1.0 / 255.0))
    out = np.zeros((3, 65536), dtype=np.float32)
    span = max(ctx44 - ctx48, 1e-9)
    for ch in range(3):
        f92 = float(F32(f9_scales[ch] * f9_scales[ch]))
        row = noise[ch].astype(np.float64)

        def noise_at(x: float) -> float:
            xc = min(max(x, ctx48), ctx44)
            t = 1.0 if ctx44 == ctx48 else 255.0 * (xc - ctx48) / span
            i0 = int(t)
            i1 = min(i0 + 1, 255)
            frac = t - i0
            return (row[i0] * (1.0 - frac) + row[i1] * frac) * inv255 * ctx40

        n0 = noise_at(0.0) * f92
        prev = float(F32(1.0 / n0 if n0 else 1.0))
        acc = 0.0
        for v in range(1, 65536):
            n = noise_at(float(v)) * f92
            f = 1.0 if n == 0.0 else 1.0 / n
            acc = float(F32((prev + f) * 0.5 + acc))
            out[ch, v] = acc
            prev = float(F32(f))
    return out


def _median_5x5(plane: np.ndarray) -> np.ndarray:
    pad = np.pad(plane, 2, mode="edge")
    h, w = plane.shape
    patches = np.empty((25, h, w), dtype=plane.dtype)
    n = 0
    for dy in range(5):
        for dx in range(5):
            patches[n] = pad[dy : dy + h, dx : dx + w]
            n += 1
    return np.partition(patches, 12, axis=0)[12]


def build_thumbnail(img_u16: np.ndarray, inlut: np.ndarray, dpi: float) -> np.ndarray:
    """Opcode 6 (0x1000ef75 + 0x10018fd0): VST-warped 4x/8x downscale + 5x5 median."""
    factor = 8 if dpi >= 4000 else 4
    h, w, _ = img_u16.shape
    th, tw = max(h // factor, 8), max(w // factor, 8)
    crop = img_u16[: th * factor, : tw * factor, :]
    planes = np.empty((3, th, tw), dtype=np.float64)
    for c in range(3):
        vst = inlut[c][crop[:, :, c]].astype(np.float64)
        down = vst.reshape(th, factor, tw, factor).mean(axis=(1, 3))
        planes[c] = _median_5x5(down)
    return planes


@dataclass
class RocResult:
    output_u16: np.ndarray
    S: float
    R: tuple[float, float, float]
    k6: np.ndarray
    m_med: float
    min_all: float
    max_all: float


def run_roc(
    img_u16: np.ndarray,
    slider: float = 5.0,
    scanner: str = "LS-4000",
    dpi: float = 4000.0,
) -> RocResult:
    """Run standalone pure-Python Digital ROC on an (H, W, 3) uint16 gamma-2.2 image."""
    profile = _m32.SCANNER_PROFILES[scanner]
    mask1, _ = _m32.frequency_masks(profile, dpi)

    blocks = extract_blocks(img_u16)
    valid, level, noise, weight = opcode0_records(blocks, mask1)
    stat, ctx40, ctx44, ctx48 = bin_stat_2d(valid, level, noise, weight)
    noise_tab = _m17.noise_table(stat)
    inlut = build_inlut_x87(noise_tab, ctx40, ctx44, ctx48)

    b_int = np.clip(blocks.astype(np.int64), 0, 65535)
    warped_blocks = np.stack([inlut[c][b_int[:, c]] for c in range(3)], axis=1).astype(np.float64)
    k6, S, R, m_med = _m32.estimate_crosstalk(warped_blocks, profile, dpi)

    thumb = build_thumbnail(img_u16, inlut, dpi)
    thumb_unmixed = _m32.unmix_vst(thumb, k6, slider=slider)
    level_luts, min_all, max_all = _m33.build_level_luts(thumb_unmixed, profile.local_scale, profile.shadow_lift)

    vst_full = np.stack([inlut[c][img_u16[:, :, c]] for c in range(3)], axis=0).astype(np.float64)
    unmixed_full = _m32.unmix_vst(vst_full, k6, slider=slider)
    leveled = _m33.apply_level_luts(unmixed_full, level_luts, min_all, max_all)
    out_u16 = np.clip(np.rint(np.moveaxis(leveled, 0, 2)), 0, 65535).astype(np.uint16)
    return RocResult(out_u16, S, R, k6, m_med, min_all, max_all)


def main() -> None:
    repo = Path(__file__).resolve().parent.parent
    live23 = repo / "live23"
    live24 = repo / "live24"

    # Verify live23 Opcode 0-2 bit-exactness
    stat = np.fromfile(live23 / "dbg23_stat.bin", dtype="<f4").reshape(3, 256, 256)
    noise_ref = np.fromfile(live23 / "dbg23_noise.bin", dtype="<f4").reshape(3, 256)
    inlut_ref = np.fromfile(live23 / "dbg23_inlut.bin", dtype="<f4").reshape(3, 65536)
    noise_got = _m17.noise_table(stat)
    s = np.sqrt(float(F32(0.4)) * float(F32(17.7420769)))
    f9 = tuple(n * float(F32(1.0 / 499.0)) * s for n in (259, 288, 286))
    inlut_got = build_inlut_x87(noise_ref, 22795.123, 65416.1445, 8404.10352, f9_scales=f9)
    print(f"live23 FUN_10017140: diffs={(noise_got != noise_ref).sum()}/{noise_ref.size}")
    print(f"live23 FUN_100183a0: exact={(inlut_got == inlut_ref).sum()}/{inlut_ref.size}")

    # Verify live24 FUN_10016230 + apply chain
    ref_vst = np.fromfile(live24 / "dbg24_ref.bin", dtype="<f4").reshape(3, 556, 354)
    lev_ref = np.fromfile(live24 / "dbg22_levellut.bin", dtype="<f4").reshape(3, 65536)
    lev_got, rmin, rmax = _m33.build_level_luts(ref_vst)
    print(f"live24 FUN_10016230: ramp [{rmin:.6f}, {rmax:.6f}]")
    for c, name in enumerate("RGB"):
        p1, p99 = np.percentile(ref_vst[c], [1, 99])
        i1 = int(np.clip((p1 - rmin) * 65535 / (rmax - rmin), 0, 65535))
        i99 = int(np.clip((p99 - rmin) * 65535 / (rmax - rmin), 0, 65535))
        r = float(np.corrcoef(lev_got[c, i1:i99], lev_ref[c, i1:i99])[0, 1])
        mae = float(np.abs(lev_got[c, i1:i99] - lev_ref[c, i1:i99]).mean() / 257.0)
        print(f"  {name}: r={r:.5f}, MAE={mae:.2f}/255")

    # End-to-end smoke test on a synthetic faded 16-bit image
    rng = np.random.default_rng(0)
    y = np.linspace(0.2, 0.85, 256)[:, None]
    x = np.linspace(0.15, 0.9, 256)[None, :]
    clean = np.stack([y * 0.8 + x * 0.2, y * 0.4 + x * 0.6, y * 0.2 + x * 0.8], axis=-1)
    faded = np.stack([
        0.15 + 0.70 * clean[..., 0] + 0.08 * clean[..., 1],
        0.08 + 0.55 * clean[..., 1] + 0.06 * clean[..., 2],
        0.20 + 0.50 * clean[..., 2] + 0.08 * clean[..., 1],
    ], axis=-1) + rng.normal(0.0, 0.015, size=clean.shape)
    img_u16 = np.clip(np.rint(faded * 65535.0), 0, 65535).astype(np.uint16)
    res = run_roc(img_u16, slider=5.0, scanner="LS-4000", dpi=4000.0)
    print(f"\nStandalone run_roc smoke test (256x256 synthetic faded): S={res.S:.2f} m_med={res.m_med:.2f} out_range=[{res.output_u16.min()}, {res.output_u16.max()}]")


if __name__ == "__main__":
    main()
