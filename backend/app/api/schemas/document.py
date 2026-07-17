from typing import Literal

from pydantic import BaseModel, Field


class ReviewItem(BaseModel):
    category: str
    reason: str


class AIAnalysis(BaseModel):
    topic: str
    key_sentences: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    review_items: list[ReviewItem] = Field(default_factory=list)


class SummaryResult(BaseModel):
    document_overview: str
    document_purpose: str
    key_points: list[str] = Field(default_factory=list)
    conclusion_or_key_message: str


class ValidationIssue(BaseModel):
    category: Literal[
        "중요 내용 누락",
        "원문과 요약의 의미 불일치",
        "수치와 날짜",
        "조건과 예외",
        "원문보다 강한 단정",
        "추가 확인이 필요한 표현",
    ]
    reason: str
    source_evidence: str
    human_review_item: str


class ValidationResult(BaseModel):
    passed: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    human_review_items: list[str] = Field(default_factory=list)


class ValidationRequest(BaseModel):
    """요약 검증 Agent가 비교할 선행 단계 결과입니다."""

    source_text: str | None = None
    analysis: AIAnalysis | None = None
    summary: SummaryResult | None = None


class AnalysisResult(BaseModel):
    document: dict[str, str | int]
    extracted_text: str
    analysis: AIAnalysis
    summary: SummaryResult
    validation: ValidationResult


class SummaryRequest(BaseModel):
    extracted_text: str = Field(min_length=1)
    analysis: AIAnalysis
