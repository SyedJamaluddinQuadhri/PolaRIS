import numpy as np

from polaris.scenarios import build


def test_full_ensemble_seed_reorders_tracks_and_subset_seed_changes_composition():
    for members in (12, 24):
        a, b = (build(seed=seed, members=members) for seed in (59, 26059))
        tracks_a = {track.tobytes() for track in a.iceberg_m}
        tracks_b = {track.tobytes() for track in b.iceberg_m}
        assert (tracks_a == tracks_b) == (members == 24)
        assert not np.array_equal(a.iceberg_m, b.iceberg_m)
