"""Image helpers: resize to sticker size, remove background, text overlay."""
import io

from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = [
    "DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "Arial Bold.ttf",
    "arialbd.ttf",
]


def _font(size):
    for name in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def remove_background(raw: bytes) -> bytes:
    from rembg import remove  # heavy import, only when needed
    return remove(raw)


def fit_512(img: Image.Image) -> Image.Image:
    img = img.convert("RGBA")
    w, h = img.size
    scale = 512 / max(w, h)
    return img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)


def add_text(img: Image.Image, text: str) -> Image.Image:
    """White bold text with a black outline near the bottom."""
    text = (text or "").strip()
    if not text:
        return img
    img = img.convert("RGBA")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    size = max(16, h // 8)
    font = _font(size)
    while size > 12 and draw.textlength(text, font=font) > w * 0.94:
        size -= 2
        font = _font(size)
    tw = draw.textlength(text, font=font)
    x = (w - tw) / 2
    y = h - size * 1.5
    draw.text((x, y), text, font=font, fill="white", stroke_width=max(2, size // 12), stroke_fill="black")
    return img


def build_sticker(raw: bytes, nobg: bool = True, text: str = "") -> bytes:
    if nobg:
        try:
            raw = remove_background(raw)
        except Exception:
            pass  # fall back to the original image
    img = fit_512(Image.open(io.BytesIO(raw)))
    img = add_text(img, text)
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()
