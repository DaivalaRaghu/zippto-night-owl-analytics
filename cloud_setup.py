from pathlib import Path
import urllib.request
import tempfile
import zipfile
import subprocess
import sys
import shutil

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

DATASET_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/"
    "1797833337810-zippto_night_owl_v1.1.zip"
)

REQUIRED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv"
]


def prepare_data():

    RAW.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)

    if not all((RAW / f).exists() for f in REQUIRED_FILES):

        print("Downloading Zippto dataset...")

        with tempfile.TemporaryDirectory() as temp:

            archive = Path(temp) / "dataset.zip"

            urllib.request.urlretrieve(DATASET_URL, archive)

            with zipfile.ZipFile(archive) as z:

                for member in z.infolist():

                    name = Path(member.filename).name

                    if name in REQUIRED_FILES:

                        with z.open(member) as source:
                            with open(RAW / name, "wb") as target:
                                shutil.copyfileobj(source, target)

    if not all((RAW / f).exists() for f in REQUIRED_FILES):
        raise RuntimeError("Required dataset files are missing.")

    if not all((PROCESSED / f).exists() for f in [
        "clean_orders.csv",
        "store_nights.csv",
        "audit.json"
    ]):

        for script in [
            "clean_data.py",
            "analyze.py",
            "experiment.py",
            "bonus.py"
        ]:

            print(f"Running {script}...")

            subprocess.run(
                [sys.executable, str(ROOT / script)],
                cwd=ROOT,
                check=True
            )

    print("Dataset ready.")


if __name__ == "__main__":
    prepare_data()