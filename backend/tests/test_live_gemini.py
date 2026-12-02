import os

import pytest

from backend.app.db.models import EvidenceState
from backend.app.interviews.providers import (
    GeminiQuestionProvider,
    PlannedCriterion,
    QuestionPlan,
)

pytestmark = pytest.mark.live_gemini


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEMINI_TEST") != "1",
    reason="set RUN_LIVE_GEMINI_TEST=1 with Gemini credentials to call the live provider",
)
def test_live_gemini_structured_question_generation():
    provider = GeminiQuestionProvider(
        api_key=os.environ["GEMINI_API_KEY"],
        model_name=os.environ["GEMINI_MODEL"],
        timeout_seconds=30,
        max_output_tokens=1024,
    )
    result = provider.generate(
        QuestionPlan(
            stage="Technical screen",
            focus=None,
            question_count=1,
            criteria=[
                PlannedCriterion(
                    criterion_id="synthetic-criterion",
                    name="Python",
                    description="Production Python engineering",
                    category="skill",
                    source_gap_state=EvidenceState.not_evidenced,
                    evidence={},
                )
            ],
        )
    )
    assert len(result.output.questions) == 1
    assert result.output.questions[0].criterion_id == "synthetic-criterion"
