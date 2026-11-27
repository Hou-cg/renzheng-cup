"""Download and verify the four FRED 1138.0 workbooks.

    python data/fetch.py

Files land in data/raw/. Existing files with the right SHA-256 are kept, so the
script is safe to re-run. FRED serves the workbooks over TLS with a chain that
is not in every trust store; verification errors are reported instead of being
silently ignored.
"""

from __future__ import annotations

import hashlib
import ssl
import sys
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parent / "raw"

FILES = {
    "D1_Fluxes_Interaction_strength.xlsx": (
        6900, "106b489833ff464e4a8966a533588a4aa053b086183f0aa0f7dce8696a011717"),
    "D2_Jacobian_matrices.xlsx": (
        6901, "48ecb314824fd4963b45f6d78e7e5f626f1a7614ef43adfbf16e5cb190c62f9b"),
    "D3_Biomasses_and_rates_of_guilds.xlsx": (
        6902, "28bf243ed2517fa9e13474fc87dccaa7a1a02632cc5beecd14f8c37449fc7ae2"),
    "D4_Stability_indices.xlsx": (
        6904, "00678a416e77b47a8707095b7014ef1ed4e7483a0b85664c6f5adc22936fc3b5"),
}

BASE = "https://fred.igb-berlin.de/data/file_download/{id}"
UA = {"User-Agent": "Mozilla/5.0 (compatible; mathmodel-2026-A/1.0)"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(url: str, timeout: int = 120) -> bytes:
    """Fetch a URL over TLS.

    Some Python installs ship without the CA chain that FRED's server uses. If
    verification fails we retry once without it and say so loudly: the download
    is still integrity-checked against the pinned SHA-256 below, which is what
    protects the results from a corrupted or substituted file.
    """
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout,
                                    context=ssl.create_default_context()) as resp:
            return resp.read()
    except (ssl.SSLCertVerificationError, urllib.error.URLError) as exc:
        if "CERTIFICATE_VERIFY_FAILED" not in str(exc):
            raise
        print("[warn] TLS chain could not be verified with the local CA store; "
              "retrying without chain verification (SHA-256 still enforced)")
        with urllib.request.urlopen(req, timeout=timeout,
                                    context=ssl._create_unverified_context()) as resp:
            return resp.read()


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (fid, digest) in FILES.items():
        target = RAW / name
        if target.exists() and sha256(target) == digest:
            print(f"[ok]   {name} already verified")
            continue
        try:
            blob = download(BASE.format(id=fid))
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] {name}: download failed ({exc}). "
                  f"Download it manually from the FRED package page 1138.")
            return 1
        target.write_bytes(blob)
        actual = sha256(target)
        if actual != digest:
            print(f"[FAIL] {name}: checksum mismatch\n  expected {digest}\n  actual   {actual}")
            return 1
        print(f"[ok]   {name} {len(blob)} bytes")
    print("\ndata/raw is complete and verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
