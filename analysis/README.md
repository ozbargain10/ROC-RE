# analysis/ - host-only measurements on gem_pairs (2026-12-29)

All numbers quoted in ROC.md section "Host-only analysis 2026-12-29" come from
these scripts. They read the 25 Dec TIFFs in
`~/AIWorkspace/gem-re/gem_pairs/` (nothing is written there), crop rows
1000:3000 cols 1000:3000, and need numpy + scipy:

    pip3 install --quiet --target /tmp/np numpy scipy
    /opt/open-terminal/venv/bin/python3 analysis/02_align_and_lut.py

(scripts do `sys.path.insert(0, '/tmp/np')`; PIL comes from the open-terminal venv)

| script | what it measures |
|---|---|
| 01_scan_stats.py   | TIFF DateTime, mean/std, Laplacian variance, hi/vhi FFT power for all gem_pairs files |
| 02_align_and_lut.py | sub-pixel cross-correlation alignment, per-channel conditional-median LUT, residual stats |
| 03_channel_mixing.py | does out_c depend on the other channels at fixed in_c (quartile medians, residual correlations) |
| 04_closed_forms.py | identity / linear / gain / gamma / levels / levels+gamma / histogram-match / LUT RMSE and params |
| 05_residual_structure.py | residual smooth vs high-pass split, blob sizes, sign fractions, gradient correlation |
| 06_regress_and_local.py | linear regression on RGB (+squares) vs own channel; residual vs 31x31 local means |
| 07_holdout.py     | fit on rows 0:1000, test on rows 1000:2000 (fair model comparison) |
| 08_binned_residual.py | residual std per input value bin |
| 09_cdf_compare.py | CDF percentiles and hist-match LUT vs empirical LUT |
