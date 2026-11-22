from polaris.evaluate import synthetic_report

if __name__ == "__main__":
    results = synthetic_report()
    for label, metrics in results["variants"].items():
        print(label, metrics)
