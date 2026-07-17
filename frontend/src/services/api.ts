export type ReviewItem = {
  category: string;
  reason: string;
};

export type AnalysisResult = {
  document: {
    filename: string;
    extension: string;
    size_bytes: number;
    text_length: number;
  };
  extracted_text: string;
  analysis: {
    topic: string;
    key_sentences: string[];
    keywords: string[];
    review_items: ReviewItem[];
  };
  summary: {
    document_overview: string;
    document_purpose: string;
    key_points: string[];
    conclusion_or_key_message: string;
  };
  validation: {
    passed: boolean;
    issues: Array<{
      category: string;
      reason: string;
      source_evidence: string;
      human_review_item: string;
    }>;
    human_review_items: string[];
  };
};

type ApiErrorBody = { error?: { code?: string; message?: string } };

export class ApiError extends Error {
  constructor(message: string, readonly code?: string) {
    super(message);
    this.name = "ApiError";
  }
}

export async function analyzeDocument(file: File): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append("file", file);

  let response: Response;
  try {
    response = await fetch("/api/documents/analyze", { method: "POST", body: formData });
  } catch {
    throw new ApiError("서버에 연결하지 못했습니다. 백엔드가 실행 중인지 확인해 주세요.");
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    throw new ApiError(body.error?.message ?? "문서 분석 중 오류가 발생했습니다.", body.error?.code);
  }
  return (await response.json()) as AnalysisResult;
}
