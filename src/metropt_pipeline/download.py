"""Download the MetroPT-3 CSV without extracting unrelated archive files."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

DATASET_URL = "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip"
CSV_FILENAME = "MetroPT3(AirCompressor).csv"


def download_dataset(output_dir: Path, url: str = DATASET_URL) -> Path:
    """Download and extract the dataset CSV into ``output_dir``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / CSV_FILENAME
    archive_path: Path | None = None
    extracted_path: Path | None = None

    try:
        with NamedTemporaryFile(dir=output_dir, suffix=".zip", delete=False) as archive_file:
            archive_path = Path(archive_file.name)
            with urlopen(url, timeout=120) as response:
                shutil.copyfileobj(response, archive_file)

        with ZipFile(archive_path) as archive:
            matches = [
                member
                for member in archive.infolist()
                if PurePosixPath(member.filename).name == CSV_FILENAME
            ]
            if len(matches) != 1:
                raise FileNotFoundError(
                    f"Expected one {CSV_FILENAME!r} in the UCI archive; found {len(matches)}."
                )

            with NamedTemporaryFile(
                dir=output_dir,
                suffix=".csv.part",
                delete=False,
            ) as extracted_file:
                extracted_path = Path(extracted_file.name)
                with archive.open(matches[0]) as source:
                    shutil.copyfileobj(source, extracted_file)

        if extracted_path.stat().st_size == 0:
            raise ValueError(f"The downloaded {CSV_FILENAME} is empty.")

        extracted_path.replace(csv_path)
        return csv_path
    finally:
        if archive_path is not None:
            archive_path.unlink(missing_ok=True)
        if extracted_path is not None:
            extracted_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download the MetroPT-3 dataset.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory for the raw CSV (default: data/raw).",
    )
    args = parser.parse_args()

    csv_path = download_dataset(args.output_dir)
    print(f"Dataset downloaded to {csv_path}")


if __name__ == "__main__":
    main()
