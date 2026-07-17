"""OpenAI JSON 응답을 요청하고 안전하게 파싱하는 공통 서비스입니다."""

import json
from typing import Any

from openai import OpenAI

from app.core.config import settings
from app.core.errors import DocumentProcessingError


def request_json_completion(
    system_prompt: str,
    user_content: str,
    response_format: dict[str, Any],
) -> dict[str, Any]:
    """설정된 모델에 JSON 응답을 요청합니다.

    OpenAI 통신 오류와 응답 형식 오류는 호출한 기능에서 각자의 사용자용
    오류 메시지로 변환할 수 있도록 그대로 전달합니다.
    """
    if not settings.openai_api_key:
        raise DocumentProcessingError(
            "OPENAI_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.",
            status_code=500,
            code="OPENAI_CONFIG_ERROR",
        )

    response = OpenAI(api_key=settings.openai_api_key).chat.completions.create(
        model=settings.openai_model,
        temperature=0,
        response_format=response_format,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("empty model response")
    return json.loads(_remove_code_fence(content))


def _remove_code_fence(content: str) -> str:
    content = content.strip()
    if not content.startswith("```"):
        return content
    return content.removeprefix("```").removeprefix("json").removesuffix("```").strip()
