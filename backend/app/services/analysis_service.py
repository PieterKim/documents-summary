import re
from collections import Counter


STOPWORDS = {
    "그리고", "그러나", "대한", "위해", "통해", "있는", "있습니다", "합니다", "하는",
    "것으로", "수", "등", "및", "또한", "문서", "내용", "the", "and", "this", "that",
}


def analyze(text_or_document) -> dict:
    document = text_or_document if hasattr(text_or_document, "extracted_text") else None
    text = document.extracted_text if document else text_or_document
    sentences = [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+|\n+", text) if s.strip()]
    words = re.findall(r"[가-힣A-Za-z0-9]{2,}", text.lower())
    counts = Counter(word for word in words if word not in STOPWORDS)
    keywords = [word for word, _ in counts.most_common(8)]
    key_sentences = sentences[:3]
    topic = keywords[0] if keywords else "문서 분석"
    purpose = sentences[0] if sentences else "문서의 주요 내용을 파악합니다."
    key_points = sentences[:5] or [text[:200]]
    conclusion = sentences[-1] if sentences else text[:200]

    checks = []
    if re.search(r"\d", text):
        checks.append({"category": "수치·조건", "status": "확인 필요", "description": "문서에 포함된 숫자, 금액, 비율, 기간의 기준과 단위를 원문과 대조하세요."})
    if re.search(r"필요|예정|검토|가능|추후|미정", text):
        checks.append({"category": "모호한 표현", "status": "확인 필요", "description": "추가 확인이 필요한 표현이나 확정되지 않은 내용을 확인하세요."})
    if not checks:
        checks.append({"category": "일반 검토", "status": "확인 필요", "description": "요약 결과가 원문 전체의 의미와 일치하는지 최종 검토하세요."})

    result = {
        "topic": topic,
        "key_sentences": key_sentences,
        "keywords": keywords,
        "summary": {"purpose": purpose, "key_points": key_points, "conclusion": conclusion},
        "verification": checks,
        "review_checklist": [item["description"] for item in checks],
    }
    if document is not None:
        document.analysis = result
        document.status["analysis"] = "completed"
    return result


# MVP OpenAI 분석 흐름. 기존 규칙 기반 함수는 다른 후속 기능과의 호환을 위해 남겨두고,
# 현재 문서 분석 워크플로에서는 아래 함수를 사용한다.
import json

from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from app.api.schemas.document import AIAnalysis
from app.core.config import settings
from app.core.errors import DocumentProcessingError


ANALYSIS_SYSTEM_PROMPT = """
당신은 문서 분석 전문가입니다.
입력 문서의 내용을 근거로 주제, 핵심 문장, 주요 키워드, 추가 확인이 필요한 후보 항목만 분석합니다.
요약문을 생성하지 말고, 최종 검증이나 적합성 판정을 하지 마세요.
반드시 JSON 객체만 반환하세요.
키는 topic(string), key_sentences(string 배열), keywords(string 배열), review_items(object 배열)입니다.
review_items의 각 객체는 category(string), reason(string)을 가져야 합니다.
근거가 부족하면 review_items를 빈 배열로 반환하세요.
""".strip()


def analyze_document(text: str) -> dict:
    if not settings.openai_api_key:
        raise DocumentProcessingError(
            "OPENAI_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.",
            status_code=500,
            code="OPENAI_CONFIG_ERROR",
        )

    client = OpenAI(api_key=settings.openai_api_key)
    try:
        response = client.chat.completions.create(
            model=settings.openai_model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                {"role": "user", "content": text[: settings.max_analysis_chars]},
            ],
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("empty model response")
        return AIAnalysis.model_validate(json.loads(content)).model_dump()
    except OpenAIError as exc:
        raise DocumentProcessingError(
            "OpenAI 분석 서비스를 호출하지 못했습니다. 잠시 후 다시 시도하세요.",
            status_code=502,
            code="OPENAI_API_ERROR",
        ) from exc
    except (json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
        raise DocumentProcessingError(
            "OpenAI 응답 형식이 올바르지 않습니다.",
            status_code=502,
            code="OPENAI_RESPONSE_ERROR",
        ) from exc
