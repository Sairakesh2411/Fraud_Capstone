import json
from pathlib import Path

import pytest

from fraudcapstone.models import ComplaintSubmission

ROOT = Path(__file__).parents[1]


@pytest.fixture
def reference_submission() -> ComplaintSubmission:
    payload = json.loads((ROOT / "data" / "fixtures" / "reference_case.json").read_text())
    return ComplaintSubmission.model_validate(payload)


@pytest.fixture
def policy_dir() -> Path:
    return ROOT / "data" / "policies"
