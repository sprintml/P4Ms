"""Export the paper plots shown on the project page, for the page's animations.

The plotting code lives in the research project and runs here unchanged. While it runs, its shared save step,
`save_figure`, is swapped for a web version. The web version keeps only the four figures on the page, saves them
under their page names and skips all others.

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

import importlib
import sys
from collections.abc import Callable, MutableSequence, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Annotated

import matplotlib
import typer
from loguru import logger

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

SaveFigure = Callable[..., None]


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
        saved_names.append(web_name)
        logger.info(f"Saved {name} as {out_dir / web_name}.png and .pdf")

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
