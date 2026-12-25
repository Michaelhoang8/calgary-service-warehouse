"""Real browser acceptance checks and explicitly automated visual evidence."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", default="msedge")
    parser.add_argument("--no-record", action="store_true")
    args = parser.parse_args()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    url = f"http://127.0.0.1:{port}/web/"
    checks = []
    screenshots = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append({"check": name, "passed": True})

    try:
        for attempt in range(50):
            try:
                urlopen(url, timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)
        with tempfile.TemporaryDirectory(prefix="calgary-browser-") as temporary:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    **({} if args.browser == "chromium" else {"channel": args.browser})
                )
                options = {
                    "viewport": {"width": 1440, "height": 1050},
                    "device_scale_factor": 1,
                }
                if not args.no_record:
                    options.update(
                        record_video_dir=temporary,
                        record_video_size={"width": 1440, "height": 1050},
                    )
                context = browser.new_context(**options)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(url)
                page.wait_for_selector("#service-rows tr")
                page.wait_for_timeout(450)

                def capture(name):
                    page.wait_for_timeout(450 if args.no_record else 1800)
                    if not args.no_record:
                        path = ROOT / "runtime/screenshots" / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=str(path), full_page=False)
                        screenshots.append(
                            {
                                "file": name,
                                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            }
                        )

                check(
                    "All485719accepted source requests are shown",
                    "485,719" in page.locator("#totals").inner_text(),
                )
                check(
                    "Initial view retains readable completed animation and top navigation",
                    page.evaluate("window.scrollY") == 0
                    and page.locator("#operations").evaluate(
                        "(e)=>Number(getComputedStyle(e).opacity)"
                    )
                    == 1,
                )
                check(
                    "Service table initially limits rendering to25rows",
                    page.locator("#service-rows tr").count() == 25,
                )
                capture("operations.png")
                page.locator("#search").fill("Parks - Tree Concern - GIS")
                check(
                    "Service search isolates one real service",
                    page.locator("#service-rows tr").count() == 1
                    and "16,204" in page.locator("#service-rows").inner_text(),
                )
                page.locator("[data-service]").first.click()
                check(
                    "Detail drawer exposes actual unknown denominator and observed median",
                    "139 can’t be told"
                    in page.locator("#detail-content").inner_text()
                    and "7.0 days" in page.locator("#detail-content").inner_text(),
                )
                capture("service-detail.png")
                page.keyboard.press("Escape")
                check(
                    "Escape closes native dialog",
                    not page.locator("#service-detail").is_visible(),
                )
                page.locator("#month").select_option("2025-06-01")
                page.reload()
                check(
                    "Filters survive reload through URL state",
                    page.locator("#search").input_value()
                    == "Parks - Tree Concern - GIS"
                    and page.locator("#month").input_value() == "2025-06-01",
                )
                with page.expect_download() as pending:
                    page.locator("#download").click()
                target = Path(temporary) / "selection.csv"
                pending.value.save_as(str(target))
                selected = list(csv.DictReader(target.open(encoding="utf-8")))
                check(
                    "CSV export respects service and month filters",
                    len(selected) == 1
                    and selected[0]["request_month"] == "2025-06-01"
                    and selected[0]["service_name"] == "Parks - Tree Concern - GIS",
                )
                capture("filtered-month.png")
                page.locator("#search").fill("no matching public service123")
                check(
                    "Empty selection shows explicit no-results state",
                    "Nothing matches" in page.locator("#service-rows").inner_text(),
                )
                page.locator("#search").fill("")
                page.locator("#month").select_option("all")
                page.locator("[data-view=quality]").click()
                check(
                    "Real unknown-status and status-date counts stay visible",
                    "4,075" in page.locator("#quality-bars").inner_text()
                    and "1,105" in page.locator("#quality-bars").inner_text(),
                )
                check(
                    "Actual public snapshot quarantine is explicitly zero",
                    "0 records were too broken"
                    in page.locator("#quarantine-summary").inner_text(),
                )
                capture("data-quality.png")
                page.locator("[data-view=lineage]").click()
                page.wait_for_timeout(300)
                page.locator(
                    '[data-node="model.calgary_service_warehouse.fct_requests"]'
                ).click()
                check(
                    "Fact lineage shows its actual staging dependency",
                    "stg_requests" in page.locator("#lineage-detail").inner_text(),
                )
                check(
                    "Actual dbt graph has8dependency paths",
                    page.locator(".lineage-edges path").count() == 8,
                )
                capture("model-lineage.png")
                page.locator("[data-view=recovery]").click()
                expected_checks = json.loads(
                    (ROOT / "reports/recovery-validation.json").read_text(
                        encoding="utf-8"
                    )
                )["checks_passed"]
                check(
                    "Recovery view shows all executed integration checks",
                    page.locator(".check-row").count() == expected_checks,
                )
                capture("recovery-checks.png")
                page.get_by_role("link", name="Take a number").click()
                page.locator("#see").click()
                check(
                    "The take-a-number page opens and shows what happened",
                    page.locator("#c").inner_text() == "91",
                )
                capture("ticket.png")
                video = page.video
                context.close()
                mobile = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    device_scale_factor=1,
                    is_mobile=True,
                    has_touch=True,
                )
                page = mobile.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(url)
                page.wait_for_timeout(450)
                check(
                    "Mobile page has no horizontal page overflow",
                    page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
                )
                capture("mobile-review.png")
                page.locator("#search").fill("Parks - Tree Concern - GIS")
                page.locator("[data-service]").first.click()
                check(
                    "Mobile native detail drawer stays within viewport",
                    page.locator("#service-detail").bounding_box()["width"] <= 390,
                )
                capture("mobile-service.png")
                mobile.close()
                browser.close()
                check("No JavaScript exceptions", not errors)
                if not args.no_record:
                    destination = ROOT / "runtime/recordings/walkthrough.mp4"
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(
                        [
                            "ffmpeg",
                            "-y",
                            "-i",
                            str(video.path()),
                            "-an",
                            "-c:v",
                            "libx264",
                            "-preset",
                            "fast",
                            "-crf",
                            "24",
                            "-pix_fmt",
                            "yuv420p",
                            "-movflags",
                            "+faststart",
                            str(destination),
                        ],
                        check=True,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            evidence = {
                "verified_at_utc": datetime.now(timezone.utc).isoformat(),
                "browser": args.browser,
                "checks": checks,
                "checks_passed": len(checks),
                "page_errors": errors,
                "screenshots": screenshots,
            }
            if not args.no_record:
                (ROOT / "runtime/browser-validation.json").write_text(
                    json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
                )
            print(
                json.dumps(
                    {
                        "checks_passed": len(checks),
                        "page_errors": errors,
                        "screenshots": len(screenshots),
                    }
                )
            )
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
