#!/usr/bin/env python3
"""Opcodes 3-5 (spectral whitening + grain-coherence crosstalk) and FUN_10016830 unmix.

Clean-room NumPy model of DRAGNKL1.dll 4.0.3:
  - Scanner profiles (DRAGInit 0x10001f34): LS-4000, LS-IV, LS-8000, LS-9000, LS-5000, LS-V
  - Opcodes 3-4 (0x100184c0): lower-envelope grain-ridge whitening weights (ctx+0x9c)
  - Opcode 5 (0x100194b0, 0x100195b0, 0x100192f0):
      * mask2 block flatness weight: w = 3*N2 / (0.75*N2 + sum(m^2))
      * mask1 phase coherence: R_ij = sum(w * q_i * q_j * cos(dphi)) / sum(w * q_i * q_j)
        with q(m) = m / (1 + m^2)
      * safety switch: S = R_RG + R_RB + R_GB; g = 0.5 (S<1.5), 0.25 (S<2.0), 0.0 (S>=2.0)
      * range split: k_ij = g * R_ij * d_i / (d_i + d_j)
  - Unmix apply (FUN_10016830 / FUN_10016e20): variance-normalized 3x3 unmix with 0.35 floor.

Usage: python3 analysis/32_opcode5_model.py
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

BLOCK = 16
SIDE = 17
_AXIS = np.arange(SIDE) - BLOCK // 2
_WRAP = (np.arange(SIDE) + 8) % BLOCK
_RADIUS2 = (_AXIS[:, None] ** 2 + _AXIS[None, :] ** 2).ravel()
_RADIAL_ORDER = np.argsort(_RADIUS2, kind="stable")

# Exact mode-6 >=4000 dpi mask1 zero slots (0x1005f420)
_MODE6_HI_MASK1_ZEROS = [
    0, 1, 8, 15, 16, 17, 25, 33, 110, 126, 127, 128, 136, 137, 142, 143,
    144, 145, 146, 151, 152, 160, 161, 162, 178, 255, 263, 271, 272,
    273, 280, 287, 288,
]

# FUN_100127c0 exact 16x16 sine window (DAT_1032a620)
_SINE16 = np.sin(np.pi * (np.arange(BLOCK) + 0.5) / float(BLOCK))
W16 = (1.0 / np.sqrt(2.0)) * np.outer(_SINE16, _SINE16)

PAIRS = ((0, 1), (0, 2), (1, 2))  # (R,G), (R,B), (G,B)


@dataclass(frozen=True)
class ScannerProfile:
    name: str
    code: int
    mask1_lo: int   # < 4000 dpi
    mask2_lo: int
    mask1_hi: int   # >= 4000 dpi
    mask2_hi: int
    weight_floor: float = 0.31622777  # 1 / sqrt(10)
    shadow_lift: float = 0.0
    local_scale: tuple[float, float, float] = (1.0, 1.0, 1.0)


SCANNER_PROFILES: dict[str, ScannerProfile] = {
    "LS-4000": ScannerProfile("SUPER COOLSCAN 4000 ED", 6, 176, 248, 256, 276),
    "LS-IV":   ScannerProfile("COOLSCAN IV ED",         7, 176, 248, 256, 276),
    "LS-8000": ScannerProfile("SUPER COOLSCAN 8000 ED", 8, 200, 264, 200, 232),
    "LS-9000": ScannerProfile("SUPER COOLSCAN 9000 ED", 14, 200, 264, 200, 232),
    "LS-5000": ScannerProfile("SUPER COOLSCAN 5000 ED", 12, 136, 208, 204, 216),
    "LS-V":    ScannerProfile("COOLSCAN V ED",          13, 136, 208, 204, 216),
}


def frequency_masks(profile: ScannerProfile, dpi: float) -> tuple[np.ndarray, np.ndarray]:
    """Return (mask1, mask2) boolean masks of shape (289,) in row-major 17x17 order."""
    if profile.code in (6, 7) and dpi >= 4000:
        m1 = np.ones(SIDE * SIDE, dtype=bool)
        m1[_MODE6_HI_MASK1_ZEROS] = False
        m2 = np.zeros(SIDE * SIDE, dtype=bool)
        m2[_RADIAL_ORDER[SIDE * SIDE - profile.mask2_hi :]] = True
        return m1, m2
    n1 = profile.mask1_hi if dpi >= 4000 else profile.mask1_lo
    n2 = profile.mask2_hi if dpi >= 4000 else profile.mask2_lo
    m1 = np.zeros(SIDE * SIDE, dtype=bool)
    m2 = np.zeros(SIDE * SIDE, dtype=bool)
    m1[_RADIAL_ORDER[SIDE * SIDE - n1 :]] = True
    m2[_RADIAL_ORDER[SIDE * SIDE - n2 :]] = True
    return m1, m2


def block_level_and_spectrum(blocks: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """FUN_10012980 + FUN_1001b620: per-block level (N, 3) and centred 17x17 FFT (N, 3, 17, 17)."""
    mean = blocks.sum(axis=(-2, -1)) / 256.0
    d = (blocks - mean[..., None, None]) * W16
    level = mean + d.sum(axis=(-2, -1)) / 256.0
    F = np.fft.fft2(d)
    G = F[..., _WRAP, :][..., :, _WRAP].copy()
    G[..., 8, 8] = 0.0
    return level, G


def _local_mean_3x3(G: np.ndarray) -> np.ndarray:
    """3x3 neighbourhood mean magnitude over the periodic 17x17 FFT grid."""
    mag = np.abs(G)
    idx = np.arange(-1, SIDE + 1) % BLOCK
    pad = mag[..., idx, :][..., :, idx]
    total = sum(pad[..., dy : dy + SIDE, dx : dx + SIDE] for dy in range(3) for dx in range(3))
    return total / 9.0


def _lower_envelope_ridge(local_mag: np.ndarray, mask1_rank: np.ndarray) -> np.ndarray:
    """Lower-envelope grain-ridge tracking (0x10017820 / 0x10018010) in radial rank order."""
    root = np.sqrt(np.maximum(local_mag, 0.0))
    top = max(float(np.percentile(root[:, mask1_rank], 99.0)) * 1.5, 1e-6)
    bins_n = 500
    step = top / bins_n
    b = np.minimum((root / step).astype(int), bins_n - 1)
    ranks = root.shape[1]
    hist = np.bincount((b + np.arange(ranks) * bins_n).ravel(), minlength=ranks * bins_n).reshape(ranks, bins_n).astype(np.float64)
    hist[:, -1] = 0.0
    r_half = 12
    cum = np.cumsum(np.pad(hist, ((r_half + 1, r_half), (0, 0)), mode="edge"), axis=0)
    hist = cum[2 * r_half + 1 :] - cum[: -2 * r_half - 1]
    k = np.exp(-0.5 * (np.arange(-24, 25) / 8.0) ** 2)
    hist = np.stack([np.convolve(row, k, mode="same") for row in hist])
    peak = np.zeros(hist.shape, dtype=bool)
    peak[:, 1:-1] = (hist[:, 1:-1] >= hist[:, :-2]) & (hist[:, 1:-1] > hist[:, 2:])
    peak &= hist >= 0.5 * hist.max(axis=1, keepdims=True)
    ridge = (np.where(peak.any(axis=1), peak.argmax(axis=1), hist.argmax(axis=1)) + 0.5) * step
    rank_idx = np.arange(ranks, dtype=np.float64)
    line = np.polyval(np.polyfit(rank_idx[mask1_rank], ridge[mask1_rank], 1), rank_idx)
    return np.where(mask1_rank, 0.5 * (ridge + line), ridge) ** 2


def estimate_crosstalk(
    blocks_vst: np.ndarray,
    profile: ScannerProfile = SCANNER_PROFILES["LS-4000"],
    dpi: float = 4000.0,
) -> tuple[np.ndarray, float, tuple[float, float, float], float]:
    """Run Opcodes 3-5 on (N, 3, 16, 16) VST-warped blocks.

    Returns (k6, S, (R_RG, R_RB, R_GB), m_med).
    k6 is in DRAGNKL1 cyclic order [k_RG, k_BR, k_GB, k_GR, k_RB, k_BG].
    """
    mask1, mask2 = frequency_masks(profile, dpi)
    mask1_rank = mask1[_RADIAL_ORDER]
    mask2_rank = mask2[_RADIAL_ORDER]

    # LUT-space block-mean range d_c = max_c - min_c (ctx+0x7c..0x88)
    bmean = blocks_vst.mean(axis=(-2, -1))
    d_range = bmean.max(axis=0) - bmean.min(axis=0)

    _, G = block_level_and_spectrum(blocks_vst)
    local = _local_mean_3x3(G).reshape(blocks_vst.shape[0], 3, -1)[:, :, _RADIAL_ORDER]

    # Opcodes 3-4: spectral whitening weights (ctx+0x9c)
    weights = np.empty((3, SIDE * SIDE), dtype=np.float64)
    for c in range(3):
        ridge = _lower_envelope_ridge(local[:, c], mask1_rank)
        g0 = float(np.median(ridge[mask1_rank]))
        weights[c] = g0 / np.maximum(ridge, profile.weight_floor * g0)

    # Opcode 5: whitened spectra
    G_rank = G.reshape(blocks_vst.shape[0], 3, -1)[:, :, _RADIAL_ORDER]
    mag = np.abs(G_rank)
    m = mag * weights[None, :, :]
    m_med = float(np.median(m[:, :, mask1_rank]))

    # 0x100194b0: block flatness weight w
    n2 = float(mask2_rank.sum())
    w_flat = 3.0 * n2 / (0.75 * n2 + (m[:, :, mask2_rank] ** 2).sum(axis=(1, 2)))

    # 0x100195b0: phase coherence R_ij
    m1 = m[:, :, mask1_rank]
    phase = G_rank[:, :, mask1_rank] / np.maximum(mag[:, :, mask1_rank], 1e-30)
    q = m1 / (1.0 + m1 * m1)

    R = np.zeros(3, dtype=np.float64)
    for idx, (i, j) in enumerate(PAIRS):
        p = w_flat[:, None] * q[:, i] * q[:, j]
        den = float(p.sum())
        if den > 0.0:
            R[idx] = float((p * (phase[:, i] * phase[:, j].conj()).real).sum()) / den

    # 0x100192f0: safety switch and dynamic-range split
    S = float(R.sum())
    gain = 0.5 if S < 1.5 else (0.25 if S < 2.0 else 0.0)

    def _k(r_val: float, i: int, j: int) -> float:
        denom = d_range[i] + d_range[j]
        return gain * r_val * d_range[i] / denom if denom > 0.0 else 0.0

    k6 = np.array([
        _k(R[0], 0, 1),
        _k(R[1], 2, 0),
        _k(R[2], 1, 2),
        _k(R[0], 1, 0),
        _k(R[1], 0, 2),
        _k(R[2], 2, 1),
    ], dtype=np.float64)
    return k6, S, (float(R[0]), float(R[1]), float(R[2])), m_med


def unmix_vst(y: np.ndarray, k6: np.ndarray, slider: float = 5.0) -> np.ndarray:
    """FUN_10016830 / FUN_10016e20: 3x3 unmix on (3, ...) VST-domain array.

    slider in 1..10 maps to gain s = slider / 5.0 (0.2..2.0); slider=0 -> s=0.
    """
    s = float(slider) / 5.0
    k0, k1, k2, k3, k4, k5 = k6 * s
    nR = 1.0 / np.sqrt(max(1.0 - k4 * k4 - k0 * k0, 0.35))
    nG = 1.0 / np.sqrt(max(1.0 - k3 * k3 - k2 * k2, 0.35))
    nB = 1.0 / np.sqrt(max(1.0 - k5 * k5 - k1 * k1, 0.35))
    out = np.empty_like(y, dtype=np.float64)
    out[0] = (y[0] - k4 * y[2] - k0 * y[1]) * nR
    out[1] = (y[1] - k3 * y[0] - k2 * y[2]) * nG
    out[2] = (y[2] - k5 * y[1] - k1 * y[0]) * nB
    return out


def main() -> None:
    # 1. Synthetic symmetric crosstalk sweep: M = (1-2e)*I + e*11^T (ideal inverse k = e/(1-e))
    rng = np.random.default_rng(42)
    base = rng.normal(0.0, 0.12, size=(256, 3, BLOCK, BLOCK))
    base += np.linspace(1.0, 4.0, 256)[:, None, None, None]
    print("Synthetic crosstalk sweep (256 flat grain blocks, LS-4000 @ 4000 dpi):")
    for e in (0.0, 0.05, 0.10, 0.20, 0.30):
        M = np.full((3, 3), e) + np.eye(3) * (1.0 - 3.0 * e)
        mixed = np.einsum("ij,njhw->nihw", M, base)
        k6, S, R, m_med = estimate_crosstalk(mixed)
        k_ideal = e / (1.0 - e) if e < 1.0 else 0.0
        print(f"  e={e:4.2f}  ideal k={k_ideal:.3f}  S={S:.2f}  mean(R)={np.mean(R):.3f}  mean(k@ROC5)={k6.mean():.3f}  m_med={m_med:.2f}")

    # 2. Check FUN_10016830 unmix + live24 apply chain on the 229 real 16-bit blocks
    repo = Path(__file__).resolve().parent.parent
    live24 = repo / "live24"
    inlut = np.fromfile(live24 / "dbg23_inlut.bin", dtype="<f4").reshape(3, 65536)
    lev = np.fromfile(live24 / "dbg22_levellut.bin", dtype="<f4").reshape(3, 65536)
    ins = np.fromfile(live24 / "dbg24_ins.bin", dtype="<u2").reshape(-1, 3, 256)
    outs = np.fromfile(live24 / "dbg24_outs.bin", dtype="<f4").reshape(-1, 3, 256)
    k_live = np.array([0.0852155089, 0.0719413385, 0.0696569756, 0.0920829624, 0.054064028, 0.0857776478])
    rmin, rmax = 0.976237535, 5.46772575
    vst = np.stack([inlut[c][ins[:, c]] for c in range(3)], axis=0).astype(np.float64)
    unm = unmix_vst(vst, k_live, slider=5.0)
    idx = np.clip((unm - rmin) * 65535.0 / (rmax - rmin), 0.0, 65535.0)
    i0 = np.floor(idx).astype(np.int32)
    f = idx - i0
    i1 = np.minimum(i0 + 1, 65535)
    got = np.stack([lev[c][i0[c]] * (1.0 - f[c]) + lev[c][i1[c]] * f[c] for c in range(3)], axis=1)
    d = np.abs(got - outs.astype(np.float64))
    print(f"\nlive24 229 blocks (inlut -> unmix -> level LUT): max|diff|={d.max():.4f}/65535  mean={d.mean():.4f}")


if __name__ == "__main__":
    main()
