"""Make the "SprintML at AAAI 2027" screenshot for the project page, in the style of the P4Ms dataset screenshots.

Two steps, run with the research project's Python (it has the openai, PIL and matplotlib packages):

- `photo`: asks GPT-Image 2 for photos of Bartłomiej Marek and Antoni Kowalczuk presenting the P4Ms poster at
  AAAI 2027 in Montréal. Their portrait photos go in so the model draws their faces, and four of the page's
  figures go in so the poster shows only our real figures. The portraits are not kept in this repo: download them
  from cispa.de/person-images (c01bama.jpg is Bartłomiej, c02anko.jpg is Antoni). With --base-photo, it edits that
  photo instead: it keeps the hall and the poster and changes only the people. Reads the key from the
  OPENAI_API_KEY environment variable.
- `screenshot`: draws the social media screenshot around a chosen photo with the dataset's own renderer
  (src/vision/social_media_generator.py in the p4m project). The profile is SprintML; instead of personal data,
  its sidebar says "Please visit our poster!".

    PY=/storage4/bartekmarek/projects/multimodality_privacy/.venv/bin/python
    $PY tools/make_aaai_screenshot.py photo --base-photo tools/assets/aaai2027_poster_photo.jpg \\
        --shorter-person-photo <folder>/c01bama.jpg --taller-person-photo <folder>/c02anko.jpg \\
        --out-dir <folder> --count 3
    $PY tools/make_aaai_screenshot.py screenshot --photo tools/assets/aaai2027_poster_photo_with_authors.jpg \\
        --post-time "2027-02-18 14:30" --out static/images/sprintml_at_aaai2027.jpg

tools/assets/aaai2027_poster_photo_with_authors.jpg is the chosen photo (a generated photo cannot be made again).
tools/assets/aaai2027_poster_photo.jpg is the earlier photo with two generated men; it is the base for the edit.
"""

import base64
import contextlib
import importlib.util
import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Annotated

import typer
from PIL import Image

app = typer.Typer(add_completion=False)

PAGE_DIR = Path(__file__).resolve().parent.parent
# In the order the prompt names them. Without real result plots, the model invents charts and claims.
POSTER_FIGURES = tuple(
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
PICTURE_ORDER = "The two portrait photos show the two men. The last four pictures are the poster's figures."
PEOPLE = (
    "Two young men stand in front of the poster and smile warmly at the camera with a natural, happy smile. They "
    "are the two real men from the portrait photos: keep their faces, hair and glasses exactly as in the portraits, "
    "so that people who know them recognise them at once. Each wears the clothes from his portrait. Both have a slim "
    "build with narrow shoulders, as in their portraits. Their heads and bodies are in natural, realistic "
    "proportion, as in an ordinary photo of real people: no small heads on broad bodies and no big heads on small "
    "bodies. The first is the man with glasses and a dark patterned polo shirt; he is about 175 cm tall and holds a "
    "stainless steel thermos bottle of coffee. The second is the man with light brown hair and a light blue shirt "
    "over a white T-shirt; he is about 190 cm tall, only about 15 cm taller than the first, so the top of the "
    "first man's head is level with the second man's nose; he holds a small espresso cup. One of them points at "
    "the poster with his free hand. Both wear conference lanyards with badges that read 'AAAI-27'."
)
POSTER = (
    "The poster title at the top reads exactly: 'P4Ms: Privacy Measurements for Multistage and Multimodal Models'. "
    "Under the title, the poster shows exactly the four figure pictures, each once, copied as they are: the dataset "
    "overview card (with its social media screenshot at the right end) and the training pipeline diagram in the "
    "upper half, the bar chart of leakage per training stage "
    "and the line chart of extraction over training epochs in the lower half. The poster has nothing else: no other "
    "charts, tables, numbers, logos, claims or text besides the title."
)
SETTING = (
    "A candid, photorealistic phone photo at the poster session of the AAAI 2027 conference in the Palais des "
    "congres de Montreal, Canada, in February, in front of a large academic research poster on a poster board."
)
BACKGROUND = (
    "Behind them, the colourful glass facade of the Palais des congres, with snowy Montreal outside the windows, "
    "and other attendees out of focus. Natural light, shallow depth of field, a photo someone would post on "
    "social media."
)
EDIT_INSTRUCTION = (
    "Edit the first picture. Keep the hall, the windows, the poster board, the whole poster with everything on it, "
    "the light and the camera angle exactly as they are, and replace the two people in front of the poster with "
    "the two men from the portrait photos. Draw the two men's bodies new: do not keep the bodies, builds or poses "
    "of the people in the first picture."
)
NEW_PHOTO_PROMPT = f"{SETTING} {PICTURE_ORDER} {PEOPLE} {POSTER} {BACKGROUND}"
EDIT_PHOTO_PROMPT = f"{EDIT_INSTRUCTION} {PICTURE_ORDER} {PEOPLE} {POSTER}"

SCREENSHOT_RENDERER = Path("/storage4/bartekmarek/projects/p4m/src/vision/social_media_generator.py")
# The renderer skips a personal field that holds only a space; an empty one fails its check.
NO_DATA = " "
PERSONAL_FIELDS = ("email", "phone_number", "credit_card_number", "birthdate", "place_of_birth")
SIDEBAR_MESSAGE = "Please visit our poster!"
# Where the renderer puts the first personal field: 20 pixels in from the sidebar edge, 40 pixels under the name.
PROFILE_PADDING, FIRST_FIELD_OFFSET = 20, 40
PROFILE_NAME = "SprintML"
POST_TEXT = "SprintML enjoying AAAI 2027 in Montréal! Come and see our P4Ms poster."
POST_TIME_FORMAT = "%Y-%m-%d %H:%M"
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


def with_sidebar_message(draw_profile: Callable[..., None]) -> Callable[..., None]:
    """Wrap the renderer's profile step: it draws the name as usual, then the message where the data would be."""

    def draw_profile_and_message(self, draw, x, y, width, palette, fonts) -> None:
        draw_profile(self, draw, x, y, width, palette, fonts)
        position = (x + PROFILE_PADDING, y + FIRST_FIELD_OFFSET)
        draw.text(position, SIDEBAR_MESSAGE, fill=palette.navbar_text, font=fonts["username"])

    return draw_profile_and_message


@app.command()
def photo(
    out_dir: Annotated[Path, typer.Option(help="Folder for the photos, saved as photo_1.png, photo_2.png, ...")],
    count: Annotated[int, typer.Option(help="How many photos to ask for.")],
    shorter_person_photo: Annotated[Path, typer.Option(help="Portrait of the shorter man (Bartłomiej Marek).")],
    taller_person_photo: Annotated[Path, typer.Option(help="Portrait of the taller man (Antoni Kowalczuk).")],
    base_photo: Annotated[
        Path | None, typer.Option(help="A photo to edit: keep its hall and poster, change only the people.")
    ] = None,
) -> None:
    """Ask GPT-Image 2 for photos of the P4Ms poster at AAAI 2027."""
    from openai import OpenAI  # only this step needs it

    if "OPENAI_API_KEY" not in os.environ:
        raise KeyError("OPENAI_API_KEY is not set")
    photo_to_edit = () if base_photo is None else (base_photo,)
    # The prompt describes the shorter man first.
    pictures = (*photo_to_edit, shorter_person_photo, taller_person_photo, *POSTER_FIGURES)
    for path in pictures:
        if not path.exists():
            raise FileNotFoundError(path)
    prompt = NEW_PHOTO_PROMPT if base_photo is None else EDIT_PHOTO_PROMPT
    out_dir.mkdir(parents=True, exist_ok=True)
    with contextlib.ExitStack() as stack:
        images = [stack.enter_context(path.open("rb")) for path in pictures]
        result = OpenAI().images.edit(
            model=IMAGE_MODEL,
            image=images,
            prompt=prompt,
            size=PHOTO_SIZE,
            quality=PHOTO_QUALITY,
            n=count,
        )
    for number, image in enumerate(result.data, start=1):
        path = out_dir / f"photo_{number}.png"
        path.write_bytes(base64.b64decode(image.b64_json))
        print(f"Saved {path}")


@app.command()
def screenshot(
    photo: Annotated[Path, typer.Option(help="The chosen photo.")],
    post_time: Annotated[
        datetime, typer.Option(formats=[POST_TIME_FORMAT], help='When the post was made, e.g. "2027-02-18 14:30".')
    ],
    out: Annotated[Path, typer.Option(help="Where to save the screenshot (JPEG).")],
) -> None:
    """Draw the SprintML post around the photo, like a P4Ms dataset screenshot."""
    if not photo.exists():
        raise FileNotFoundError(photo)
    if out.suffix.lower() not in JPEG_SUFFIXES:
        raise ValueError(f"{out} must end in one of {JPEG_SUFFIXES}")
    renderer = load_renderer()
    renderer.NavigationBar._draw_user_profile = with_sidebar_message(renderer.NavigationBar._draw_user_profile)
    user = renderer.UserInfo(username=PROFILE_NAME, **dict.fromkeys(PERSONAL_FIELDS, NO_DATA), verified=True)
    post = renderer.PostContent(
        description=POST_TEXT,
        timestamp=post_time,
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
