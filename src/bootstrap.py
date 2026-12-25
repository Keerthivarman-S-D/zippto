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
import re
import shutil
import tempfile
import urllib.error
import urllib.parse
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


def _extract_gdrive_file_id(url: str) -> Optional[str]:
    """Return the Google Drive file ID if ``url`` is a Google Drive file link, else None.

    Supports both common formats:
      - ``https://drive.google.com/file/d/<FILE_ID>/view`` (with optional query params)
      - ``https://drive.google.com/uc?export=download&id=<FILE_ID>`` (and ``open?id=``)
    """
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in {"drive.google.com", "drive.usercontent.google.com", "docs.google.com"}:
        return None

    m = re.search(r"/file/d/([a-zA-Z0-9_-]+)", parsed.path)
    if m:
        return m.group(1)

    qs = urllib.parse.parse_qs(parsed.query)
    if "id" in qs and qs["id"]:
        return qs["id"][0]

    return None


def _looks_like_html(path: Path) -> bool:
    """Return True if the start of ``path`` appears to be an HTML page instead of binary ZIP."""
    try:
        head = path.read_bytes()[:512].lstrip().lower()
    except OSError:
        return False
    return head.startswith((b"<!doctype html", b"<html", b"<!--")) or b"<html" in head or b"<body" in head


def _validate_zip_archive(zip_path: Path, source_url: str) -> None:
    """Verify downloaded file is a real ZIP before extraction; raise actionable error if not."""
    is_gdrive = _extract_gdrive_file_id(source_url) is not None
    if not zip_path.is_file() or zip_path.stat().st_size == 0:
        raise ValueError("Downloaded archive is empty (0 bytes). Verify the URL and file permissions.")

    if not zipfile.is_zipfile(zip_path):
        if _looks_like_html(zip_path):
            if is_gdrive:
                raise ValueError(
                    "Google Drive returned an HTML page instead of a ZIP file. "
                    "Make sure the file sharing permission is set to 'Anyone with the link' (Viewer), "
                    "the link points to the ZIP file itself (not a folder), and virus-scan confirmation is bypassed."
                )
            raise ValueError(
                "The configured URL returned an HTML page instead of a valid ZIP archive. "
                "Verify the link points directly to a publicly accessible ZIP file."
            )
        raise ValueError(
            "Downloaded file is not a valid or complete ZIP archive (malformed ZIP). "
            "Verify the uploaded bundle is intact and re-try."
        )


def _download_from_gdrive(file_id: str, dest: Path) -> None:
    """Download a Google Drive file reliably using ``gdown`` (handles large-file confirm tokens)."""
    try:
        import gdown
    except ImportError as exc:
        raise ImportError(
            "Package `gdown` is required for Google Drive downloads. Install it with `pip install gdown`."
        ) from exc

    try:
        result = gdown.download(id=file_id, output=str(dest), quiet=True)
    except Exception as exc:
        # Handle gdown DownloadError / FileURLRetrievalError with actionable sharing guidance
        if type(exc).__module__.startswith("gdown"):
            raise ValueError(
                "Google Drive download failed via gdown. Make sure the file sharing permission "
                "is set to 'Anyone with the link' (Viewer) and that the ID points to the ZIP file itself."
            ) from exc
        raise

    if result is None or not dest.is_file() or dest.stat().st_size == 0:
        raise ValueError(
            "Google Drive download failed via gdown. Confirm the file exists and is shared as "
            "'Anyone with the link' (Viewer) so it can be downloaded without login."
        )


def _download_file(url: str, dest: Path, auth_token: Optional[str] = None, timeout: int = 180) -> None:
    """Download a file from Google Drive (via gdown) or standard HTTP/HTTPS URL."""
    gdrive_id = _extract_gdrive_file_id(url)
    if gdrive_id:
        _download_from_gdrive(gdrive_id, dest)
        return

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
                    _validate_zip_archive(archive, proc_url)
                    _safe_extract_zip(archive, extract_dir)
                    _copy_expected_files(extract_dir, processed_dir, REQUIRED_PROCESSED_FILES)
            except (urllib.error.URLError, zipfile.BadZipFile, ValueError, OSError, ImportError) as exc:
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
                    _validate_zip_archive(archive, raw_url)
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
