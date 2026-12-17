"""Optional HTML-to-PDF export via a locally installed Chromium browser.

The core project has no third-party dependencies.  PDF export is best-effort:
it uses Microsoft Edge, Google Chrome or Chromium if one is already installed.
If no browser is found the caller can still ship the self-contained HTML paper
and print it manually.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class PdfExportError(RuntimeError):
    """Raised when a PDF cannot be produced."""


def _candidate_paths() -> list[Path]:
    candidates: list[Path] = []
    env = os.environ.get("PERSONA_PAPER_BROWSER")
    if env:
        candidates.append(Path(env).expanduser())
    if sys.platform.startswith("win"):
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        program_files_x86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        candidates.extend(
            [
                program_files_x86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
                program_files / "Microsoft" / "Edge" / "Application" / "msedge.exe",
                program_files / "Google" / "Chrome" / "Application" / "chrome.exe",
                program_files_x86 / "Google" / "Chrome" / "Application" / "chrome.exe",
                local_app / "Google" / "Chrome" / "Application" / "chrome.exe",
            ]
        )
    elif sys.platform == "darwin":
        candidates.extend(
            [
                Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
            ]
        )
    else:
        for name in (
            "google-chrome",
            "google-chrome-stable",
            "microsoft-edge",
            "microsoft-edge-stable",
            "chromium",
            "chromium-browser",
        ):
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))
    return candidates


def find_browser() -> str | None:
    """Return a Chromium-based browser executable, or ``None``."""

    env = os.environ.get("PERSONA_PAPER_BROWSER")
    if env:
        path = Path(env).expanduser()
        if path.is_file():
            return str(path)
        found = shutil.which(env)
        if found:
            return found
    for candidate in _candidate_paths():
        try:
            if candidate.is_file():
                return str(candidate)
        except OSError:
            continue
    return None


def export_pdf(
    html_path: str | Path,
    pdf_path: str | Path,
    *,
    browser: str | None = None,
    timeout: int = 180,
) -> Path:
    """Print a self-contained HTML file to PDF using headless Chromium."""

    html_path = Path(html_path).expanduser().resolve()
    pdf_path = Path(pdf_path).expanduser().resolve()
    if not html_path.is_file():
        raise PdfExportError(f"HTML file not found: {html_path}")
    executable = browser or find_browser()
    if not executable:
        raise PdfExportError(
            "no Chromium-based browser found. Install Microsoft Edge or Google Chrome, "
            "or set PERSONA_PAPER_BROWSER to the browser executable."
        )
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        try:
            pdf_path.unlink()
        except OSError as exc:
            raise PdfExportError(f"could not replace existing PDF {pdf_path}: {exc}") from exc
    profile_dir = tempfile.mkdtemp(prefix="author-persona-pdf-")
    try:
        command = [
            executable,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--disable-extensions",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile_dir}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        try:
            completed = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise PdfExportError(f"browser executable not found: {executable}") from exc
        except subprocess.TimeoutExpired as exc:
            raise PdfExportError(f"PDF export timed out after {timeout}s") from exc
        except OSError as exc:
            raise PdfExportError(f"could not start browser for PDF export: {exc}") from exc
    finally:
        # On Windows, child browser processes can briefly hold files in the
        # throw-away profile directory after the main process exits.  Cleanup
        # must be best-effort and must never mask the real export outcome.
        shutil.rmtree(profile_dir, ignore_errors=True)
    if completed.returncode != 0:
        stderr = (completed.stderr or completed.stdout or "").strip()
        raise PdfExportError(
            f"browser exited with code {completed.returncode} while printing PDF"
            + (f": {stderr[-500:]}" if stderr else "")
        )
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        raise PdfExportError(
            "browser finished but produced no PDF; this browser build may not support "
            "--print-to-pdf/--no-pdf-header-footer"
        )
    return pdf_path
