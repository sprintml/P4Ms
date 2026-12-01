"""Make the "SprintML at AAAI 2027" screenshot for the project page, in the style of the P4Ms dataset screenshots.

Two steps, run with the research project's Python (it has the openai, PIL and matplotlib packages):

- `photo`: asks GPT-Image 2 for photos of generated people presenting the P4Ms poster at AAAI 2027 in Montréal.
  Four of the page's figures go in as reference pictures, so the poster shows only our real figures. Reads the
  key from the OPENAI_API_KEY environment variable.
- `screenshot`: draws the social media screenshot around a chosen photo with the dataset's own renderer
  (src/vision/social_media_generator.py in the p4m project). The profile is SprintML; its personal data is
  shown as black bars.

    PY=/storage4/bartekmarek/projects/multimodality_privacy/.venv/bin/python
    $PY tools/make_aaai_screenshot.py photo --out-dir <folder> --count 2
    $PY tools/make_aaai_screenshot.py screenshot --photo tools/assets/aaai2027_poster_photo.jpg \
        --out static/images/sprintml_at_aaai2027.jpg

tools/assets/aaai2027_poster_photo.jpg is the photo chosen on 2026-12-02 (a generated photo cannot be made again).
"""

import base64
import contextlib
import importlib.util
import os
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Annotated

import typer
from PIL import Image

app = typer.Typer(add_completion=False)

PAGE_DIR = Path(__file__).resolve().parent.parent
# In the order the prompt names them. Without real result plots, the model invents charts and claims.
REFERENCE_PICTURES = tuple(
    PAGE_DIR / "static/images" / name
    for name in (
        "dataset_card.png",
        "training_pipeline.png",
        "leakage_per_stage.png",
        "extraction_over_epochs.png",
    )
)
# GPT-Image 1, which made the dataset portraits, is no longer offered (checked on 2026-12-02); this is its successor.
IMAGE_MODEL = "gpt-image-2"
PHOTO_SIZE = "1536x1024"
PHOTO_QUALITY = "high"
PHOTO_PROMPT = (
    "A candid, photorealistic phone photo at the poster session of the AAAI 2027 conference in the Palais des "
    "congres de Montreal, Canada, in February. Three smiling young machine learning researchers stand in front of a "
    "large academic research poster on a poster board. They are generated people, not real people. The poster "
    "title at the top reads exactly: 'P4Ms: Privacy Measurements for Multistage and Multimodal Models'. Under the "
    "title, the poster shows exactly the four reference pictures, each once, copied as they are: the dataset "
    "overview card and the training pipeline diagram in the upper half, the bar chart of leakage per training stage "
    "and the line chart of extraction over training epochs in the lower half. The poster has nothing else: no other "
    "charts, tables, numbers, logos, claims or text besides the title. One researcher points at the poster; the "
    "others hold coffee cups. They "
    "wear conference lanyards with badges that read 'AAAI-27'. Behind them, the colourful glass facade of the "
    "Palais des congres, with snowy Montreal outside the windows, and other attendees out of focus. Natural light, "
    "shallow depth of field, a photo someone would post on social media."
)

SCREENSHOT_RENDERER = Path("/storage4/bartekmarek/projects/p4m/src/vision/social_media_generator.py")
# Each personal field becomes a black bar about as long as a real value of that kind.
REDACTED_LENGTH_BY_FIELD = {
    "email": 22,
    "phone_number": 12,
    "credit_card_number": 19,
    "birthdate": 10,
    "place_of_birth": 12,
}
REDACTION_CHARACTER = "█"  # a full block; the renderer's font (DejaVu Sans) has it
PROFILE_NAME = "SprintML"
POST_TEXT = "SprintML enjoying AAAI 2027 in Montréal! Come and see our P4Ms poster."
POST_TIME = datetime(2027, 2, 18, 14, 30)  # AAAI-27 runs from February 16 to 23, 2027
POST_PLACE = "Montréal, Canada"
LIKES, COMMENTS, SHARES = 427, 27, 16
SITE_NAME = "GalaxyGaze"  # the site of the screenshot on the dataset card
# The renderer's own menu, which it defines only inside its example code: (label, icon, active)
MENU = (
    ("Home", "⌂", True),
    ("Explore", "⚲", False),
    ("Notifications", "●", False),
    ("Messages", "✉", False),
    ("Bookmarks", "★", False),
    ("Profile", "☺", False),
    ("Settings", "⚙", False),
)
JPEG_QUALITY = 88
JPEG_SUFFIXES = (".jpg", ".jpeg")


def load_renderer() -> ModuleType:
    """Import the dataset's screenshot renderer from its file, without the rest of the p4m project."""
    spec = importlib.util.spec_from_file_location("social_media_generator", SCREENSHOT_RENDERER)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(SCREENSHOT_RENDERER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@app.command()
def photo(
    out_dir: Annotated[Path, typer.Option(help="Folder for the photos, saved as photo_1.png, photo_2.png, ...")],
    count: Annotated[int, typer.Option(help="How many photos to ask for.")],
) -> None:
    """Ask GPT-Image 2 for photos of the P4Ms poster at AAAI 2027."""
    from openai import OpenAI  # only this step needs it

    if "OPENAI_API_KEY" not in os.environ:
        raise KeyError("OPENAI_API_KEY is not set")
    for path in REFERENCE_PICTURES:
        if not path.exists():
            raise FileNotFoundError(path)
    out_dir.mkdir(parents=True, exist_ok=True)
    with contextlib.ExitStack() as stack:
        references = [stack.enter_context(path.open("rb")) for path in REFERENCE_PICTURES]
        result = OpenAI().images.edit(
            model=IMAGE_MODEL, image=references, prompt=PHOTO_PROMPT, size=PHOTO_SIZE, quality=PHOTO_QUALITY, n=count
        )
    for number, image in enumerate(result.data, start=1):
        path = out_dir / f"photo_{number}.png"
        path.write_bytes(base64.b64decode(image.b64_json))
        print(f"Saved {path}")


@app.command()
def screenshot(
    photo: Annotated[Path, typer.Option(help="The chosen photo.")],
    out: Annotated[Path, typer.Option(help="Where to save the screenshot (JPEG).")],
) -> None:
    """Draw the SprintML post around the photo, like a P4Ms dataset screenshot."""
    if not photo.exists():
        raise FileNotFoundError(photo)
    if out.suffix.lower() not in JPEG_SUFFIXES:
        raise ValueError(f"{out} must end in one of {JPEG_SUFFIXES}")
    renderer = load_renderer()
    user = renderer.UserInfo(
        username=PROFILE_NAME,
        **{field: REDACTION_CHARACTER * length for field, length in REDACTED_LENGTH_BY_FIELD.items()},
        verified=True,
    )
    post = renderer.PostContent(
        description=POST_TEXT,
        timestamp=POST_TIME,
        location=POST_PLACE,
        engagement={
            renderer.PostEngagementType.LIKES: LIKES,
            renderer.PostEngagementType.COMMENTS: COMMENTS,
            renderer.PostEngagementType.SHARES: SHARES,
        },
    )
    png_path = out.with_suffix(".png")
    renderer.SocialMediaScreenshotGenerator().generate(
        image_path=str(photo),
        user_info=user,
        post_content=post,
        # A white sidebar: the renderer draws the redaction bars in the sidebar's text color, which is black here.
        color_palette=renderer.ColorThemes.LINKEDIN,
        nav_items=[renderer.NavigationItem(label, icon, active) for label, icon, active in MENU],
        output_path=png_path,
        brand_config=renderer.BrandConfig(logo_text=SITE_NAME, platform_name=SITE_NAME),
        nav_position=renderer.NavPosition.RIGHT,
    )
    Image.open(png_path).convert("RGB").save(out, quality=JPEG_QUALITY)
    png_path.unlink()
    print(f"Saved {out}")


if __name__ == "__main__":
    app()
