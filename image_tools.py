"""Image validation and optional local background removal."""

from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 30_000_000
FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}


class BackgroundUnavailable(RuntimeError):
    """Optional local background remover could not be loaded."""


def validate_image(content):
    """Check real image bytes, not just a filename or browser MIME type."""
    if not content:
        raise ValueError("Choose a photo first.")
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("Please choose a photo under 5 MB.")
    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in FORMATS:
                raise ValueError("Please choose a JPG, PNG or WebP photo.")
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("This photo is too large. Try a smaller image.")
            extension, mime_type = FORMATS[image.format]
            image.verify()
            return extension, mime_type
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as error:
        raise ValueError("This image could not be opened. Try another photo.") from error


def read_upload(file):
    if not file or not file.filename:
        return None
    content = file.read(MAX_IMAGE_BYTES + 1)
    validate_image(content)
    return content


@lru_cache(maxsize=1)
def background_session():
    """Load the lightweight model once per Flask process, on first use."""
    try:
        from rembg import new_session
        return new_session("u2netp")
    except Exception as error:
        raise BackgroundUnavailable(
            "Background removal is unavailable. Install requirements-background.txt "
            "and allow the model to download on its first use, then restart Flask."
        ) from error


def remove_background(content):
    """Return a transparent PNG. Photos are processed on the Flask machine."""
    validate_image(content)
    model = background_session()
    from rembg import remove

    with Image.open(BytesIO(content)) as source:
        photo = ImageOps.exif_transpose(source).convert("RGB")
        photo.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        cutout = remove(photo, session=model).convert("RGBA")

    # Preserve transparency, while observing the existing bucket's 5 MB limit.
    while True:
        output = BytesIO()
        cutout.save(output, format="PNG", optimize=True)
        content = output.getvalue()
        if len(content) <= MAX_IMAGE_BYTES:
            return content
        cutout.thumbnail((max(1, int(cutout.width * 0.8)), max(1, int(cutout.height * 0.8))),
                         Image.Resampling.LANCZOS)


def tidy_photo(content, rotation=0):
    """Apply EXIF orientation, trim empty transparent margins and rotate by choice.

    Do not guess which end of a garment is the top. Opaque backgrounds are kept.
    """
    validate_image(content)
    if rotation not in (-90, 0, 90, 180):
        raise ValueError("Choose a valid rotation.")
    with Image.open(BytesIO(content)) as source:
        photo = ImageOps.exif_transpose(source).convert("RGBA")
        photo.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    if rotation:
        photo = photo.rotate(-rotation, expand=True)
    alpha = photo.getchannel("A")
    transparent = alpha.getextrema()[0] < 255
    if transparent:
        bounds = alpha.point(lambda a: 255 if a >= 24 else 0).getbbox()
        if not bounds:
            raise ValueError("The photo is empty. Try the original photo.")
        left, top, right, bottom = bounds
        pad = max(2, round(max(right-left, bottom-top) * 0.025))
        photo = photo.crop((max(0, left-pad), max(0, top-pad),
                            min(photo.width, right+pad), min(photo.height, bottom+pad)))
    while True:
        output = BytesIO()
        # PNG retains cutouts, and JPEG avoids unnecessarily large opaque files.
        if transparent:
            photo.save(output, format="PNG", optimize=True)
        else:
            photo.convert("RGB").save(output, format="JPEG", quality=94, optimize=True)
        result = output.getvalue()
        if len(result) <= MAX_IMAGE_BYTES:
            return result
        photo.thumbnail((max(1, int(photo.width * .8)), max(1, int(photo.height * .8))),
                        Image.Resampling.LANCZOS)
