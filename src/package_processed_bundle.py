"""Create a clean processed-data bundle ZIP for private Streamlit Cloud storage.

Does NOT include any raw dataset files from dataset/.
Upload the resulting ZIP to private cloud storage (e.g. S3, GCS, Cloudflare R2,
or a private GitHub Release) and point Streamlit secrets to its URL:
    ZIPPTO_PROCESSED_BUNDLE_URL = "https://..."
    ZIPPTO_DATA_AUTH_TOKEN = "..."   # optional Bearer token
"""
from __future__ import annotations

import zipfile
from pathlib import Path

from src.config import PROCESSED_DATA_DIR, PROJECT_ROOT, REQUIRED_PROCESSED_FILES


def build_processed_bundle(out_path: Path | None = None) -> Path:
    bundle_path = out_path or (PROJECT_ROOT / "processed_bundle.zip")
    missing = [f for f in REQUIRED_PROCESSED_FILES if not (PROCESSED_DATA_DIR / f).is_file()]
    if missing:
        raise FileNotFoundError(
            "Run `python -m src.run_pipeline` first. Missing processed files: "
            + ", ".join(missing)
        )

    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in REQUIRED_PROCESSED_FILES:
            zf.write(PROCESSED_DATA_DIR / name, arcname=name)

    size_mb = bundle_path.stat().st_size / (1024 * 1024)
    print(f"Created {bundle_path} ({size_mb:.2f} MB, {len(REQUIRED_PROCESSED_FILES)} files)")
    return bundle_path


if __name__ == "__main__":
    build_processed_bundle()
