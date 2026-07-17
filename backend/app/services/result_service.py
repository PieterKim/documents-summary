import json

from openai import OpenAIError
from pydantic import ValidationError

from app.api.schemas.document import AIAnalysis, SummaryResult, ValidationResult
from app.core.config import settings
from app.core.errors import DocumentProcessingError
from app.services.openai_service import request_json_completion


SUMMARY_SYSTEM_PROMPT = """
You summarize a document using only the supplied source text and analysis.
Do not add facts, guesses, or stronger claims. Do not perform final validation.
Return JSON only with document_overview, document_purpose, key_points, and conclusion_or_key_message.
""".strip()

VALIDATION_SYSTEM_PROMPT = """
You are a Validator for an AI document analysis workflow.
Compare the source text, analysis, and summary for: omitted important content,
meaning mismatch, numbers and dates, conditions and exceptions, stronger claims,
and expressions requiring human confirmation.
Never create or edit facts. source_evidence must be copied exactly from source_text,
and a problem must not be reported as a fact without direct source evidence. If direct
evidence is unavailable, use an empty string and state that human review is required.
Use only these Korean categories: 중요 내용 누락, 원문과 요약의 의미 불일치,
수치와 날짜, 조건과 예외, 원문보다 강한 단정, 추가 확인이 필요한 표현.
Do not perform a final legal, business, or factual judgment; report items for human review.
Return JSON only with passed, issues, and human_review_items.
Each issue must contain category, reason, source_evidence, and human_review_item.
""".strip()

VALIDATION_RESPONSE_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "document_validation_result",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "passed": {"type": "boolean"},
                "issues": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "category": {
                                "type": "string",
                                "enum": [
                                    "중요 내용 누락",
                                    "원문과 요약의 의미 불일치",
                                    "수치와 날짜",
                                    "조건과 예외",
                                    "원문보다 강한 단정",
                                    "추가 확인이 필요한 표현",
                                ],
                            },
                            "reason": {"type": "string"},
                            "source_evidence": {"type": "string"},
                            "human_review_item": {"type": "string"},
                        },
                        "required": [
                            "category",
                            "reason",
                            "source_evidence",
                            "human_review_item",
                        ],
                    },
                },
                "human_review_items": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["passed", "issues", "human_review_items"],
        },
    },
}


def ensure_validation_inputs(
    source_text: str | None,
    analysis: AIAnalysis | None,
    summary: SummaryResult | None,
) -> None:
    """검증은 원문과 앞선 AI 결과가 모두 있어야만 시작합니다."""
    missing = []
    if not source_text or not source_text.strip():
        missing.append("원문 텍스트")
    if analysis is None:
        missing.append("AI 문서 분석 결과")
    if summary is None:
        missing.append("AI 요약 결과")
    if missing:
        raise DocumentProcessingError(
            f"검증을 시작할 수 없습니다. 선행 기능 결과가 필요합니다: {', '.join(missing)}",
            status_code=409,
            code="VALIDATION_PREREQUISITE_REQUIRED",
        )


def generate_summary(extracted_text: str, analysis: AIAnalysis) -> dict:
    prompt = json.dumps(
        {
            "extracted_text": extracted_text[: settings.max_analysis_chars],
            "analysis": analysis.model_dump(),
        },
        ensure_ascii=False,
    )
    try:
        response_data = request_json_completion(
            SUMMARY_SYSTEM_PROMPT,
            prompt,
            {"type": "json_object"},
        )
        return SummaryResult.model_validate(response_data).model_dump()
    except OpenAIError as exc:
        raise DocumentProcessingError(
            "OpenAI 요약 서비스를 호출하지 못했습니다. 잠시 후 다시 시도하세요.",
            status_code=502,
            code="OPENAI_API_ERROR",
        ) from exc
    except (ValidationError, ValueError, TypeError) as exc:
        raise DocumentProcessingError(
            "OpenAI 요약 응답 형식이 올바르지 않습니다.",
            status_code=502,
            code="OPENAI_RESPONSE_ERROR",
        ) from exc


def generate_validation(
    extracted_text: str,
    analysis: AIAnalysis | None,
    summary: SummaryResult | None,
) -> dict:
    ensure_validation_inputs(extracted_text, analysis, summary)
    assert analysis is not None and summary is not None

    prompt = json.dumps(
        {
            "source_text": extracted_text[: settings.max_analysis_chars],
            "analysis": analysis.model_dump(),
            "summary": summary.model_dump(),
        },
        ensure_ascii=False,
    )
    try:
        response_data = request_json_completion(
            VALIDATION_SYSTEM_PROMPT,
            prompt,
            VALIDATION_RESPONSE_SCHEMA,
        )
        result = ValidationResult.model_validate(response_data)
        unverified_items = []
        for issue in result.issues:
            if issue.source_evidence and issue.source_evidence not in extracted_text:
                issue.source_evidence = ""
                unverified_items.append(
                    f"{issue.category}: 검증 Agent가 반환한 근거가 원문과 정확히 일치하는지 사람이 확인해야 합니다."
                )
            if not issue.source_evidence:
                unverified_items.append(
                    f"{issue.category}: 원문 근거가 없어 사람이 원문과 직접 대조해야 합니다."
                )
        if unverified_items:
            result.human_review_items = list(dict.fromkeys(result.human_review_items + unverified_items))
        if result.issues:
            result.passed = False
        return result.model_dump()
    except OpenAIError as exc:
        raise DocumentProcessingError(
            "OpenAI 검증 서비스를 호출하지 못했습니다. 잠시 후 다시 시도하세요.",
            status_code=502,
            code="OPENAI_VALIDATION_API_ERROR",
        ) from exc
    except (ValidationError, ValueError, TypeError) as exc:
        raise DocumentProcessingError(
            "OpenAI 검증 응답 형식이 올바르지 않습니다.",
            status_code=502,
            code="OPENAI_VALIDATION_RESPONSE_ERROR",
        ) from exc
