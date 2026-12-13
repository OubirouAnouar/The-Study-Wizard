from threading import Lock
import unicodedata

import pymupdf

from ..core.errors import IngestionError

# MuPDF ne permet pas plusieurs opérations simultanées dans le même processus.
_pdf_lock = Lock()


def pages(data: bytes) -> list[tuple[int, str]]:
    if not data.startswith(b"%PDF-"):
        raise IngestionError(422, "INVALID_PDF", "Le fichier est un PDF invalide.")
    result = []
    try:
        with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise IngestionError(422, "ENCRYPTED_PDF", "Le PDF est protégé par mot de passe.")
            for page in document:
                raw = unicodedata.normalize("NFC", page.get_text("text", sort=True))
                cleaned = "".join(" " if unicodedata.category(c) in {"Cc", "Cs"} or c == "�" else c for c in raw)
                text = " ".join(cleaned.split())
                if any(c.isalnum() for c in text):
                    result.append((page.number + 1, text))
    except (ValueError, RuntimeError) as exc:
        raise IngestionError(422, "INVALID_PDF", "Impossible de lire le PDF.") from exc
    if not result:
        raise IngestionError(422, "PDF_NO_TEXT", "PDF sans texte exploitable. Un scan nécessite un OCR.")
    return result
