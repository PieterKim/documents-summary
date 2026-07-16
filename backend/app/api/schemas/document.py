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
    category: str
    reason: str
    source_evidence: str
    human_review_item: str


class ValidationResult(BaseModel):
    passed: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    human_review_items: list[str] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    document: dict[str, str | int]
    extracted_text: str
    analysis: AIAnalysis
    summary: SummaryResult
    validation: ValidationResult


class SummaryRequest(BaseModel):
    extracted_text: str = Field(min_length=1)
    analysis: AIAnalysis


class SummaryResult(BaseModel):
    document_overview: str
    document_purpose: str
    key_points: list[str] = Field(default_factory=list)
    conclusion_or_key_message: str
