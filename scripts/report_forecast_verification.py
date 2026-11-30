"""Render the two Phase 3 research reports from the retained verification results."""

import json
from pathlib import Path

from polaris.data import ROOT
from scripts.prepare_verification_sic import OUT


def render(data: Path, docs: Path) -> None:
    metrics = json.loads((data / "metrics.json").read_text())
    sic = metrics["strict_sic"]
    retro = metrics["historical_baselines"]
    hours = (24, 72, 168)
    forecast = [
        "# Historical forecast verification",
        "## STRICT HISTORICAL REPLAY",
        "NOAA/NSIDC G10016 V4 daily Southern Hemisphere SIC, retained vintages on the frozen "
        "Weddell regional grid. The last eligible observation had completed its measurement window "
        "and passed its file creation and HTTP last-modification clocks by 00 UTC on the issue date. "
        "These clocks bound availability of the retained vintage. They do not reconstruct earlier discarded revisions. "
        "Leads identify daily composite target dates, not instantaneous SIC measurements.",
        "The registered forward holdout contains 16–22 November 2026 issues. "
        "The 29 November target returned HTTP 404 during acquisition, excluding the last 168 h forecast. "
        "The October test dates had been examined previously. Across the two windows there are 20 distinct "
        "strict issue dates. Adjacent windows overlap. Independent storm or ice-event counts are unknown.",
        "| Period | Lead (h) | Issues | Matched pixel observations | MAE | RMSE | Bias |\n"
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    rows = []
    for period in ("archived_test", "forward_holdout"):
        for h in hours:
            r = sic[f"{period}_{h}"]
            p = r["point"]
            rows.append(
                f"| {period} | {h} | {r['issues']} | {p['n']} | {p['mae']:.4f} | "
                f"{p['rmse']:.4f} | {p['bias']:+.4f} |"
            )
    forecast[-1] += "\n" + "\n".join(rows)
    forecast += [
        "SIC units are fractions. Bias is prediction minus observation. The issue-time PolaRIS point forecast "
        "is persistence, so its paired MAE and RMSE differences from persistence are exactly zero. "
        "Calibrating the interval leaves the point estimate unchanged. The archived CNN expects a history "
        "ending on its origin date. Its trained lead definitions do not align with a delayed NRT input.",
        "## RETROSPECTIVE HINDCAST",
        "The frozen CNN and persistence use the same last-observation mask and target cells on 12 test dates "
        "from 27 September through 8 October 2023. Final-product QA is restricted to flag zero. "
        "Contemporaneous release could not be established.",
        "| Lead (h) | CNN MAE | Persistence MAE | CNN RMSE | Persistence RMSE |\n|---:|---:|---:|---:|---:|\n"
        + "\n".join(
            f"| {h} | {r['cnn']['mae']:.4f} | {r['persistence']['mae']:.4f} | "
            f"{r['cnn']['rmse']:.4f} | {r['persistence']['rmse']:.4f} |"
            for h, r in retro["sic"].items()
        ),
        "### Iceberg endpoint diagnostics",
        "The Phase 1 census contains 116,720 original-position pairs from 162 IDs with calendar dates. "
        "The Phase 2 development ledger has 32 pairs at each nominal spacing, 96 total, seven IDs. "
        "All have endpoint SIC, wind and near-surface current coverage. Missing clocks exclude all "
        "three horizons from exact verification. Publication evidence is also missing for the origins. "
        "Strict joint cases and exact retrospective joint cases both total zero.",
        "The table below uses a separate archived test of two icebergs with prior fixes. "
        "It gives mean WGS84 geodesic distance (km) to the next observed endpoint at each calendar spacing. "
        "The wind-only run uses the existing integration with its 2% windage, suppressing currents on the common support. "
        "ERA5 wind and depth-specific GLORYS currents were prescribed, including future forcing. "
        "These paired comparisons cannot apportion forcing error versus model error.",
        "| Calendar days | Pairs | Stationary | Constant velocity | Wind only | Current only | Wind + current |\n"
        "|---:|---:|---:|---:|---:|---:|---:|\n"
        + "\n".join(
            f"| {int(h) // 24} | {r['pairs']} | {r['position_persistence']:.2f} | "
            f"{r['constant_velocity']:.2f} | {r['wind_only']:.2f} | {r['current_only']:.2f} | "
            f"{r['wind_current']:.2f} |"
            for h, r in retro["wind_common_subset"].items()
        ),
        "Exact-hour FDE, ADE, direction error, ensemble radial coverage and sharpness are **NOT EVALUABLE**. "
        "For the calendar-day diagnostic alone, validation-fitted 80% wind-plus-current radii were "
        + ", ".join(
            f"{r['models']['wind_current']['regions']['80']['radius_km']:.2f} km "
            f"({r['models']['wind_current']['regions']['80']['test_coverage']:.1%} coverage)"
            for r in retro["dated_radial_regions"].values()
        )
        + " in order of increasing spacing. "
        "The 95% radii coincide on these sparse calibration sets. No event-level confidence intervals are supported.",
        "## SYNTHETIC / SIMULATION",
        "Empirical ensemble CRPS on 24 held-out simulator realizations conditional on the same issue was "
        + ", ".join(f"{s:.4f} at {h} h" for h, s in metrics["synthetic"]["sic_ensemble_crps"].items())
        + ". The archive supplies intervals around historical SIC point forecasts, so historical CRPS is unavailable.",
        "## Reproduction",
        "Run the following from the repository root with the scientific dependencies recorded in "
        "`verification_manifest.json`. Offline evaluation uses the retained regional arrays and model checkpoint.",
        "```bash\npython -m scripts.verify_historical_forecasts\npython -m scripts.report_forecast_verification\n```",
        "The source-vintage list, cutoff, masks, fits, per-issue scores, dated trajectories, forecast grids and "
        "machine-readable tables are in [forecast_verification](../data/evaluation/scientific_validation/forecast_verification/). "
        "The source cube can be rebuilt with `python -m scripts.prepare_verification_sic` using matching original bytes.",
    ]
    calibration = [
        "# Forecast calibration evaluation",
        "## STRICT HISTORICAL REPLAY",
        "Registration `5d511cf` fixed the holdout, methods and primary contrast before acquisition. "
        "13, 12 and 8 calibration issues at the respective horizons had labels available by 16 October 00 UTC. "
        "Every method uses the same valid test pixels. Water cells must pass all QA flags and temporal-interpolation "
        "checks. This selection changes the verified population relative to the older published benchmark.",
        "| Holdout lead (h) | Nominal | Method | Coverage | Mean width (SIC fraction) | Mean interval score |\n"
        "|---:|---:|---|---:|---:|---:|",
    ]
    rows = []
    for h in hours:
        for nominal, methods in sic[f"forward_holdout_{h}"]["intervals"].items():
            for method, r in methods.items():
                rows.append(
                    f"| {h} | {float(nominal):.0%} | {method} | {r['coverage']:.1%} | "
                    f"{r['mean_width']:.4f} | {r['mean_interval_score']:.4f} |"
                )
    calibration[-1] += "\n" + "\n".join(rows)
    calibration += [
        "At 72 h and nominal 80%, the preregistered regime-block interval score was 0.3865 versus 0.3900 "
        "for pooling (lower is better). Its coverage fell from 55.0% to 51.7% while width rose from "
        "0.0139 to 0.0374. At 168 h the score also worsened. This holdout does not establish a general "
        "calibration improvement.",
        "The November 80% regime intervals had zero mean width on compact-ice cells at each horizon. "
        "At 72 h compact-ice coverage was 48.3% on 5,721 pixel observations and mixed-ice coverage was "
        "89.3% on 507. No valid forecast-classified open-water cells survived the paired mask. "
        "Calibration fitted in a period with many repeated compact-ice values does not capture all subsequent change. "
        "The full regime tables, bins and block summaries are available in the metric output.",
        "The seven consecutive November issue dates form one prespecified block. October supplies two calendar "
        "blocks including a partial block. Overlapping targets and spatial dependence preclude independent-pixel "
        "intervals. Reported differences are descriptive. No method was selected or refitted on November.",
        "## Next experiment",
        "Freeze a multi-season SIC-only replication with disjoint event windows and verified vintage availability. "
        "Estimate coverage and paired interval-score differences by season, regime and input age. For historical "
        "C1 route evaluation, obtain measured timestamped Weddell tracks, documented initial release and archived "
        "as-issued wind and near-surface currents with independent route verification. Keep 3 December reserved.",
    ]
    for name, paragraphs in (
        ("HISTORICAL_FORECAST_VERIFICATION", forecast),
        ("FORECAST_CALIBRATION_EVALUATION", calibration),
    ):
        (docs / (name + ".md")).write_text("\n\n".join(paragraphs) + "\n")


if __name__ == "__main__":
    render(OUT, ROOT / "docs")
