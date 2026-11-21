from polaris.evaluate import synthetic_report
from polaris.scenarios import write_fixture

if __name__ == "__main__":
    write_fixture()
    results = synthetic_report()
    for label, metrics in results["variants"].items():
        print(label, metrics)
