from __future__ import annotations

import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _launch_chromium(p):  # type: ignore[no-untyped-def]
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        for exe in (
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        ):
            if Path(exe).exists():
                return p.chromium.launch(headless=True, executable_path=exe)
        raise


def main() -> None:
    port = _free_port()
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "source.labmotive.api:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        url = f"http://127.0.0.1:{port}"
        for _ in range(40):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    break
            except OSError:
                time.sleep(0.2)

        with sync_playwright() as p:
            browser = _launch_chromium(p)
            page = browser.new_page(viewport={"width": 1360, "height": 960})
            console_errors: list[str] = []
            page_errors: list[str] = []
            page.on(
                "console",
                lambda m: console_errors.append(m.text) if m.type == "error" else None,
            )
            page.on("pageerror", lambda e: page_errors.append(str(e)))

            page.goto(url, wait_until="networkidle")
            page.wait_for_selector("#book-table tbody tr", timeout=15000)
            page.wait_for_selector("#replay-chart svg", timeout=15000)
            page.click("#book-btn")
            page.wait_for_function(
                "document.getElementById('book-msg').innerText.includes('BK-')",
                timeout=10000,
            )

            rows = page.locator("#book-table tbody tr").count()
            svgs = page.locator("svg.main-svg").count()
            assert rows >= 5, f"Expected booking rows, got {rows}"
            assert svgs >= 2, f"Expected Plotly SVG charts, got {svgs}"
            assert len(console_errors) == 0, f"Console errors: {console_errors}"
            assert len(page_errors) == 0, f"Page errors: {page_errors}"

            page.screenshot(path=str(ROOT / "reports" / "ui_dashboard.png"), full_page=True)
            browser.close()
            print(
                f"E2E smoke PASSED: booking_rows={rows}, plotly_svgs={svgs}, "
                f"console_errors=0, page_errors=0"
            )
    finally:
        proc.terminate()
        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
