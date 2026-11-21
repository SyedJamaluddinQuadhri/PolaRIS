from polaris.data import ROOT
from polaris.seaice_ml import train_archive_cnn

if __name__ == "__main__":
    report = train_archive_cnn(ROOT / "data/archive")
    print({lead: metrics["mae"] for lead, metrics in report["sic_by_lead_hours"].items()})
