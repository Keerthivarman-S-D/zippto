"""Deployment-safe data availability check and one-time bootstrap initializer.

Supports three legitimate, zero-fabrication data sources in priority order:
  1. Already-built processed artifacts in ``data/processed/`` (instant startup).
  2. Local raw dataset in ``dataset/`` -> runs ``src.run_pipeline.run_all()`` once.
  3. Private storage URL configured via environment variables or Streamlit secrets:
       - ``ZIPPTO_PROCESSED_BUNDLE_URL``: ZIP containing the files from ``data/processed/``
       - ``ZIPPTO_DATASET_URL``: ZIP containing the raw files from ``dataset/``
       - ``ZIPPTO_DATA_AUTH_TOKEN`` (optional): Bearer token for private storage URLs.

Raw files in ``dataset/`` are never modified. No dummy or hardcoded fallback data is used.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Optional

from src.config import (
    EXPECTED_RAW_FILES,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    REQUIRED_PROCESSED_FILES,
    ensure_output_dirs,
)


@dataclass(frozen=True)
class DataStatus:
    """Structured result returned by ``ensure_data_ready()``."""

    ready: bool
    source: str  # "processed_cache" | "rebuilt_from_raw" | "downloaded_processed" | "downloaded_raw" | "missing"
    missing_processed: List[str] = field(default_factory=list)
    missing_raw: List[str] = field(default_factory=list)
    message: str = ""
    error_detail: str = ""


def get_missing_files(directory: Path, required_names: List[str]) -> List[str]:
    """Return required filenames that do not exist or are empty in ``directory``."""
    missing: List[str] = []
    for name in required_names:
        p = directory / name
        if not p.is_file() or p.stat().st_size == 0:
            missing.append(name)
    return missing


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    """Extract ZIP archive safely while preventing path-traversal (zip-slip)."""
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            member_path = (dest_dir / member.filename).resolve()
            if not str(member_path).startswith(str(dest_resolved) + os.sep) and member_path != dest_resolved:
                raise ValueError(f"Blocked unsafe ZIP member path: {member.filename}")
        zf.extractall(dest_dir)


def _download_file(url: str, dest: Path, auth_token: Optional[str] = None, timeout: int = 180) -> None:
    """Download a file from HTTPS/HTTP URL with optional Bearer auth header."""
    headers = {"User-Agent": "zippto-night-owl-dashboard/1.0"}
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp, dest.open("wb") as out:
        shutil.copyfileobj(resp, out)


def _copy_expected_files(extract_root: Path, target_dir: Path, expected_names: List[str]) -> List[str]:
    """Locate expected filenames anywhere inside ``extract_root`` and copy into ``target_dir``."""
    target_dir.mkdir(parents=True, exist_ok=True)
    # Index extracted files by basename (ignore __MACOSX junk)
    found: Dict[str, Path] = {}
    for p in extract_root.rglob("*"):
        if p.is_file() and "__MACOSX" not in p.parts and p.name in expected_names:
            found.setdefault(p.name, p)

    copied: List[str] = []
    for name in expected_names:
        src = found.get(name)
        if src is not None:
            dst = target_dir / name
            if not dst.exists() or dst.resolve() != src.resolve():
                shutil.copy2(src, dst)
            copied.append(name)
    return copied


def _read_config_value(key: str, secrets: Optional[Mapping[str, object]] = None) -> Optional[str]:
    """Read a deployment config key from env vars first, then optional Streamlit secrets."""
    val = os.environ.get(key)
    if val:
        return val.strip()
    if secrets is not None:
        try:
            s_val = secrets.get(key)
            if s_val:
                return str(s_val).strip()
        except Exception:
            pass
    return None


def ensure_data_ready(
    raw_dir: Path = RAW_DATA_DIR,
    processed_dir: Path = PROCESSED_DATA_DIR,
    secrets: Optional[Mapping[str, object]] = None,
    allow_rebuild: bool = True,
    allow_download: bool = True,
) -> DataStatus:
    """Verify required dashboard artifacts exist, initializing once from permitted sources."""
    processed_dir.mkdir(parents=True, exist_ok=True)

    # Mode 1: Fast path — all required processed artifacts already exist.
    missing_proc = get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES)
    if not missing_proc:
        return DataStatus(
            ready=True,
            source="processed_cache",
            message="All required processed analytical artifacts are present.",
        )

    # Mode 2: Local raw dataset exists -> rebuild processed artifacts once.
    missing_raw = get_missing_files(raw_dir, EXPECTED_RAW_FILES)
    if allow_rebuild and not missing_raw:
        try:
            from src.run_pipeline import run_all

            ensure_output_dirs()
            run_all()
        except Exception as exc:
            return DataStatus(
                ready=False,
                source="missing",
                missing_processed=get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES),
                missing_raw=[],
                message="Raw dataset was found, but rebuilding processed datasets failed.",
                error_detail=f"{type(exc).__name__}: {exc}",
            )
        still_missing = get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES)
        if not still_missing:
            return DataStatus(
                ready=True,
                source="rebuilt_from_raw",
                message="Processed datasets were built automatically from dataset/.",
            )
        return DataStatus(
            ready=False,
            source="missing",
            missing_processed=still_missing,
            missing_raw=[],
            message="Pipeline completed, but some required processed files are still missing.",
        )

    # Mode 3: Secrets / env-configured private storage URLs (never hardcoded).
    if allow_download:
        proc_url = _read_config_value("ZIPPTO_PROCESSED_BUNDLE_URL", secrets)
        raw_url = _read_config_value("ZIPPTO_DATASET_URL", secrets)
        auth_token = _read_config_value("ZIPPTO_DATA_AUTH_TOKEN", secrets)

        # 3a. Processed artifacts bundle (fastest on Streamlit Community Cloud)
        if proc_url:
            try:
                with tempfile.TemporaryDirectory(prefix="zippto_proc_") as tmp:
                    tmp_path = Path(tmp)
                    archive = tmp_path / "processed_bundle.zip"
                    extract_dir = tmp_path / "extracted"
                    _download_file(proc_url, archive, auth_token=auth_token)
                    _safe_extract_zip(archive, extract_dir)
                    _copy_expected_files(extract_dir, processed_dir, REQUIRED_PROCESSED_FILES)
            except (urllib.error.URLError, zipfile.BadZipFile, ValueError, OSError) as exc:
                return DataStatus(
                    ready=False,
                    source="missing",
                    missing_processed=get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES),
                    missing_raw=missing_raw,
                    message="Failed to fetch or extract ZIPPTO_PROCESSED_BUNDLE_URL.",
                    error_detail=f"{type(exc).__name__}: {exc}",
                )
            still_missing = get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES)
            if not still_missing:
                return DataStatus(
                    ready=True,
                    source="downloaded_processed",
                    message="Processed analytical artifacts loaded from configured private storage.",
                )
            return DataStatus(
                ready=False,
                source="missing",
                missing_processed=still_missing,
                missing_raw=missing_raw,
                message="Downloaded processed bundle did not contain all required dashboard files.",
            )

        # 3b. Raw dataset bundle -> download into raw_dir (read-only after extract) & rebuild once
        if raw_url and allow_rebuild:
            try:
                with tempfile.TemporaryDirectory(prefix="zippto_raw_") as tmp:
                    tmp_path = Path(tmp)
                    archive = tmp_path / "dataset_bundle.zip"
                    extract_dir = tmp_path / "extracted"
                    _download_file(raw_url, archive, auth_token=auth_token)
                    _safe_extract_zip(archive, extract_dir)
                    _copy_expected_files(extract_dir, raw_dir, EXPECTED_RAW_FILES)
                missing_raw_after = get_missing_files(raw_dir, EXPECTED_RAW_FILES)
                if missing_raw_after:
                    return DataStatus(
                        ready=False,
                        source="missing",
                        missing_processed=missing_proc,
                        missing_raw=missing_raw_after,
                        message="Downloaded dataset archive is missing expected raw files.",
                    )
                from src.run_pipeline import run_all

                run_all()
            except Exception as exc:
                return DataStatus(
                    ready=False,
                    source="missing",
                    missing_processed=get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES),
                    missing_raw=get_missing_files(raw_dir, EXPECTED_RAW_FILES),
                    message="Failed to download raw dataset or build processed artifacts.",
                    error_detail=f"{type(exc).__name__}: {exc}",
                )
            still_missing = get_missing_files(processed_dir, REQUIRED_PROCESSED_FILES)
            if not still_missing:
                return DataStatus(
                    ready=True,
                    source="downloaded_raw",
                    message="Raw dataset fetched from configured private storage and processed once.",
                )
            return DataStatus(
                ready=False,
                source="missing",
                missing_processed=still_missing,
                missing_raw=[],
                message="Pipeline completed after download, but required files remain missing.",
            )

    # Mode 4: Data unavailable — return clear diagnostic (no fake data, no silent fallback).
    return DataStatus(
        ready=False,
        source="missing",
        missing_processed=missing_proc,
        missing_raw=missing_raw,
        message=(
            "Required processed analytical artifacts are missing and neither the raw dataset "
            "nor a private storage URL (`ZIPPTO_PROCESSED_BUNDLE_URL` / `ZIPPTO_DATASET_URL`) "
            "is configured."
        ),
    )
