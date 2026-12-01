# Animated figures for the P4Ms project page

## Goal

Make the project page livelier with animations that also help readers understand the paper. Five figures
move: the training pipeline and four result plots. Each animation shows something the paper says, such as
"extraction stays near zero, then jumps".

## Words used here

- **SVG**: a vector image format. The browser can move each line, bar or point in it separately.
- **Intersection observer**: a browser feature that tells a page when an element enters or leaves the screen.
- **Headless Chrome**: Chrome running without a window, so a script can open the page and take screenshots.
- **Pareto front**: the line of defense settings that no other setting beats on both privacy and utility.
- **Reduce motion**: a system setting with which visitors ask websites to avoid animation.

## Decisions

- Animate the training pipeline and all four plots: extraction over epochs, leakage per stage, leakage from
  earlier stages, and the defenses scatter plot.
- Build the plots as SVG files exported from the paper's own matplotlib scripts. Each moving part gets a
  name, and the page animates the named parts with CSS.
  - Rejected: a chart library such as Chart.js. It looks different from the paper and adds about 200 KB.
  - Rejected: uncovering the PNG images with a wipe. The axes and legend get wiped in too, so it looks cheap.
- Each figure plays every time it scrolls into view. It resets only after it has fully left the screen.
- The pipeline shows a moving "personal data" dot and a tag with the personal data each stage adds.

## The animated pipeline

**What it is**
- An HTML and CSS version of the pipeline replaces `static/images/training_pipeline.png` in the section
  "The P4Ms dataset and training pipeline".
- Boxes keep the paper's border colors: blue for the base model, green for text pretraining, pink for text
  instruction, purple for vision and speech pretraining, blue for multimodal adaptation and gray for the final
  model. Each box gets a plain light fill instead of the striped patterns.
- Icons come from Font Awesome, which the page already loads. The OpenAI logo on the base model box is
  dropped, because the base models are OLMo, Llama, Gemma and Falcon.

**What moves (about 5 seconds)**
- A dot labelled "personal data" moves along each arrow in turn. When the dot reaches a box, the box glows
  and a tag pops in under it.
- The tags use the dataset card's wording, so the two figures match:
  - Text pretraining: "+ IP address"
  - Text instruction: "+ medical record"
  - Vision pretraining: "+ employment details"
  - Speech pretraining: "+ credit card details"
  - Multimodal adaptation: "+ birth details"
- At the fork, the dot splits in two, one for vision and one for speech. The two dots meet again at
  multimodal adaptation, and then the final model box glows.
- The tags stay visible once the animation ends.
- The caption adds one sentence: "The dot is the personal data in every stage: names, email addresses, phone
  numbers and credit card numbers."

**On phones** (screens narrower than 768 pixels)
- The stages stack from top to bottom, and the dot moves down.
- Vision and speech pretraining sit side by side at the fork.

## The four moving plots

**Export, by a separate script in this webpage project**
- The research project (`/storage4/bartekmarek/projects/multimodality_privacy`) has about 900 uncommitted
  changed lines in its plotting files. So we do not edit it.
- `tools/export_animated_plots.py`, the script that turns the paper plots into animated SVG files, runs the four
  plotting scripts unchanged, with the research project's Python environment.
- While it runs, it swaps their shared save step, `save_figure`, for a web version. The web version first saves
  the usual PNG and PDF, then names the moving parts by kind, then saves an SVG:
  - bars, error bars and lines in the extraction and leakage plots
  - baseline stars in the "earlier stages" plot
  - points, the Pareto front line and the gray area in the defenses plot
- Axes, legends and titles get no name, so they stay still.
- Downside: the export relies on the save step being called `save_figure`. If it is renamed, the export needs a
  one-line fix.

**What moves, plot by plot** (about 2 seconds each)
- **Extraction over epochs:** all four model lines draw from left to right together. Readers see them stay
  flat and then jump at the same epoch.
- **Leakage per stage:** bars grow up from the axis, one stage at a time from left to right. Each error bar
  fades in after its bar.
- **Leakage from earlier stages:** in each panel, the baseline star appears first. Then the bars of the later
  models grow.
- **Defenses:** the red "no defense" star appears first. Then the other points pop in from left to right.
  Last, the Pareto front line draws over the gray area.
- Bars and lines are uncovered, not stretched, so the 3B and 7B patterns never get distorted.

**On the page**
- The four SVG files go into `static/images/`.
- The HTML keeps the PNG images. `static/js/animate.js` loads each SVG and swaps it in. If an SVG fails to load,
  the PNG stays and the script writes the error to the browser console.
- A local preview needs a small web server (`python -m http.server`), because browsers block this loading for
  files opened straight from disk.

## Page behavior

- One script, `static/js/animate.js`, runs all five figures with an intersection observer.
- A figure starts playing when at least 40% of it is on screen. It resets only after it has fully left the
  screen.
- The movements are written in CSS, in `static/css/index.css`. All timings sit in one place at the top.
- Safe default: every figure's resting state is its finished picture. The script hides the parts just before
  it plays them. If the script fails or JavaScript is off, visitors still see complete figures.
- Visitors with "reduce motion" turned on see the finished figures with no movement.
- No new libraries.

## How we check that it works

- **Data check (first):** rerun each plotting script and compare its new PNG with the page's PNG pixel by pixel.
  If they differ, stop and show the difference before building anything.
- **Screenshots:** open the page in headless Chrome through Playwright. Take screenshots at the start, middle
  and end of each animation, at desktop width (1280 pixels) and phone width (375 pixels).
- **Behavior checks:**
  - Scrolling away and back replays the animation.
  - "Reduce motion" shows the finished figures.
  - With JavaScript off, the PNGs and the full pipeline still show.
  - The browser console shows no errors.
- **File sizes:** report the size of each SVG. If one is over 500 KB, raise it before going on.
- **Not covered on the server:** Firefox and Safari are not installed there. Open the page once on a Mac or
  phone at the end.
