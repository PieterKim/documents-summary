from app.services.document_service import read_and_validate
from app.services.extraction_service import extract_text
from app.services.analysis_service import analyze_document
from app.services.result_service import generate_summary
from app.services.result_service import generate_validation
from app.api.schemas.document import AIAnalysis, SummaryResult


async def run_document_workflow(file):
    content, filename, extension = await read_and_validate(file)
    text = extract_text(content, extension)
    analysis = analyze_document(text)
    summary = generate_summary(text, AIAnalysis.model_validate(analysis))
    return {
        "document": {
            "filename": filename,
            "extension": extension,
            "size_bytes": len(content),
            "text_length": len(text),
        },
        "extracted_text": text,
        "analysis": analysis,
        "summary": summary,
        "validation": generate_validation(
            text,
            AIAnalysis.model_validate(analysis),
            SummaryResult.model_validate(summary),
        ),
    }
