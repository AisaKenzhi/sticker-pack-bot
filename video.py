"""Video / GIF -> Telegram animated sticker (WEBM VP9)."""
import os
import subprocess
import tempfile

MAX_BYTES = 256 * 1024
MAX_SECONDS = 3


def ffmpeg_cmd(src, dst, crf=40):
    return [
        "ffmpeg", "-y", "-i", src,
        "-t", str(MAX_SECONDS),
        "-an",
        "-vf", "fps=30,scale=512:512:force_original_aspect_ratio=decrease",
        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
        "-b:v", "0", "-crf", str(crf),
        dst,
    ]


def to_webm(raw: bytes) -> bytes:
    """Try rising CRF until the file fits 256 KB."""
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "in")
        dst = os.path.join(d, "out.webm")
        with open(src, "wb") as f:
            f.write(raw)
        for crf in (36, 42, 48, 54, 60):
            subprocess.run(ffmpeg_cmd(src, dst, crf), check=True, capture_output=True, timeout=90)
            if os.path.getsize(dst) <= MAX_BYTES:
                with open(dst, "rb") as f:
                    return f.read()
        raise ValueError("video too complex to fit 256 KB")
