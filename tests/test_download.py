from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from metropt_pipeline.download import CSV_FILENAME, download_dataset


def make_archive(member_name: str, contents: bytes) -> bytes:
    archive_bytes = BytesIO()
    with ZipFile(archive_bytes, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(member_name, contents)
    return archive_bytes.getvalue()


def test_download_extracts_only_expected_csv(tmp_path: Path) -> None:
    payload = make_archive(f"nested/{CSV_FILENAME}", b"timestamp,TP2\n2020-01-01,1.2\n")
    response = BytesIO(payload)

    with patch("metropt_pipeline.download.urlopen", return_value=response):
        csv_path = download_dataset(tmp_path, url="https://example.test/dataset.zip")

    assert csv_path == tmp_path / CSV_FILENAME
    assert csv_path.read_bytes() == b"timestamp,TP2\n2020-01-01,1.2\n"
    assert sorted(path.name for path in tmp_path.iterdir()) == [CSV_FILENAME]


def test_download_reports_missing_csv_and_cleans_temporary_archive(tmp_path: Path) -> None:
    payload = make_archive("unrelated.txt", b"not the dataset")
    response = BytesIO(payload)

    with (
        patch("metropt_pipeline.download.urlopen", return_value=response),
        pytest.raises(FileNotFoundError, match="Expected one"),
    ):
        download_dataset(tmp_path, url="https://example.test/dataset.zip")

    assert list(tmp_path.iterdir()) == []
