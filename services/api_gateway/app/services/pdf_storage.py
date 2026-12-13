from pathlib import Path, PureWindowsPath
import re
from shutil import copyfileobj
from uuid import UUID

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

from ..core.config import Settings


def display_name(file: UploadFile) -> str:
    name = PureWindowsPath(file.filename or "").name
    if not name.lower().endswith(".pdf") or file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(415, "Un fichier PDF est requis.")
    if len(name) > 255 or re.search(r"[\x00-\x1f\x7f]", name):
        raise HTTPException(422, "Nom de fichier invalide.")
    return name


def original_path(settings: Settings, key: str) -> Path:
    root = settings.upload_dir.resolve()
    path = (root / key).resolve()
    if path.parent != root or not key or PureWindowsPath(key).name != key:
        raise HTTPException(503, "Clé de stockage invalide.")
    return path


def store_pdf(file: UploadFile, settings: Settings, document_id: UUID) -> Path:
    path = original_path(settings, f"{document_id}.pdf")
    if file.size is not None and file.size > settings.pdf_max_bytes:
        raise HTTPException(413, "PDF trop volumineux.")
    stream = file.file
    stream.seek(0, 2)
    if stream.tell() > settings.pdf_max_bytes:
        raise HTTPException(413, "PDF trop volumineux.")
    stream.seek(0)
    if stream.read(5) != b"%PDF-":
        raise HTTPException(422, "Signature PDF invalide.")
    stream.seek(0)
    try:
        pdf = PdfReader(stream, strict=True)
        valid = not pdf.is_encrypted and len(pdf.pages) > 0
    except OSError:
        raise HTTPException(503, "Lecture temporaire du PDF impossible.") from None
    except Exception:
        valid = False
    if not valid:
        raise HTTPException(422, "PDF illisible, chiffré ou sans page.")
    stream.seek(0)
    created = False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            created = True
            copyfileobj(stream, out, length=65536)
    except OSError:
        if created:
            path.unlink(missing_ok=True)
        raise HTTPException(503, "Stockage des PDF indisponible.") from None
    return path
