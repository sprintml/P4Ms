"""Check the page's figure animations in headless Chrome and save screenshots.

Serves the page with Python's built-in web server, then:
- for each animated figure, at desktop and phone width: checks that it plays when scrolled into view and plays
  again after leaving the screen and coming back, and saves screenshots at the start, middle and end;
- with "reduce motion" on: checks that nothing is hidden or moving, and that the plots are still the SVGs;
- with JavaScript off: checks that the plots show as PNGs and the pipeline shows in full;
- checks that the browser console shows no errors from the page.

Run it from the webpage project, with a Python that has Playwright:

    uv run --with playwright --with typer python tools/check_animations.py --site-dir . --out-dir <folder for screenshots>
"""

import contextlib
import http.server
import socket
import subprocess
import sys
import time
from collections.abc import Iterator, MutableSequence
from pathlib import Path
from typing import Annotated

import typer
from playwright.sync_api import Browser, ElementHandle, Page, Response, sync_playwright

FIGURE_SELECTOR = "figure[data-animated], figure[data-animated-svg]"
PLOT_SVG_SELECTOR = "figure[data-animated-svg] svg.plot-svg"
PLOT_COUNT = 4
PIPELINE_BOX_COUNT = 7
VIEWPORT_BY_NAME = {"desktop": {"width": 1280, "height": 800}, "phone": {"width": 375, "height": 740}}
FIRST_SHOT_S = 0.1  # the "start" screenshot, just after the figure starts playing
LAST_SHOT_EXTRA_S = 0.4  # the "end" screenshot waits this long after the last part stops
WAIT_MS = 5_000
SERVER_START_S = 0.5

# JavaScript run in the page. Each takes the figure element.
JS_IS_PLAYING = "f => f.classList.contains('is-playing')"
JS_NOT_PLAYING = "f => !f.classList.contains('is-playing')"
JS_IS_READY = "f => f.classList.contains('anim-ready')"
JS_LONGEST_ANIMATION_MS = (
    "f => Math.max(0, ...f.getAnimations({subtree: true}).map(a => a.effect.getComputedTiming().endTime))"
)
JS_RUNNING_ANIMATIONS = "f => f.getAnimations({subtree: true}).filter(a => a.playState === 'running').length"
# Scroll so the figure's top sits a screen below the window: the figure has fully left the screen.
JS_SCROLL_AWAY = "f => window.scrollTo(0, f.getBoundingClientRect().top + window.scrollY - window.innerHeight - 50)"
JS_FIGURE_NAME = "f => f.dataset.animatedSvg ? f.dataset.animatedSvg.split('/').pop().replace('.svg', '') : 'pipeline'"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def serve(site_dir: Path) -> Iterator[str]:
    """Serve site_dir on a free local port and yield the page's address."""
    port = free_port()
    command = [sys.executable, "-m", http.server.__name__, str(port), "--bind", "127.0.0.1"]
    server = subprocess.Popen(command, cwd=site_dir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(SERVER_START_S)
        yield f"http://127.0.0.1:{port}/index.html"
    finally:
        server.terminate()


def report(failures: MutableSequence[str], passed: bool, message: str) -> None:
    print(f"{'PASS' if passed else 'FAIL'}  {message}")
    if not passed:
        failures.append(message)


def watch_console(page: Page, origin: str, failures: MutableSequence[str]) -> None:
    """Fail on page errors and on failed requests to the page itself; only note failures of outside resources."""
    page.on("pageerror", lambda error: report(failures, False, f"page error: {error}"))
    page.on(
        "console",
        lambda message: message.type == "error" and report(failures, False, f"console error: {message.text}"),
    )

    def on_response(response: Response) -> None:
        if response.status >= 400:
            local = response.url.startswith(origin)
            print(f"{'FAIL' if local else 'NOTE'}  HTTP {response.status} for {response.url}")
            if local:
                failures.append(f"HTTP {response.status} for {response.url}")

    page.on("response", on_response)


def check_figure(page: Page, figure: ElementHandle, *, shot_prefix: Path, failures: MutableSequence[str]) -> None:
    """Scroll the figure in, take start, middle and end screenshots, then scroll away and back to see it replay."""
    name = page.evaluate(JS_FIGURE_NAME, figure)
    page.evaluate("f => f.scrollIntoView({block: 'center'})", figure)
    page.wait_for_function(JS_IS_PLAYING, arg=figure, timeout=WAIT_MS)
    started = time.monotonic()
    longest_s = page.evaluate(JS_LONGEST_ANIMATION_MS, figure) / 1000
    report(failures, longest_s > 0, f"{shot_prefix.name} {name}: plays when scrolled in ({longest_s:.1f} s)")
    for label, at_s in (("start", FIRST_SHOT_S), ("middle", longest_s / 2), ("end", longest_s + LAST_SHOT_EXTRA_S)):
        time.sleep(max(0.0, at_s - (time.monotonic() - started)))
        figure.screenshot(path=str(shot_prefix.with_name(f"{shot_prefix.name}_{name}_{label}.png")))
    page.evaluate(JS_SCROLL_AWAY, figure)
    page.wait_for_function(JS_NOT_PLAYING, arg=figure, timeout=WAIT_MS)
    page.evaluate("f => f.scrollIntoView({block: 'center'})", figure)
    page.wait_for_function(JS_IS_PLAYING, arg=figure, timeout=WAIT_MS)
    running = page.evaluate(JS_RUNNING_ANIMATIONS, figure)
    report(failures, running > 0, f"{shot_prefix.name} {name}: plays again after scrolling away and back")


def check_motion(browser: Browser, url: str, out_dir: Path, failures: MutableSequence[str]) -> None:
    for viewport_name, viewport in VIEWPORT_BY_NAME.items():
        page = browser.new_page(viewport=viewport)
        watch_console(page, url.rsplit("/", 1)[0], failures)
        page.goto(url, wait_until="networkidle")
        page.wait_for_function(f"document.querySelectorAll('{PLOT_SVG_SELECTOR}').length === {PLOT_COUNT}")
        figures = page.query_selector_all(FIGURE_SELECTOR)
        ready = all(page.evaluate(JS_IS_READY, figure) for figure in figures)
        report(failures, ready, f"{viewport_name}: all {len(figures)} figures are armed")
        for figure in figures:
            check_figure(page, figure, shot_prefix=out_dir / viewport_name, failures=failures)
        page.close()


def check_reduced_motion(browser: Browser, url: str, failures: MutableSequence[str]) -> None:
    page = browser.new_page(reduced_motion="reduce")
    page.goto(url, wait_until="networkidle")
    page.wait_for_function(f"document.querySelectorAll('{PLOT_SVG_SELECTOR}').length === {PLOT_COUNT}")
    armed = page.evaluate("document.querySelectorAll('.anim-ready, .is-playing').length")
    moving = page.evaluate("document.getAnimations().length")
    report(failures, armed == 0 and moving == 0, f"reduce motion: nothing hidden ({armed}) or moving ({moving})")
    page.close()


def check_without_javascript(browser: Browser, url: str, out_dir: Path, failures: MutableSequence[str]) -> None:
    context = browser.new_context(java_script_enabled=False, viewport=VIEWPORT_BY_NAME["desktop"])
    page = context.new_page()
    page.goto(url, wait_until="networkidle")
    pngs = page.evaluate(
        "[...document.querySelectorAll('figure[data-animated-svg] img')].filter(i => i.naturalWidth > 0).length"
    )
    report(failures, pngs == PLOT_COUNT, f"no JavaScript: {pngs} of {PLOT_COUNT} plot PNGs show")
    opaque_boxes = page.evaluate(
        "[...document.querySelectorAll('.pipeline-box')].filter(b => getComputedStyle(b).opacity === '1').length"
    )
    report(
        failures,
        opaque_boxes == PIPELINE_BOX_COUNT,
        f"no JavaScript: {opaque_boxes} of {PIPELINE_BOX_COUNT} pipeline boxes in full",
    )
    page.query_selector("figure[data-animated]").screenshot(path=str(out_dir / "no_javascript_pipeline.png"))
    context.close()


def main(
    site_dir: Annotated[Path, typer.Option(help="The webpage project folder, which holds index.html.")],
    out_dir: Annotated[Path, typer.Option(help="Folder for the screenshots.")],
) -> None:
    """Check the figure animations and save screenshots to out_dir."""
    if not (site_dir / "index.html").exists():
        raise FileNotFoundError(site_dir / "index.html")
    out_dir.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    with serve(site_dir) as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        check_motion(browser, url, out_dir, failures)
        check_reduced_motion(browser, url, failures)
        check_without_javascript(browser, url, out_dir, failures)
        browser.close()
    print(f"Screenshots in {out_dir}")
    if failures:
        raise SystemExit(f"{len(failures)} checks failed")


if __name__ == "__main__":
    typer.run(main)
