# Reference material and images

| file | what it is |
|---|---|
| [NS4_man.pdf](NS4_man.pdf) | Nikon Scan 4 Reference Manual (Nikon, the English PDF): the chapters on the Digital ICE4 Advanced palette are the basis for the `Enable Post Processing` gate and the ROC slider range 0-10 (default 5), and for the per-scanner restrictions (FH-G1 on the 4000 ED disables ROC/GEM; Digital DEE is not available on the LS-4000). Text-extracted copy `ns4.txt` is derived and not committed |
| [rocpair_preview.jpg](rocpair_preview.jpg) | the controlled ROC 0 / ROC 5 pair, reduced for display: left rocA (ROC 0, gain 0), centre rocB (ROC 5, gain 1), right the signed difference x2 about mid-grey. Same scan session, GEM 0, same frame. The full TIFFs (5959 x 3946, 70 MB each) were deleted after the work - sha256 and capture notes are in [../ROC.md](../ROC.md) |

The working notes from the sessions are not separate files: they are the dated
sections of [../ROC.md](../ROC.md). The distilled state is
[../PROGRESS.md](../PROGRESS.md).
