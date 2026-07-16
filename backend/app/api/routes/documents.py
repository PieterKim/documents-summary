from fastapi import APIRouter, File, UploadFile

from app.agents.workflow import run_document_workflow
from app.api.schemas.document import AnalysisResult

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/analyze", response_model=AnalysisResult, summary="문서 업로드 및 AI 분석")
async def analyze_document(file: UploadFile = File(...)) -> AnalysisResult:
    """문서를 업로드하고 추출·분석·요약·검증 결과를 한 번에 반환합니다."""
    return await run_document_workflow(file)


# main.py에서 사용하는 MVP 라우터 이름을 유지합니다.
mvp_router = router
