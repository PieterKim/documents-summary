from fastapi import Request
from fastapi.responses import JSONResponse


class DocumentProcessingError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "DOCUMENT_ERROR"):
        self.message = message
        self.status_code = status_code
        self.code = code


def bad_request(message: str) -> DocumentProcessingError:
    return DocumentProcessingError(message)


def not_found(identifier: str) -> DocumentProcessingError:
    return DocumentProcessingError(f"문서를 찾을 수 없습니다: {identifier}", status_code=404, code="NOT_FOUND")


async def document_error_handler(_: Request, exc: DocumentProcessingError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )
