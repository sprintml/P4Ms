"""Export the paper plots shown on the project page as SVG files whose moving parts have names.

The plotting code lives in the research project and runs here unchanged. While it runs, its shared save step,
`save_figure`, is swapped for a web version. The web version keeps only the four figures on the page. For each, it
saves the paper's PNG and PDF, names the parts that the page animates (bars, error bars, lines, points, stars, the
Pareto front and the area under it), and saves an SVG.

A part's name is its SVG id, "<page name>--<kind>--<step>--<number>". The step says when the part starts moving:
parts with step 0 move first, then step 1, and so on. The number only makes the id unique.

Run it with the research project's Python, from the research project folder, so the plotting code finds its files:

    cd /storage4/bartekmarek/projects/multimodality_privacy
    .venv/bin/python /storage4/bartekmarek/projects/P4Ms_webpage_animations/tools/export_animated_plots.py \\
        --research-dir . \\
        --dataframes-dir /data2/bartekmarek/results_fresh_nonmembers/evaluations/fresh \\
        --marginals /storage1/multimodal_memorization/results_fresh_nonmembers/paper/fresh/bootstrap/marginals.csv \\
        --scored-rows results/extraction/evaluation_verbatim/scored_rows.parquet \\
        --scored-rows results/extraction/evaluation_verbatim_sqa/scored_rows.parquet \\
        --out-dir <folder for the exported files>
"""

import collections
import importlib
import re
import sys
from collections.abc import Callable, Iterator, MutableSequence, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Annotated

import matplotlib
import numpy as np
import typer
from loguru import logger
from matplotlib import pyplot as plt
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.collections import PathCollection, PolyCollection
from matplotlib.container import BarContainer
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle

# The plotting code calls plt.show(); without a screen, the Agg backend turns that into a no-op.
matplotlib.use("Agg")

# Paper figure name -> file name on the project page (without extension).
WEB_NAME_BY_PAPER_NAME = MappingProxyType(
    {
        "extraction_main_vision_and_speech": "extraction_over_epochs",
        "leakage_per_stage_fft": "leakage_per_stage",
        "appx_all_stages_barplots": "leakage_from_earlier_stages",
        "defense_pareto": "defense_privacy_utility",
    }
)
# Modules that hold their own reference to `save_figure`. prev_stages_appx imports it from src.plot_utils when it
# runs, so swapping it in src.plot_utils covers that script.
MODULES_WITH_SAVE_FIGURE = (
    "src.plot_utils",
    "src.plots.extraction",
    "src.plots.leakage_per_stage",
    "src.plots.defense_pareto",
)
SAVE_FIGURE_NAME = "save_figure"

PART_ID_SEPARATOR = "--"
PART_ID_PATTERN = re.compile(r'id="([^"]+)--([a-z]+)--(\d+)--(\d+)"')
ANY_ID_PATTERN = re.compile(r' id="([^"]+)"')
# How SVG elements point at a shared definition (clip path, marker, hatch pattern): url(#id) or href="#id".
ID_REFERENCE_PATTERN = re.compile(r'(?:url\(#|href="#)([^)"]+)')
STAR_MARKER = "*"
# A scatter call stores its marker as this path, so a star point is found by comparing paths.
STAR_PATH = MarkerStyle(STAR_MARKER).get_path().transformed(MarkerStyle(STAR_MARKER).get_transform())
# An error bar is a line with two points at the same x; a data line has at least three points.
ERROR_BAR_POINTS = 2
MIN_DATA_LINE_POINTS = 3
STEP_DRAWSTYLE_PREFIX = "steps"

SaveFigure = Callable[..., None]
# (kind, step, artist) for each moving part of one panel.
Part = tuple[str, int, Artist]


def nearest_tick(ax: Axes, x: float) -> int:
    """Index of the x tick closest to x; bars and error bars of one group share it."""
    return int(np.argmin(np.abs(np.asarray(ax.get_xticks()) - x)))


def is_star_points(collection: PathCollection) -> bool:
    paths = collection.get_paths()
    return (
        len(paths) == 1
        and paths[0].vertices.shape == STAR_PATH.vertices.shape
        and np.allclose(paths[0].vertices, STAR_PATH.vertices)
    )


def line_kind(line: Line2D) -> str | None:
    """Kind of a line in a panel, or None for lines that stay still (such as flat reference lines)."""
    x_data = np.asarray(line.get_xdata())
    if line.get_marker() == STAR_MARKER and len(x_data) == 1:
        return "star"
    if line.get_drawstyle().startswith(STEP_DRAWSTYLE_PREFIX):
        return "front"
    if len(x_data) == ERROR_BAR_POINTS and x_data[0] == x_data[1]:
        return "err"
    if len(x_data) >= MIN_DATA_LINE_POINTS:
        return "line"
    return None


def panel_parts(ax: Axes) -> list[Part]:
    """The moving parts of one panel, each with its kind and step.

    Order: stars first (step 0); then bars and error bars by x group, lines all at once, and points from left to
    right; the Pareto front and the area under it last.
    """
    line_kinds = [(line_kind(line), line) for line in ax.lines]
    stars = [line for kind, line in line_kinds if kind == "star"]
    star_points = [c for c in ax.collections if isinstance(c, PathCollection) and is_star_points(c)]
    points = sorted(
        (c for c in ax.collections if isinstance(c, PathCollection) and not is_star_points(c)),
        key=lambda c: c.get_offsets()[0][0],
    )
    after_stars = 1 if stars or star_points else 0
    bars = [
        ("bar", after_stars + nearest_tick(ax, patch.get_x() + patch.get_width() / 2), patch)
        for container in ax.containers
        if isinstance(container, BarContainer)
        for patch in container.patches
    ]
    error_bars = [
        ("err", after_stars + nearest_tick(ax, line.get_xdata()[0]), line) for kind, line in line_kinds if kind == "err"
    ]
    last = after_stars + len(points)
    return [
        *(("star", 0, star) for star in [*stars, *star_points]),
        *bars,
        *error_bars,
        *(("line", after_stars, line) for kind, line in line_kinds if kind == "line"),
        *(("point", after_stars + rank, point) for rank, point in enumerate(points)),
        *(("front", last, line) for kind, line in line_kinds if kind == "front"),
        *(("area", last, c) for c in ax.collections if isinstance(c, PolyCollection)),
    ]


def name_moving_parts(fig: plt.Figure, web_name: str) -> None:
    """Give each moving part of fig its id ("gid"), which matplotlib writes into the SVG."""
    parts: Iterator[Part] = (part for ax in fig.axes for part in panel_parts(ax))
    for number, (kind, step, artist) in enumerate(parts):
        artist.set_gid(PART_ID_SEPARATOR.join((web_name, kind, str(step), str(number))))


def drop_unused_ids(svg_path: Path, web_name: str) -> None:
    """Remove ids that nothing points at and that are not part names.

    matplotlib labels its groups "axes_1", "text_1" and so on in every file. Once several SVGs sit in one page,
    these labels repeat, which is invalid HTML. Ids of shared definitions are kept: the hash salt makes them unique.
    """
    text = svg_path.read_text()
    referenced = set(ID_REFERENCE_PATTERN.findall(text))
    part_prefix = f"{web_name}{PART_ID_SEPARATOR}"
    svg_path.write_text(
        ANY_ID_PATTERN.sub(
            lambda m: m[0] if m[1] in referenced or m[1].startswith(part_prefix) else "",
            text,
        )
    )


def count_parts(svg_path: Path) -> dict[str, int]:
    """Number of named parts per kind in an SVG file, to compare with the plot."""
    return dict(sorted(collections.Counter(m[1] for m in PART_ID_PATTERN.findall(svg_path.read_text())).items()))


def make_web_save(*, original_save: SaveFigure, out_dir: Path, saved_names: MutableSequence[str]) -> SaveFigure:
    """Return a save step that keeps only the page's figures and saves them under their page names in out_dir.

    Args:
        original_save: the research project's `save_figure`, which writes the paper's PNG and PDF.
        out_dir: folder for the exported files.
        saved_names: list that collects the page names of the figures saved, to check that all four were made.
    """

    def web_save(name: str, _paper_out_dir: Path | None = None) -> None:
        web_name = WEB_NAME_BY_PAPER_NAME.get(name)
        if web_name is None:
            logger.info(f"Skipping {name}: not on the project page")
            return
        original_save(web_name, out_dir)
        name_moving_parts(plt.gcf(), web_name)
        svg_path = out_dir / f"{web_name}.svg"
        # A salt per figure keeps matplotlib's own ids (clip paths, hatch patterns) unique across the page's SVGs.
        # Without a date, the file only changes when the plot does.
        with plt.rc_context({"svg.hashsalt": web_name}):
            plt.savefig(svg_path, bbox_inches="tight", metadata={"Date": None})
        drop_unused_ids(svg_path, web_name)
        saved_names.append(web_name)
        logger.info(f"Saved {web_name} (.png, .pdf, .svg); named parts per kind: {count_parts(svg_path)}")

    return web_save


def swap_save_step(*, original_save: SaveFigure, web_save: SaveFigure) -> None:
    """Point every module in MODULES_WITH_SAVE_FIGURE at web_save instead of original_save."""
    # Import all modules before swapping: a module imported after the swap would copy web_save as its original.
    modules = [importlib.import_module(module_name) for module_name in MODULES_WITH_SAVE_FIGURE]
    for module_name, module in zip(MODULES_WITH_SAVE_FIGURE, modules, strict=True):
        if getattr(module, SAVE_FIGURE_NAME) is not original_save:
            raise RuntimeError(f"{module_name}.{SAVE_FIGURE_NAME} is not the one from {MODULES_WITH_SAVE_FIGURE[0]}")
        setattr(module, SAVE_FIGURE_NAME, web_save)


def draw_page_figures(*, dataframes_dir: Path, marginals: Path, scored_rows: Sequence[Path], out_dir: Path) -> None:
    """Run the four plotting scripts of the page's figures. Their save step decides what gets written."""
    verbatim_extraction = importlib.import_module("scripts.verbatim_extraction")
    # Draws every extraction figure; the save step keeps only the main one with linear axes.
    verbatim_extraction.plot_paper_figures(verbatim_extraction.read_scored_rows(scored_rows), out_dir)
    importlib.import_module("src.plots.leakage_per_stage").main(marginals=marginals, out_dir=out_dir)
    importlib.import_module("src.plots.prev_stages_appx").main(results_dir=dataframes_dir, out_dir=out_dir)
    importlib.import_module("src.plots.defense_pareto").main(results_dir=dataframes_dir, out_dir=out_dir)


def main(
    research_dir: Annotated[Path, typer.Option(help="The research project, which holds the plotting code.")],
    dataframes_dir: Annotated[
        Path, typer.Option(help="Folder of the evaluation dataframes (vqa/, sqa/, defense_rmia_sum/, ...).")
    ],
    marginals: Annotated[Path, typer.Option(help="marginals.csv written by scripts/bootstrap_per_stage.py.")],
    scored_rows: Annotated[
        list[Path], typer.Option(help="scored_rows.parquet of the extraction runs; give it once per run.")
    ],
    out_dir: Annotated[Path, typer.Option(help="Folder for the exported files.")],
) -> None:
    """Export the four plots of the project page."""
    for path in (research_dir, dataframes_dir, marginals, *scored_rows):
        if not path.exists():
            raise FileNotFoundError(path)
    sys.path.insert(0, str(research_dir.resolve()))
    out_dir.mkdir(parents=True, exist_ok=True)
    saved_names: list[str] = []
    original_save = getattr(importlib.import_module(MODULES_WITH_SAVE_FIGURE[0]), SAVE_FIGURE_NAME)
    web_save = make_web_save(original_save=original_save, out_dir=out_dir, saved_names=saved_names)
    swap_save_step(original_save=original_save, web_save=web_save)
    draw_page_figures(dataframes_dir=dataframes_dir, marginals=marginals, scored_rows=scored_rows, out_dir=out_dir)
    missing = sorted(set(WEB_NAME_BY_PAPER_NAME.values()) - set(saved_names))
    if missing:
        raise RuntimeError(f"These page figures were not made: {missing}")
    logger.info(f"All {len(saved_names)} page figures are in {out_dir}")


if __name__ == "__main__":
    typer.run(main)
