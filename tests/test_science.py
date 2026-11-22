import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
import xarray as xr

from polaris.data import ROOT, Mode, SourceTime, chronological_splits, eligible, load_forcing, sha256
from polaris.evaluate import realize
from polaris.forecast import (
    constant_velocity,
    empirical_radius,
    interval_metrics,
    persistence,
    physics_drift,
)
from polaris.hazard import VESSELS, cached_field, field, query
from polaris.routing import Q, Route, RouteGraph, cvar, optimize
from polaris.scenarios import ISSUE, LEADS, REGION, X_M, Y_M, build, fixture


def test_cutoff_and_prescribed_forcing():
    late = ISSUE + timedelta(hours=1)
    early = ISSUE - timedelta(hours=1)
    assert eligible(SourceTime(late, early, "forecast"), ISSUE, Mode.REALISTIC)
    assert not eligible(SourceTime(early, late, "observation"), ISSUE, Mode.REALISTIC)
    assert not eligible(SourceTime(late, early, "observation"), ISSUE, Mode.REALISTIC)
    assert not eligible(SourceTime(early, None, "observation"), ISSUE, Mode.REALISTIC)
    assert not eligible(SourceTime(late, early, "reanalysis"), ISSUE, Mode.REALISTIC)
    assert eligible(SourceTime(late, None, "reanalysis"), ISSUE, Mode.PRESCRIBED)
    assert not eligible(SourceTime(late, None, "observation"), ISSUE, Mode.PRESCRIBED)
    assert eligible(SourceTime(early, None, "observation"), ISSUE, Mode.ARCHIVAL)


def test_netcdf_forcing_discards_unverified_and_future_reanalysis(tmp_path):
    first = np.datetime64("2024-09-15T10:00:00")
    second = np.datetime64("2024-09-15T14:00:00")
    path = tmp_path / "forcing.nc"
    ds = xr.Dataset(
        {n: (("time", "y", "x"), np.zeros((2, 1, 1)), {"units": "m/s"}) for n in
         ("wind_east", "wind_north", "current_east", "current_north")},
        coords={"time": [first, second], "available_at": ("time", [first, np.datetime64("NaT", "s")]),
                "x": [0.], "y": [0.]}, attrs={"crs": "EPSG:3031", "source_kind": "reanalysis"},
    )
    ds.to_netcdf(path, engine="h5netcdf")
    assert load_forcing(path, ISSUE, Mode.REALISTIC).sizes["time"] == 1
    assert load_forcing(path, ISSUE, Mode.PRESCRIBED).sizes["time"] == 2


def test_chronological_embargo():
    days = [date(2023, 1, 1) + timedelta(days=i) for i in range(76)]
    splits = chronological_splits(days)
    for block in splits.values():
        latest = date.fromisoformat(block["issue_dates"][-1])
        assert latest + timedelta(days=7) == date.fromisoformat(block["target_end"])
    for old, new in zip(splits.values(), list(splits.values())[1:]):
        assert old["target_end"] < new["start"]
    with pytest.raises(ValueError, match="continuous"):
        chronological_splits(days[:25] + days[26:])


def test_archival_cube_provenance_and_masks():
    archive = ROOT / "data" / "archive"
    manifest = json.loads((archive / "source_manifest.json").read_text())
    for name, checksum in manifest["products"].items():
        assert sha256(archive / name) == checksum
    with xr.open_dataset(archive / "feature_cube.nc", engine="h5netcdf") as cube:
        assert cube.attrs["crs"] == "EPSG:3031"
        assert np.all(np.diff(cube.x.values) == 25_000)
        assert np.all(np.diff(cube.y.values) == 25_000)
        values = cube.feature_cube.values
        assert np.array_equal(cube.missing_mask.values, ~np.isfinite(values))
        assert np.isnan(values[:, cube.land.values.astype(bool), :]).all()
        assert np.isnan(values[..., 1:]).all()
        assert ((values[np.isfinite(values)] >= 0) & (values[np.isfinite(values)] <= 1)).all()
    dates = [datetime.fromisoformat(source["created_at"]) for source in manifest["sources"]
             if "valid_date" in source]
    assert len(dates) == 76
    assert min(dates) > datetime(2023, 10, 15, tzinfo=UTC)


def test_persistence_and_iceberg_physics():
    image = np.array([[.3, np.nan]])
    np.testing.assert_allclose(persistence(image, np.array([24, 72])), [image, image], equal_nan=True)
    positions = np.array([[0., 0.], [8_000., -4_000.]])
    np.testing.assert_allclose(constant_velocity(positions, np.array([-8, 0]), np.array([24])),
                               [[32_000., -16_000.]])
    with pytest.raises(ValueError, match="gap"):
        constant_velocity(positions, np.array([-200, 0]), np.array([24]))
    result = physics_drift(np.zeros(2), np.array([0, 2, 4]),
                           np.ones((3, 2)), np.tile([.2, -.1], (3, 1)))
    np.testing.assert_allclose(result[-1], [3168., -1152.])


def test_calibration_empirical_coverage_and_nan_handling():
    assert empirical_radius(np.array([1, 2, 3, np.nan, 4, 5]), .8) == 5
    result = interval_metrics(np.array([.1, .2, np.nan, .4]), np.zeros(4), np.full(4, .3))
    assert result == {"n": 3, "coverage": 2 / 3, "mean_width": .3}


def test_scenario_marginals_and_identity():
    coupled = build()
    independent = build(method="independent")
    assert coupled.id != independent.id
    np.testing.assert_array_equal(coupled.sic, independent.sic)
    assert {track.tobytes() for track in coupled.iceberg_m} == {
        track.tobytes() for track in independent.iceberg_m
    }
    assert not np.array_equal(coupled.iceberg_m, independent.iceberg_m)
    assert len(set(coupled.member_ids)) == len(coupled.member_ids) == 24
    assert coupled.id == build().id
    assert fixture()["issue_day"][71] + 3 < fixture()["issue_day"][72]


def test_quality_missing_stale_and_unknown_hazard():
    normal = cached_field("initial", "coupled", "research")
    withheld = cached_field("withheld", "coupled", "research")
    stale = cached_field("stale", "coupled", "research")
    assert query(normal, 7, 12, 0)["evidence"]["status"] == "OBSERVED_ASSESSED"
    assert query(normal, 7, 12, 2)["evidence"]["status"] == "FORECAST_ASSESSED"
    assert query(stale, 7, 12, 2)["evidence"]["status"] == "LOW_CONFIDENCE"
    result = query(withheld, 7, 12, 0)
    assert result["evidence"]["status"] == "INSUFFICIENT_EVIDENCE"
    assert "SIC_MISSING" in result["evidence"]["reason_codes"]
    assert result["event_frequency"] is result["severity_by_member"] is None
    assert np.all(stale.scenario.iceberg_m == normal.scenario.iceberg_m)


def test_cvar_uses_fractional_tail_and_accumulates_member_losses():
    assert cvar(np.array([0, 2, 4, 6]), .625) == pytest.approx((6 + .5 * 4) / 1.5)
    assert cvar(np.array([0, 2, 4, 6]), 0) == 3
    a, b = np.array([10, 0]), np.array([0, 10])
    assert cvar(a + b, .5) == 10
    assert cvar(a, .5) + cvar(b, .5) == 20


def test_routing_reference_timing_land_corner_and_dijkstra_matches_astar():
    grid = cached_field("initial", "coupled", "research")
    depart = ISSUE + timedelta(hours=4)
    start, goal = tuple(REGION["start"]), tuple(REGION["goal"])
    graph = RouteGraph(grid)
    w = np.array([1., .2, 0., .7])
    a = graph.shortest(start, goal, depart, w)
    d = graph.shortest(start, goal, depart, w, heuristic=False)
    assert a is not None and d is not None
    assert a.distance + .2 * a.eta + .7 * a.loss.mean() == pytest.approx(
        d.distance + .2 * d.eta + .7 * d.loss.mean())
    assert a.path[0][2] == 2 and a.eta == LEADS[a.path[-1][2]] - 4
    assert all(graph.valid((r, c), t) for r, c, t in a.path)
    constraints = grid.blocked_land.copy()
    constraints[7, 3] = True
    forced = RouteGraph(replace(grid, blocked_land=constraints))
    assert forced.edge((7, 2, 2), (6, 3)) is None


def test_moving_iceberg_exclusion_continuous_along_step():
    grid = cached_field("initial", "coupled", "research")
    # Shift an artificial berg across the midpoint at the first discrete edge.
    positions = np.zeros_like(grid.scenario.iceberg_m)
    positions[..., 0] = (X_M[2] + X_M[3]) / 2
    positions[..., 1] = Y_M[7] + 35_000
    positions[:, 3:, 1] = Y_M[7] - 35_000
    scenario = replace(grid.scenario, iceberg_m=positions)
    from polaris.hazard import field
    crossing = field(scenario, grid.vessel)
    graph = RouteGraph(crossing)
    assert graph.valid((7, 2), 2)
    assert graph.valid((7, 3), 3)
    assert graph.edge((7, 2, 2), (7, 3)) is None


def test_public_route_audit_exact_cvar_and_evidence():
    grid = cached_field("withheld", "coupled", "research")
    choices = optimize(grid, tuple(REGION["start"]), tuple(REGION["goal"]), ISSUE + timedelta(hours=4))
    assert set(choices) == {"fast", "safer", "fuel", "balanced"}
    for mode, route in choices.items():
        output = route.public(grid, mode)
        assert tuple(output["losses_by_member"]) == grid.scenario.member_ids
        losses = np.array(list(output["losses_by_member"].values()))
        assert output["tail_exposure"] == pytest.approx(cvar(losses, Q))
        assert output["expected_exposure"] == pytest.approx(losses.mean())
        assert all(not grid.scenario.missing[r, c] for r, c, _ in route.path)


def test_voi_integrates_over_observation_outcomes():
    from polaris.voi import condition

    losses = np.array([[0, 0, 10, 10], [10, 10, 0, 0]], dtype=float)
    report, median, actions = condition(losses, np.array([1., 2., 9., 10.]), .75)
    assert report["prior_expected_loss"] == 5 and report["posterior_expected_loss"] == 0
    assert report["net_voi"] == 4.25 and actions == (0, 1) and median == 5.5


def test_ssim_uses_only_fully_supported_windows():
    from polaris.forecast import masked_ssim

    observed = np.ones((2, 7, 7), dtype=float)
    observed[1, 3, 3] = np.nan
    exact = masked_ssim(observed, np.ones_like(observed))
    assert exact == {"windows": 1, "mean": 1.}
    assert masked_ssim(observed, np.zeros_like(observed))["mean"] < 0.01


def test_forcing_regrid_preserves_spatial_and_time_gaps(tmp_path):
    from polaris.forcing import provider_grid

    path = tmp_path / "era5.nc"
    coords = {"valid_time": [np.datetime64("2023-08-04T12")], "latitude": [-64., -65.],
              "longitude": [-60., -59.]}
    field = xr.Dataset({"u10": (("valid_time", "latitude", "longitude"), [[[1., 2.], [3., 4.]]],
                               {"units": "m s**-1"})}, coords=coords)
    field.to_netcdf(path, engine="h5netcdf")
    grid = provider_grid(path, {"wind_east": "u10"}, np.array([[-60., -58.]]), np.array([[-65., -65.]]))
    np.testing.assert_equal(grid.wind_east.values, np.array([[[3., np.nan]]]))


def test_multibin_edge_checks_piecewise_iceberg_track_and_intermediate_sic():
    vessel = VESSELS["research"]
    base = build(method="deterministic")
    sic = np.full_like(base.sic, .729)
    berg = base.iceberg_m.copy()
    berg[0, :, 0] = (X_M[2] + X_M[3]) / 2
    berg[0, :, 1] = Y_M[7] + 28_000
    clear = field(replace(base, sic=sic, iceberg_m=berg), vessel)
    edge = RouteGraph(clear).edge((7, 2, 0), (7, 3))
    assert edge is not None and edge.arrival == (7, 3, 2)

    berg[0, 1, 1] = Y_M[7] + 26_000
    crossing = field(replace(base, sic=sic, iceberg_m=berg), vessel)
    assert RouteGraph(crossing).edge((7, 2, 0), (7, 3)) is None

    sic[0, 1, 7, 2] = .8
    berg[0, 1, 1] = Y_M[7] + 28_000
    intermediate_ice = field(replace(base, sic=sic, iceberg_m=berg), vessel)
    assert RouteGraph(intermediate_ice).edge((7, 2, 0), (7, 3)) is None


def test_replay_checks_the_published_edge_times_without_retiming():
    vessel = VESSELS["research"]
    base = build(method="deterministic")
    sic = np.full_like(base.sic, .729)
    berg = base.iceberg_m.copy()
    berg[..., 0] = X_M[3]
    berg[..., 1] = Y_M[7] + 29_000
    berg[0, 2:, 1] = Y_M[7] + 26_000
    truth = field(replace(base, sic=sic, iceberg_m=berg), vessel)
    published = Route(((7, 2, 0), (7, 3, 1)), ISSUE, 25., 2., 25., np.zeros(1), ())
    assert RouteGraph(truth).edge((7, 2, 0), (7, 3)) is None
    assert realize(published, truth)[1] is False
