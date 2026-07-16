import json

from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from app.api.schemas.document import AIAnalysis, SummaryResult, ValidationResult
from app.core.config import settings
from app.core.errors import DocumentProcessingError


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
or be an empty string when no direct evidence exists. Do not perform a final legal,
business, or factual judgment; report items for human review.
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
                            "category": {"type": "string"},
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


def _client() -> OpenAI:
    if not settings.openai_api_key:
        raise DocumentProcessingError(
            "OPENAI_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.",
            status_code=500,
            code="OPENAI_CONFIG_ERROR",
        )
    return OpenAI(api_key=settings.openai_api_key)


def _json_response(response) -> dict:
    content = response.choices[0].message.content
    if not content:
        raise ValueError("empty model response")
    content = content.strip()
    if content.startswith("```"):
        content = content.removeprefix("```").removeprefix("json").removesuffix("```").strip()
    return json.loads(content)


def generate_summary(extracted_text: str, analysis: AIAnalysis) -> dict:
    prompt = json.dumps(
        {
            "extracted_text": extracted_text[: settings.max_analysis_chars],
            "analysis": analysis.model_dump(),
        },
        ensure_ascii=False,
    )
    try:
        response = _client().chat.completions.create(
            model=settings.openai_model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        return SummaryResult.model_validate(_json_response(response)).model_dump()
    except OpenAIError as exc:
        raise DocumentProcessingError(
            "OpenAI 요약 서비스를 호출하지 못했습니다. 잠시 후 다시 시도하세요.",
            status_code=502,
            code="OPENAI_API_ERROR",
        ) from exc
    except (json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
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
    if not extracted_text.strip() or analysis is None or summary is None:
        raise DocumentProcessingError(
            "검증을 위해 원문 텍스트, AI 분석 결과, AI 요약 결과가 모두 필요합니다.",
            status_code=400,
            code="VALIDATION_INPUT_INSUFFICIENT",
        )

    prompt = json.dumps(
        {
            "source_text": extracted_text[: settings.max_analysis_chars],
            "analysis": analysis.model_dump(),
            "summary": summary.model_dump(),
        },
        ensure_ascii=False,
    )
    try:
        response = _client().chat.completions.create(
            model=settings.openai_model,
            temperature=0,
            response_format=VALIDATION_RESPONSE_SCHEMA,
            messages=[
                {"role": "system", "content": VALIDATION_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        result = ValidationResult.model_validate(_json_response(response))
        unverified_items = []
        for issue in result.issues:
            if issue.source_evidence and issue.source_evidence not in extracted_text:
                issue.source_evidence = ""
                unverified_items.append(
                    f"{issue.category}: 검증 Agent가 반환한 근거가 원문과 정확히 일치하는지 사람이 확인해야 합니다."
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
    except (json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
        raise DocumentProcessingError(
            "OpenAI 검증 응답 형식이 올바르지 않습니다.",
            status_code=502,
            code="OPENAI_VALIDATION_RESPONSE_ERROR",
        ) from exc
