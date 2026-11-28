"""Fail closed if staged and recovered N50 water footprints disagree on the shared grid."""
import numpy as np


def require_water_agreement(region_id, known, staged):
    if known.shape != staged.shape:
        raise ValueError(f"{region_id}: staged/recovered water grid shape mismatch")
    recovered_outside = int(np.count_nonzero((known >= 2) & (staged == 0)))
    staged_without_class = int(np.count_nonzero((staged != 0) & (known < 2)))
    if recovered_outside or staged_without_class:
        raise ValueError(f"{region_id}: water footprint mismatch: recoveredWaterOutsideStaged="
                         f"{recovered_outside}, stagedWithoutRecoveredClass={staged_without_class}; "
                         "review source and staging before compiling")
    return recovered_outside, staged_without_class
