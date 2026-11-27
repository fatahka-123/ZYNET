"""
Safe handling of customer photos:
- size limit, then Pillow must recognise a real JPEG/PNG/WebP/HEIF-free image
- decompression-bomb guard
- re-encoded to a fresh JPEG: drops hidden payloads and all metadata (including GPS location)
- resized to at most 2048 px on the long side
"""
import io

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000
MAX_SIDE = 2048


class PhotoRejected(ValueError):
    pass


def clean_photo(upload):
    if upload.size > settings.ISP["MAX_PHOTO_BYTES"]:
        raise PhotoRejected("Photo is larger than 8 MB")
    data = upload.read()
    try:
        probe = Image.open(io.BytesIO(data))
        if probe.format not in ALLOWED_FORMATS:
            raise PhotoRejected("Only JPEG, PNG or WebP photos are accepted")
        if probe.width * probe.height > MAX_PIXELS:
            raise PhotoRejected("Photo dimensions are too large")
        probe.verify()
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)  # keep the right way up, then drop EXIF
        img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        raise PhotoRejected("That file is not a valid photo")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)  # no exif= argument: metadata is not copied
    return ContentFile(out.getvalue(), name="photo.jpg"), img.width, img.height
