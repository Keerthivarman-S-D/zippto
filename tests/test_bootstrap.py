"""Automated tests for deployment-safe data bootstrap and missing-data handling."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from src import bootstrap, config


def test_required_processed_files_cover_dashboard_artifacts():
    for required in [
        "delivered_orders.parquet",
        "store_nights.parquet",
        "zippto.duckdb",
        "cost_params.json",
        "business_answers.csv",
        "cleaning_diagnostics.json",
    ]:
        assert required in config.REQUIRED_PROCESSED_FILES


def test_ensure_data_ready_reports_missing_without_fabricating(tmp_path: Path):
    empty_raw = tmp_path / "raw"
    empty_proc = tmp_path / "processed"
    status = bootstrap.ensure_data_ready(
        raw_dir=empty_raw,
        processed_dir=empty_proc,
        secrets={},
        allow_rebuild=False,
        allow_download=False,
    )
    assert status.ready is False
    assert status.source == "missing"
    assert "delivered_orders.parquet" in status.missing_processed
    assert "zippto.duckdb" in status.missing_processed
    assert "cost_params.json" in status.missing_processed


def test_ensure_data_ready_uses_existing_processed_cache(tmp_path: Path):
    proc = tmp_path / "processed"
    proc.mkdir()
    for name in config.REQUIRED_PROCESSED_FILES:
        (proc / name).write_text("ok", encoding="utf-8")

    status = bootstrap.ensure_data_ready(
        raw_dir=tmp_path / "missing_raw",
        processed_dir=proc,
        allow_rebuild=False,
        allow_download=False,
    )
    assert status.ready is True
    assert status.source == "processed_cache"
    assert status.missing_processed == []


def test_safe_extract_blocks_zip_slip(tmp_path: Path):
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside.txt", "blocked")

    with pytest.raises(ValueError, match="Blocked unsafe ZIP member path"):
        bootstrap._safe_extract_zip(evil_zip, tmp_path / "extract")


def test_ensure_data_ready_downloads_processed_bundle(tmp_path: Path):
    # Build a valid synthetic test zip containing all required filenames
    bundle_zip = tmp_path / "processed_bundle.zip"
    with zipfile.ZipFile(bundle_zip, "w") as zf:
        for name in config.REQUIRED_PROCESSED_FILES:
            zf.writestr(f"nested/{name}", "placeholder-for-test")

    proc_out = tmp_path / "out_processed"
    file_url = bundle_zip.resolve().as_uri()
    status = bootstrap.ensure_data_ready(
        raw_dir=tmp_path / "no_raw",
        processed_dir=proc_out,
        secrets={"ZIPPTO_PROCESSED_BUNDLE_URL": file_url},
        allow_rebuild=False,
        allow_download=True,
    )
    assert status.ready is True
    assert status.source == "downloaded_processed"
    for name in config.REQUIRED_PROCESSED_FILES:
        assert (proc_out / name).is_file()


def test_load_cost_sheet_falls_back_to_processed_cost_params(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DATA_DIR", tmp_path / "no_raw")
    monkeypatch.setattr(config, "PROCESSED_DATA_DIR", tmp_path / "proc")
    (tmp_path / "proc").mkdir()
    payload = {
        "gross_margin_on_goods": 0.22,
        "packaging_cost_per_order": 7.0,
        "night_store_cost_per_store_per_night_inr": 2300.0,
    }
    (tmp_path / "proc" / "cost_params.json").write_text(json.dumps(payload), encoding="utf-8")
    loaded = config.load_cost_sheet()
    assert loaded["gross_margin_on_goods"] == 0.22
    assert loaded["packaging_cost_per_order"] == 7.0


@pytest.mark.parametrize(
    "url,expected_id",
    [
        ("https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view", "1AbCdEfGhIjKlMnOp"),
        ("https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view?usp=sharing", "1AbCdEfGhIjKlMnOp"),
        ("https://drive.google.com/uc?export=download&id=1XyZ_98765-abc", "1XyZ_98765-abc"),
        ("https://drive.google.com/open?id=1OpenIdTest123", "1OpenIdTest123"),
        ("https://example.com/processed_bundle.zip", None),
        ("https://s3.amazonaws.com/bucket/processed_bundle.zip?id=notdrive", None),
    ],
)
def test_extract_gdrive_file_id(url: str, expected_id: str | None):
    assert bootstrap._extract_gdrive_file_id(url) == expected_id


def test_gdrive_successful_download_via_gdown(tmp_path: Path, monkeypatch):
    import sys
    import types

    calls: list[tuple[str | None, str | None]] = []

    def fake_download(id: str | None = None, output: str | None = None, quiet: bool = True):
        calls.append((id, output))
        assert output is not None
        with zipfile.ZipFile(output, "w") as zf:
            for name in config.REQUIRED_PROCESSED_FILES:
                zf.writestr(name, "valid-test-content")
        return output

    fake_gdown = types.SimpleNamespace(download=fake_download)
    monkeypatch.setitem(sys.modules, "gdown", fake_gdown)

    gdrive_url = "https://drive.google.com/file/d/1TestFileIdABC/view?usp=sharing"
    proc_out = tmp_path / "gdrive_proc"
    status = bootstrap.ensure_data_ready(
        raw_dir=tmp_path / "no_raw",
        processed_dir=proc_out,
        secrets={"ZIPPTO_PROCESSED_BUNDLE_URL": gdrive_url},
        allow_rebuild=False,
        allow_download=True,
    )
    assert status.ready is True
    assert status.source == "downloaded_processed"
    assert len(calls) == 1
    assert calls[0][0] == "1TestFileIdABC"
    for name in config.REQUIRED_PROCESSED_FILES:
        assert (proc_out / name).is_file()


def test_gdrive_html_response_shows_public_access_error(tmp_path: Path, monkeypatch):
    import sys
    import types

    def fake_html_download(id: str | None = None, output: str | None = None, quiet: bool = True):
        assert output is not None
        Path(output).write_text("<!DOCTYPE html><html><body>Google Drive sign in</body></html>", encoding="utf-8")
        return output

    monkeypatch.setitem(sys.modules, "gdown", types.SimpleNamespace(download=fake_html_download))

    status = bootstrap.ensure_data_ready(
        raw_dir=tmp_path / "no_raw",
        processed_dir=tmp_path / "proc_html",
        secrets={"ZIPPTO_PROCESSED_BUNDLE_URL": "https://drive.google.com/uc?export=download&id=1HtmlErr"},
        allow_rebuild=False,
        allow_download=True,
    )
    assert status.ready is False
    assert status.source == "missing"
    assert "Anyone with the link" in status.error_detail
    assert "HTML" in status.error_detail


def test_malformed_zip_response_rejected(tmp_path: Path):
    bad_zip = tmp_path / "corrupt.zip"
    bad_zip.write_bytes(b"NOT_A_VALID_ZIP_BINARY_PAYLOAD_1234567890")

    status = bootstrap.ensure_data_ready(
        raw_dir=tmp_path / "no_raw",
        processed_dir=tmp_path / "proc_bad",
        secrets={"ZIPPTO_PROCESSED_BUNDLE_URL": bad_zip.resolve().as_uri()},
        allow_rebuild=False,
        allow_download=True,
    )
    assert status.ready is False
    assert status.source == "missing"
    assert "not a valid or complete ZIP" in status.error_detail

