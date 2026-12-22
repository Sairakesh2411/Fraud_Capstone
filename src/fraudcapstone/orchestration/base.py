from typing import Protocol

from fraudcapstone.models import ComplaintSubmission, InvestigationReport


class InvestigationRuntime(Protocol):
    def investigate(self, submission: ComplaintSubmission) -> InvestigationReport:
        """Run evidence agents and return a non-final routing recommendation."""
