from fastapi import FastAPI

from app.api.routes.documents import mvp_router as documents_router
from app.api.routes.health import router as health_router
from app.core.errors import DocumentProcessingError, document_error_handler

app = FastAPI(title="AI 문서 분석·요약 API", version="0.1.0")
app.add_exception_handler(DocumentProcessingError, document_error_handler)
app.include_router(health_router)
app.include_router(documents_router)
"""
from fastapi import FastAPI

from app.api.routes.documents import router as documents_router
from app.api.routes.health import router as health_router

app = FastAPI(title="AI 문서 분석·요약 API", version="0.1.0")
app.include_router(health_router)
app.include_router(documents_router)
"""
