from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import DocumentProcessingError


@dataclass
class Document:
    id: str
    filename: str
    content_type: str | None
    data: bytes
    status: dict[str, str] = field(default_factory=lambda: {"input": "received"})
    extracted_text: str = ""
    analysis: dict[str, Any] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)
    validation: dict[str, Any] = field(default_factory=dict)


documents: dict[str, Document] = {}


def create_document(filename: str, content_type: str | None, data: bytes) -> Document:
    document = Document(str(uuid4()), filename, content_type, data)
    documents[document.id] = document
    return document


def get_document(document_id: str) -> Document | None:
    return documents.get(document_id)


def validate_document(document: Document) -> dict[str, Any]:
    extension = Path(document.filename).suffix.lower()
    errors: list[str] = []
    if extension not in settings.allowed_extensions:
        errors.append("지원 형식은 PDF, DOCX, TXT입니다.")
    if len(document.data) > settings.max_file_size_bytes:
        errors.append("파일 크기는 10MB 이하여야 합니다.")
    if not document.data:
        errors.append("빈 파일은 분석할 수 없습니다.")
    result = {"valid": not errors, "errors": errors, "extension": extension, "size": len(document.data)}
    document.status["input"] = "validated" if not errors else "invalid"
    return result


async def read_and_validate(file: UploadFile) -> tuple[bytes, str, str]:
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()
    if extension not in settings.allowed_extensions:
        raise DocumentProcessingError(
            "지원하지 않는 파일 형식입니다. PDF, DOCX, TXT 파일만 업로드할 수 있습니다.",
            code="UNSUPPORTED_FILE_TYPE",
        )

    content = await file.read()
    if len(content) > settings.max_file_size_bytes:
        raise DocumentProcessingError(
            "파일 크기가 10MB를 초과했습니다.", code="FILE_TOO_LARGE"
        )
    if not content:
        raise DocumentProcessingError(
            "빈 파일입니다. 분석할 내용이 있는 문서를 업로드해 주세요.",
            code="EMPTY_FILE",
        )
    return content, filename, extension
