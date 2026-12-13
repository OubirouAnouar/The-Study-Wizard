from collections.abc import AsyncIterator

from fastapi import Depends, HTTPException, Request
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from ..core.config import Settings
from ..core.security import auth_settings

PDF_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "additionalProperties": False,
    "properties": {"file": {"type": "string", "format": "binary"}},
}}}}}


class BodyTooLarge(MultiPartException):
    pass


async def pdf_form(request: Request, settings: Settings = Depends(auth_settings)) -> AsyncIterator[UploadFile]:
    if request.headers.get("content-type", "").partition(";")[0].lower() != "multipart/form-data":
        raise HTTPException(415, "Un formulaire multipart/form-data est requis.")
    # Borner aussi la réception sur disque, y compris sans Content-Length.
    async def bounded_stream():
        received = 0
        async for block in request.stream():
            received += len(block)
            if received > settings.pdf_max_bytes + 65536:
                raise BodyTooLarge("Formulaire trop volumineux.")
            yield block

    try:
        form = await MultiPartParser(request.headers, bounded_stream(), max_files=1, max_fields=0).parse()
    except BodyTooLarge:
        raise HTTPException(413, "Formulaire PDF trop volumineux.") from None
    except MultiPartException:
        raise HTTPException(422, "Un seul champ fichier nommé file est attendu.") from None
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise HTTPException(422, "Champ file manquant.")
        yield file
    finally:
        await form.close()
