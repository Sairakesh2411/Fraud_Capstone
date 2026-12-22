import re
from typing import Protocol

from fraudcapstone.models import ComplaintExtraction, ComplaintSubmission


class ComplaintExtractor(Protocol):
    def extract(self, submission: ComplaintSubmission) -> ComplaintExtraction:
        """Extract constrained complaint facts and explicitly identify unknowns."""


class DeterministicComplaintExtractor:
    """Offline-safe stand-in for an approved GenAI extraction endpoint.

    The adapter mirrors the production contract: constrained JSON-like output, source facts,
    unknown-field identification, and validation flags. A real deployment can implement the same
    protocol with an approved LLM while retaining schema validation and abstention behavior.
    """

    def extract(self, submission: ComplaintSubmission) -> ComplaintExtraction:
        text = submission.complaint_text.lower()
        facts = {
            "customer_id": submission.customer_id,
            "transaction_id": submission.transaction_id,
            "amount": submission.transaction_amount,
            "currency": submission.currency,
            "channel": submission.channel,
            "merchant_or_beneficiary": submission.merchant_or_beneficiary,
            "customer_location": submission.customer_location,
            "transaction_location": submission.transaction_location,
            "alleged_by_customer": self._allegation_phrase(text, submission.allegation_type.value),
        }
        unknown_fields: list[str] = []
        validation_flags: list[str] = []
        if submission.transaction_location is None:
            unknown_fields.append("transaction_location")
        if submission.device_recognized is None:
            unknown_fields.append("device_recognized")
        if submission.auth_evidence_status in {"pending", "unavailable"}:
            unknown_fields.append("authentication_evidence")
            validation_flags.append("authentication_evidence_not_final")
        if submission.customer_confirmed is None:
            unknown_fields.append("customer_confirmation")
        if (
            submission.transaction_location
            and submission.customer_location.lower() != submission.transaction_location.lower()
        ):
            validation_flags.append("customer_transaction_location_mismatch")
        if submission.device_recognized is False:
            validation_flags.append("device_unrecognized")
        if submission.allegation_type.value == "duplicate" and "duplicate" not in text:
            validation_flags.append("allegation_type_not_explicit_in_text")
        if submission.allegation_type.value == "unauthorized" and not re.search(
            r"not authorize|unauthori[sz]ed|did not make", text
        ):
            validation_flags.append("unauthorized_claim_not_explicit_in_text")

        summary = (
            f"Customer {submission.customer_id} alleges {submission.allegation_type.value.replace('_', ' ')} "
            f"for {submission.currency} {submission.transaction_amount:,.2f} transaction "
            f"{submission.transaction_id} at {submission.merchant_or_beneficiary}. "
            f"Reported customer location: {submission.customer_location}; transaction-associated location: "
            f"{submission.transaction_location or 'unknown'}."
        )
        return ComplaintExtraction(
            allegation_category=submission.allegation_type,
            facts=facts,
            summary=summary,
            unknown_fields=unknown_fields,
            validation_flags=validation_flags,
        )

    @staticmethod
    def _allegation_phrase(text: str, allegation: str) -> str:
        if allegation == "unauthorized" and re.search(r"not authorize|unauthori[sz]ed|did not make", text):
            return "customer states the payment was not authorized"
        if allegation == "duplicate" and "duplicate" in text:
            return "customer states the payment was duplicated"
        return "customer alleges a suspicious or incorrect payment"
