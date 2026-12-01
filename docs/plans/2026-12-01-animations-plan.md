# Build plan: animated figures for the P4Ms project page

## Goal

Build what `docs/plans/2026-12-01-animations-design.md` describes: an animated training pipeline and four
animated result plots. All work happens on the branch `animated-figures` of this webpage project. The live site
on `main` stays unchanged until you approve the result.

## Words used here

- **SVG**: a vector image format. The browser can move each line, bar or point in it separately.
- **Part name**: the `id` that a moving plot part gets inside the SVG. matplotlib writes it from the part's
  "gid", its group id. Example: `leakage_per_stage--bar--3--12` means figure "leakage_per_stage", kind "bar",
  step 3 (the fourth stage group, counted from 0), part number 12.
- **Step**: when a part starts moving. Parts with step 0 move first, then step 1, and so on.
- **Research project**: `/storage4/bartekmarek/projects/multimodality_privacy`, which holds the plotting scripts
  and their data. We do not edit it.
- **Research Python**: its Python environment, `/storage4/bartekmarek/projects/multimodality_privacy/.venv/bin/python`.
- **Playwright**: a tool that drives a headless Chrome (a browser without a window) to open pages and take
  screenshots.

## Where the four plots come from

- **Extraction over epochs** (`static/images/extraction_over_epochs.png`): `plot_main_figure` in
  `scripts/verbatim_extraction.py`, linear axes only. Input: the two `scored_rows.parquet` files in
  `results/extraction/evaluation_verbatim/` and `results/extraction/evaluation_verbatim_sqa/`.
- **Leakage per stage** (`static/images/leakage_per_stage.png`): `src/plots/leakage_per_stage.py`, figure
  `leakage_per_stage_fft`. Input: the paper's "fresh" bootstrap table,
  `/storage1/multimodal_memorization/results_fresh_nonmembers/paper/fresh/bootstrap/marginals.csv`.
- **Leakage from earlier stages** (`static/images/leakage_from_earlier_stages.png`): `src/plots/prev_stages_appx.py`,
  figure `appx_all_stages_barplots`. Input: the paper's "fresh" results,
  `/data2/bartekmarek/results_fresh_nonmembers/evaluations/fresh`.
- **Defenses** (`static/images/defense_privacy_utility.png`): `src/plots/defense_pareto.py`, figure
  `defense_pareto`. Input: the same "fresh" results folder, subfolder `defense_rmia_sum/pii_type_eval/`.
- These inputs come from `regenerate_fresh_after_same_day_rescore.sh` in
  `/storage1/multimodal_memorization/results_fresh_nonmembers/paper/`. The older folder
  `/storage4/multimodal_memorization/results/mias_output/analysis/dataframes/` fails the defenses script's data check.

## Step: export the plots and check they match the page

- Write `tools/export_animated_plots.py`. Its arguments, all required, so nothing falls back silently:
  - `--research-dir`: the research project.
  - `--dataframes-dir`, `--marginals`, `--scored-rows` (given twice): the inputs listed above.
  - `--out-dir`: where the PNG, PDF and SVG files go.
- The script maps each paper figure name to its web name, for example `leakage_per_stage_fft` to
  `leakage_per_stage`. While the plotting code runs, it swaps `save_figure` for a web version:
  - Figures not on the page (such as the log-axis versions of the extraction plot) are skipped, with a log line.
  - Page figures go through the original `save_figure` into `--out-dir`, so the PNG and PDF match the paper.
  - At the end, the script stops with an error if any of the four page figures was not made.
- The swap covers `src.plot_utils` and each of the four plotting modules, because each module imports
  `save_figure` under its own name.
- Run it with the research Python into the scratch folder.
- Compare each new PNG with the page's PNG using `magick compare`, ImageMagick's tool that counts differing
  pixels. If they differ, stop and show you both images side by side. The defenses plot will likely differ,
  because its height changed on 2026-12-01.

## Step: name the moving parts and write the SVGs

- In the web save step, after the PNG and PDF, walk through each plot panel and name the parts by kind:
  - **bar**: each bar in the panel's bar groups. Its step is the index of the nearest x tick, so all bars of
    one stage share a step.
  - **err**: a line with two points at the same x, that is, an error bar. It gets the step of the nearest x tick.
  - **star**: a line or point drawn with a star marker (baseline models, "no defense").
  - **line**: any other line with three or more points, except grid lines and flat reference lines.
  - **point**: each scatter point. Its step is its rank from left to right.
  - **front**: a line drawn as steps (the Pareto front).
  - **area**: a filled area (the gray area under the Pareto front).
- Save the SVG with `svg.hashsalt` set to the web name. matplotlib then makes its own internal ids unique per
  figure, so four SVGs on one page never clash.
- Copy the four SVGs to `static/images/`.
- Check: count the named parts per kind in each SVG and compare with the plot, for example 4 lines per panel in
  the extraction plot. Report each file's size; flag any over 500 KB.

## Step: page script and plot animations

- Write `static/js/animate.js`:
  - For each `<figure>` with a `data-animated-svg` attribute, load the SVG, check it is an SVG, and swap it in for
    the PNG. Copy the PNG's alt text to the SVG as its label. On failure, keep the PNG and log the error to the
    console.
  - Read each part name and set its step as a CSS variable, `--step`.
  - Skip everything if the visitor has "reduce motion" turned on.
  - Otherwise, mark the figure as ready, which hides its moving parts. Watch it with an intersection observer:
    play when at least 40% is on screen; reset when it is fully off screen.
- Add the movements to `static/css/index.css`, with all timings as CSS variables at the top:
  - bars: uncovered from the bottom up (CSS `clip-path`), so patterns are not stretched
  - lines and the Pareto front: uncovered from left to right
  - error bars and the gray area: fade in
  - points and stars: grow from nothing
  - start time: `--step` times the gap between steps
- In `index.html`, add `data-animated-svg="static/images/<name>.svg"` to the four plot figures, and load
  `animate.js` with `defer`.

## Step: the animated pipeline

- In `index.html`, replace the pipeline `<img>` with HTML: six stage boxes, the arrows between them, a fork to
  vision and speech pretraining, and a join before multimodal adaptation. Each box has its icon (Font Awesome)
  and its tag, such as "+ IP address". Each arrow holds one dot.
- Add one sentence to the caption: "The dot is the personal data in every stage: names, email addresses, phone
  numbers and credit card numbers."
- In `static/css/index.css`:
  - Boxes use the paper's border colors with a light fill.
  - Each box, arrow and tag has a step: base model 0, arrow 1, text pretraining 2, and so on, up to the final
    model at 10. That is about 0.45 seconds per step, about 5 seconds in all.
  - A dot moves along its arrow; a box glows when its dot arrives; the tag pops in and stays.
  - Below 768 pixels, the boxes stack and the dots move down; vision and speech pretraining sit side by side.
- `animate.js` treats the pipeline like the plots: same observer, same rules.

## How we check that it works

- **Data check:** the pixel comparison from the first step.
- **Part check:** the counts of named parts per SVG from the second step.
- **Browser checks** with `tools/check_animations.py`, the script that opens the page in headless Chrome
  through Playwright. It serves the page with `python -m http.server` and checks:
  - Each of the five figures plays when scrolled into view and replays after scrolling away and back.
  - Screenshots at the start, middle and end of each animation, at 1280 and 375 pixels wide, saved to the
    scratch folder and shown to you.
  - With "reduce motion" on, all figures show their finished state right away.
  - With JavaScript off, the PNGs and the full pipeline show.
  - The console shows no errors.
- Playwright's Python package goes into a scratch environment. The Chrome it needs is already in
  `~/.cache/ms-playwright`. If the versions do not match, I'll ask before downloading anything.
- **Your check:** open the page once in Safari or Firefox on your Mac or phone, about 2 minutes.
- **Merge:** I commit each step on `animated-figures`. Merging to `main` and pushing, which publishes the site,
  happens only when you say so.
