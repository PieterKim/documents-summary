import unittest

from pydantic import ValidationError

from app.api.schemas.document import ValidationIssue
from app.core.errors import DocumentProcessingError
from app.services.openai_service import _remove_code_fence
from app.services.result_service import ensure_validation_inputs


class ValidationPrerequisiteTests(unittest.TestCase):
    def test_missing_predecessor_results_raise_clear_error(self) -> None:
        with self.assertRaises(DocumentProcessingError) as raised:
            ensure_validation_inputs("원문", None, None)

        error = raised.exception
        self.assertEqual(error.status_code, 409)
        self.assertEqual(error.code, "VALIDATION_PREREQUISITE_REQUIRED")
        self.assertIn("선행 기능 결과가 필요합니다", error.message)

    def test_issue_category_is_limited_to_mvp_validation_items(self) -> None:
        with self.assertRaises(ValidationError):
            ValidationIssue(
                category="임의의 문제 유형",
                reason="근거 없는 유형은 허용하지 않습니다.",
                source_evidence="원문",
                human_review_item="원문을 확인하세요.",
            )

    def test_json_code_fence_is_removed_before_parsing(self) -> None:
        self.assertEqual(_remove_code_fence("```json\n{\"passed\": true}\n```"), '{"passed": true}')


if __name__ == "__main__":
    unittest.main()
