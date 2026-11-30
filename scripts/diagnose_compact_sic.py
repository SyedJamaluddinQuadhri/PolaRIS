"""Audit the archived 72 h compact-ice radius using only the Phase 3 calibration dates."""

import json
from datetime import date, datetime, timedelta

import numpy as np

from polaris.calibration import sic_regime
from polaris.data import SourceTime, sha256, write_json
from polaris.forecast import empirical_radius
from polaris.issued_sic import choose_record
from scripts.multiseason_sic import OUT as DEST
from scripts.prepare_verification_sic import OUT


def diagnose():
    records = json.loads((OUT / "inputs.json").read_text())
    if records["cube_sha256"] != sha256(OUT / "inputs.npz"):
        raise ValueError("Vintage cube checksum mismatch")
    sources = [
        SourceTime(
            datetime.fromisoformat(r["end"]),
            datetime.fromisoformat(r["available"]) if r["available"] else None,
            "observation",
        )
        for r in records["records"]
    ]
    dates = [date.fromisoformat(r["day"]) for r in records["records"]]
    fitted = json.loads((OUT / "fits.json").read_text())["72"]
    with np.load(OUT / "inputs.npz") as cube:
        sic = cube["sic"]
    rows = []
    for time in fitted["issues"]:
        issue = datetime.fromisoformat(time)
        source = choose_record(sources, issue)
        if source is None:
            raise ValueError("Missing frozen calibration origin")
        truth = sic[dates.index(issue.date() + timedelta(days=3))]
        mask = (sic_regime(sic[source]) == 2) & np.isfinite(truth)
        errors = np.abs((truth - sic[source])[mask])
        rows.append(
            {
                "issue": time,
                "cells": len(errors),
                "exactly_zero": int(np.sum(errors == 0)),
                "q80": empirical_radius(errors, 0.8),
            }
        )
    radius = empirical_radius(np.array([r["q80"] for r in rows]), 0.8)
    if radius != fitted["parameters"]["0.8"]["regime_block"]["compact"]["radius"]:
        raise ValueError("Failed to reproduce compact radius")
    return {
        "horizon_hours": 72,
        "category": "STRICT HISTORICAL REPLAY",
        "partition": "calibration",
        "issues": rows,
        "radius": radius,
    }


if __name__ == "__main__":
    write_json(DEST / "november_fit_diagnostic.json", diagnose())
