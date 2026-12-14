from __future__ import annotations

import io
import re
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageOps, UnidentifiedImageError

VERSION = "local-inspector-v1"
IMAGE_TYPES = {"JPEG":"image/jpeg", "PNG":"image/png", "WEBP":"image/webp"}
MAX_IMAGE_PIXELS = 16_000_000


def image_evidence(raw):
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in IMAGE_TYPES or source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("Use a JPEG, PNG or WebP up to 16 megapixels.")
            image = ImageOps.exif_transpose(source).convert("RGB")
            width, height = image.size
            image.thumbnail((1600, 1600))
            data = io.BytesIO()
            image.save(data, "JPEG", quality=86)
            return data.getvalue(), "image/jpeg", {"width":width,"height":height,"aspect_ratio":round(width/height,4),
                "observations":[{"kind":"image_dimensions","value":f"{width} × {height} pixels",
                                 "location":{"box":[0,0,1,1]}}], "semantic_status":"review_required"}
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("This image could not be decoded.") from exc


def ffmpeg(*flags):
    executable = imageio_ffmpeg.get_ffmpeg_exe()
    return subprocess.run([executable,"-hide_banner","-nostdin","-protocol_whitelist","file,pipe",
                           "-threads","2", *flags], capture_output=True, timeout=12, check=False)


def video_evidence(raw, start_ms, end_ms):
    if raw[4:8] != b"ftyp":
        raise ValueError("Upload an MP4 video.")
    if not 0 <= start_ms < end_ms <= 30_000 or end_ms-start_ms > 8_000:
        raise ValueError("Inspect an interval up to eight seconds within the first 30 seconds.")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "clip.mp4"
        path.write_bytes(raw)
        shown = []
        poster = None
        for time_ms in sorted({start_ms, (start_ms+end_ms)//2, end_ms-100}):
            if not start_ms <= time_ms < end_ms:
                continue
            result = ffmpeg("-ss", str(time_ms/1000), "-i", str(path), "-t", "0.5",
                            "-frames:v", "1", "-vf", "scale=640:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1")
            if result.returncode==0 and result.stdout.startswith(b"\xff\xd8"):
                poster = poster or result.stdout
                shown.append({"kind":"sampled_frame","value":"Frame decoded within original-timeline sample window",
                              "location":{"timestamp_ms":time_ms,"precision":"seek sample"}})
        if poster is None:
            raise ValueError("No valid video frame was found in that interval.")
        audio = ffmpeg("-ss",str(start_ms/1000),"-i",str(path),"-t",str((end_ms-start_ms)/1000),
                       "-map","0:a:0","-ac","1","-ar","8000","-f","s16le","pipe:1")
        audio_present = audio.returncode==0 and bool(audio.stdout)
        if audio_present:
            shown.append({"kind":"audio_track","value":"Audio samples decoded. Speech and music meaning require review.",
                          "location":{"start_ms":start_ms,"end_ms":end_ms}})
        return poster, {"observations":shown,"start_ms":start_ms,"end_ms":end_ms,
                        "audio_samples_present":audio_present,"semantic_status":"review_required"}


def copy_evidence(text):
    matches = []
    for pattern, name in [(r"(?:₹|\$|€|£)\s*\d[\d,.]*", "visible_price"),
                          (r"\b(?:shop now|buy now|learn more|sign up|order now|explore collection|download)\b", "literal_cta"),
                          (r"\b\d+(?:\.\d+)?\s*%\s*(?:off)?", "percentage")]:
        for match in re.finditer(pattern, text, re.I):
            matches.append({"kind":name,"value":match.group(),"location":{"start_char":match.start(),"end_char":match.end()}})
    return {"observations":sorted(matches,key=lambda item:item["location"]["start_char"]),
            "semantic_status":"review_required"}
