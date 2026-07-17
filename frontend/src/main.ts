import { analyzeDocument, type AnalysisResult } from "./services/api";
import "./styles.css";

const app: HTMLElement = document.querySelector<HTMLElement>("#app") ?? (() => {
  throw new Error("화면을 초기화할 수 없습니다.");
})();

let selectedFile: File | null = null;

const formatBytes = (bytes: number) => {
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** index).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
};

const escapeHtml = (value: string) =>
  value.replace(/[&<>'"]/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#039;", '"': "&quot;",
  })[character] ?? character);

const list = (items: string[], empty = "없음") =>
  items.length ? `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>` : `<p class="muted">${empty}</p>`;

function renderUpload() {
  app.innerHTML = `
    <section class="page upload-page" aria-labelledby="page-title">
      <p class="eyebrow">MVP · 단일 문서 분석</p>
      <h1 id="page-title">AI 문서 분석·요약</h1>
      <p class="description">PDF, DOCX, TXT 문서 한 개를 선택하면 분석·요약·검증 결과를 제공합니다.</p>
      <label class="upload-box" for="document-file">
        <span class="upload-icon" aria-hidden="true">↑</span>
        <strong>분석할 문서를 선택하세요</strong>
        <span>PDF, DOCX, TXT · 최대 10MB · 한 번에 한 파일</span>
      </label>
      <input id="document-file" type="file" accept=".pdf,.docx,.txt" />
      <section id="file-info" class="file-info hidden" aria-live="polite"></section>
      <button id="analyze-button" class="primary" type="button" disabled>분석 &amp; 요약하기</button>
    </section>`;

  const input = document.querySelector<HTMLInputElement>("#document-file");
  const fileInfo = document.querySelector<HTMLElement>("#file-info");
  const button = document.querySelector<HTMLButtonElement>("#analyze-button");
  input?.addEventListener("change", () => {
    selectedFile = input.files?.[0] ?? null;
    if (!selectedFile || !fileInfo || !button) return;
    fileInfo.classList.remove("hidden");
    fileInfo.innerHTML = `<strong>선택한 파일</strong><dl><dt>파일 이름</dt><dd>${escapeHtml(selectedFile.name)}</dd><dt>파일 크기</dt><dd>${formatBytes(selectedFile.size)}</dd></dl>`;
    button.disabled = false;
  });
  button?.addEventListener("click", () => selectedFile && runAnalysis(selectedFile));
}

function renderLoading() {
  app.innerHTML = `<section class="page status-page" aria-live="polite"><div class="spinner" aria-hidden="true"></div><p class="eyebrow">처리 중</p><h1>문서를 분석하고 있습니다</h1><p class="description">텍스트 추출, AI 분석, 요약, 검증을 순서대로 진행하고 있습니다. 잠시만 기다려 주세요.</p></section>`;
}

function renderError(message: string, code?: string) {
  app.innerHTML = `<section class="page status-page error-page" aria-live="assertive"><p class="eyebrow">분석 실패</p><h1>결과를 만들지 못했습니다</h1><p class="error-message">${escapeHtml(message)}</p>${code ? `<p class="error-code">오류 코드: ${escapeHtml(code)}</p>` : ""}<button id="back-button" class="secondary" type="button">다른 파일 선택하기</button></section>`;
  document.querySelector("#back-button")?.addEventListener("click", () => {
    selectedFile = null;
    renderUpload();
  });
}

function renderResult(result: AnalysisResult) {
  const { document: documentInfo, analysis, summary, validation } = result;
  const issues = validation.issues.length
    ? validation.issues.map((issue) => `<article class="issue"><h3>${escapeHtml(issue.category)}</h3><p><strong>이유</strong> ${escapeHtml(issue.reason)}</p><p><strong>원문 근거</strong> ${escapeHtml(issue.source_evidence || "원문 근거 없음 — 사람이 직접 대조해야 합니다.")}</p><p><strong>확인할 항목</strong> ${escapeHtml(issue.human_review_item)}</p></article>`).join("")
    : `<p class="muted">확인할 문제가 없습니다.</p>`;
  app.innerHTML = `
    <section class="page result-page" aria-labelledby="result-title">
      <div class="result-header"><div><p class="eyebrow">분석 완료</p><h1 id="result-title">문서 분석 결과</h1></div><button id="new-analysis" class="secondary" type="button">새 문서 분석</button></div>
      <section class="card"><h2>문서 정보</h2><dl class="metadata"><dt>파일 이름</dt><dd>${escapeHtml(documentInfo.filename)}</dd><dt>형식</dt><dd>${escapeHtml(documentInfo.extension)}</dd><dt>파일 크기</dt><dd>${formatBytes(documentInfo.size_bytes)}</dd><dt>추출 텍스트 길이</dt><dd>${documentInfo.text_length.toLocaleString()}자</dd></dl></section>
      <section class="card"><h2>분석 결과</h2><p><strong>주제</strong> ${escapeHtml(analysis.topic)}</p><h3>핵심 문장</h3>${list(analysis.key_sentences)}<h3>주요 키워드</h3>${list(analysis.keywords)}<h3>분석 단계 검토 후보</h3>${analysis.review_items.length ? `<ul>${analysis.review_items.map((item) => `<li><strong>${escapeHtml(item.category)}</strong> — ${escapeHtml(item.reason)}</li>`).join("")}</ul>` : `<p class="muted">없음</p>`}</section>
      <section class="card"><h2>요약 결과</h2><p><strong>문서 개요</strong> ${escapeHtml(summary.document_overview)}</p><p><strong>문서 목적</strong> ${escapeHtml(summary.document_purpose)}</p><h3>주요 내용</h3>${list(summary.key_points)}<p><strong>결론 또는 핵심 메시지</strong> ${escapeHtml(summary.conclusion_or_key_message)}</p></section>
      <section class="card"><h2>검증 결과 <span class="badge ${validation.passed ? "pass" : "review"}">${validation.passed ? "검토 항목 없음" : "사람의 확인 필요"}</span></h2><h3>문제 목록</h3>${issues}<h3>사람이 확인할 항목</h3>${list(validation.human_review_items, "추가 확인 항목이 없습니다.")}</section>
    </section>`;
  document.querySelector("#new-analysis")?.addEventListener("click", () => {
    selectedFile = null;
    renderUpload();
  });
}

async function runAnalysis(file: File) {
  renderLoading();
  try {
    renderResult(await analyzeDocument(file));
  } catch (error) {
    const message = error instanceof Error ? error.message : "알 수 없는 오류가 발생했습니다.";
    const code = error && typeof error === "object" && "code" in error && typeof error.code === "string"
      ? error.code
      : undefined;
    renderError(message, code);
  }
}

renderUpload();
