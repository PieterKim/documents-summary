from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.core.errors import DocumentProcessingError


def _extract_txt(content: bytes) -> str:
    return content.decode("utf-8-sig")


def _extract_pdf(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _extract_docx(content: bytes) -> str:
    docx_document = Document(BytesIO(content))
    paragraphs = [paragraph.text for paragraph in docx_document.paragraphs]
    tables = [cell.text for table in docx_document.tables for row in table.rows for cell in row.cells]
    return "\n".join(paragraphs + tables)


def _clean(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def extract_text(content_or_document, extension: str | None = None) -> str:
    document = content_or_document if hasattr(content_or_document, "data") else None
    content = document.data if document else content_or_document
    extension = (extension or Path(document.filename).suffix).lower() if document or extension else ""
    if not content:
        raise DocumentProcessingError("빈 문서는 텍스트를 추출할 수 없습니다.", code="EMPTY_FILE")
    if extension not in {".txt", ".pdf", ".docx"}:
        raise DocumentProcessingError("지원 형식은 PDF, DOCX, TXT입니다.", code="UNSUPPORTED_FILE_TYPE")
    try:
        if extension == ".txt":
            text = _extract_txt(content)
        elif extension == ".pdf":
            text = _extract_pdf(content)
        elif extension == ".docx":
            text = _extract_docx(content)
        else:
            raise DocumentProcessingError("지원하지 않는 파일 형식입니다.", code="UNSUPPORTED_FILE_TYPE")
    except DocumentProcessingError:
        raise
    except Exception as exc:
        raise DocumentProcessingError(
            "문서를 읽을 수 없습니다. 파일이 손상되지 않았는지 확인해 주세요.",
            code="EXTRACTION_FAILED",
        ) from exc

    cleaned = _clean(text)
    if not cleaned:
        raise DocumentProcessingError(
            "문서에서 추출할 텍스트가 없습니다. 텍스트가 포함된 문서를 업로드해 주세요.",
            code="NO_EXTRACTED_TEXT",
        )
    if document is not None:
        document.extracted_text = cleaned
        document.status["extraction"] = "completed"
    return cleaned
