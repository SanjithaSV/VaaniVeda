import os
import uuid
import wave
from pathlib import Path
from typing import Optional, Tuple

from fastapi import HTTPException, UploadFile
from mutagen import File as MutagenFile

from app.config import settings

ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac", ".mp4"}
ALLOWED_MIME_PREFIXES = (
    "audio/",
    "video/webm",
    "video/mp4",
    "application/octet-stream",
)


def validate_audio_file(filename: str, content_type: Optional[str], size_bytes: int) -> Tuple[str, str]:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format '{ext or 'unknown'}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    mime = (content_type or "application/octet-stream").lower().split(";")[0].strip()
    if not any(mime.startswith(prefix) for prefix in ALLOWED_MIME_PREFIXES):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported MIME type '{mime}'. Please upload a valid audio file.",
        )

    max_bytes = settings.max_audio_size_mb * 1024 * 1024
    if size_bytes <= 0:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file exceeds maximum allowed size of {settings.max_audio_size_mb} MB.",
        )

    return ext, mime


def extract_audio_duration(file_path: Path) -> Optional[float]:
    ext = file_path.suffix.lower()
    if ext == ".wav":
        try:
            with wave.open(str(file_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return round(frames / float(rate), 2)
        except Exception:
            pass
    try:
        audio = MutagenFile(str(file_path))
        if audio is not None and getattr(audio, "info", None) is not None:
            length = getattr(audio.info, "length", None)
            if length:
                return round(float(length), 2)
    except Exception:
        pass
    return None


async def save_uploaded_audio(upload: UploadFile) -> dict:
    content = await upload.read()
    ext, mime = validate_audio_file(
        filename=upload.filename or "recording.webm",
        content_type=upload.content_type,
        size_bytes=len(content),
    )
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    dest_path = settings.audio_dir_path / stored_filename
    dest_path.write_bytes(content)

    duration = extract_audio_duration(dest_path)
    return {
        "stored_filename": stored_filename,
        "original_filename": Path(upload.filename or f"recording{ext}").name,
        "mime_type": mime if mime != "application/octet-stream" else _guess_mime(ext),
        "file_size_bytes": len(content),
        "duration_seconds": duration,
        "file_path": dest_path,
    }


def _guess_mime(ext: str) -> str:
    return {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".webm": "audio/webm",
        ".ogg": "audio/ogg",
        ".flac": "audio/flac",
    }.get(ext, "audio/wav")


def get_audio_file_path(stored_filename: str) -> Optional[Path]:
    # Prevent path traversal by strictly taking basename
    safe_name = Path(stored_filename).name
    path = settings.audio_dir_path / safe_name
    if path.exists() and path.is_file():
        return path
    return None


def delete_audio_file(stored_filename: Optional[str]) -> None:
    if not stored_filename:
        return
    path = get_audio_file_path(stored_filename)
    if path and path.exists():
        try:
            os.remove(path)
        except OSError:
            pass
