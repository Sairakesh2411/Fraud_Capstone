from fraudcapstone.models import ComplaintSubmission, EvidenceBundle, EvidenceItem


class EvidenceService:
    """Read-only synthetic evidence adapter.

    In production these methods would call approved internal banking APIs. Here they normalize
    submitted reference data and deterministic synthetic telemetry without exposing write actions.
    """

    def collect(self, submission: ComplaintSubmission) -> EvidenceBundle:
        tx = submission.transaction_id
        customer = submission.customer_id
        transaction = EvidenceItem(
            evidence_id=f"EV-TXN-{tx}",
            source="synthetic_transaction_api",
            evidence_type="transaction_details",
            summary=(
                f"{submission.currency} {submission.transaction_amount:,.2f} "
                f"{submission.channel} payment to {submission.merchant_or_beneficiary}; "
                f"status {submission.transaction_status}."
            ),
            observed_at=submission.transaction_timestamp,
            attributes={
                "transaction_id": tx,
                "amount": submission.transaction_amount,
                "currency": submission.currency,
                "channel": submission.channel,
                "merchant_or_beneficiary": submission.merchant_or_beneficiary,
                "status": submission.transaction_status,
                "transaction_location": submission.transaction_location,
            },
        )
        device_state = "recognized" if submission.device_recognized else "unrecognized"
        if submission.device_recognized is None:
            device_state = "unknown"
        device = EvidenceItem(
            evidence_id=f"EV-DEV-{tx}",
            source="synthetic_device_signal_api",
            evidence_type="device_recognition",
            summary=f"Transaction-associated device is {device_state} for customer {customer}.",
            observed_at=submission.transaction_timestamp,
            attributes={
                "customer_id": customer,
                "device_recognized": submission.device_recognized,
            },
        )
        history = EvidenceItem(
            evidence_id=f"EV-HIST-{customer}",
            source="synthetic_customer_history_api",
            evidence_type="customer_history",
            summary=f"Customer has {submission.prior_disputes} prior dispute(s) on record.",
            observed_at=submission.transaction_timestamp,
            attributes={
                "customer_id": customer,
                "prior_disputes": submission.prior_disputes,
                "customer_confirmed": submission.customer_confirmed,
            },
        )
        authentication = EvidenceItem(
            evidence_id=f"EV-AUTH-{tx}",
            source="synthetic_authentication_api",
            evidence_type="authentication_evidence",
            summary=f"Authentication evidence status is {submission.auth_evidence_status}.",
            observed_at=submission.transaction_timestamp,
            attributes={
                "transaction_id": tx,
                "auth_evidence_status": submission.auth_evidence_status,
                "login_event_available": submission.auth_evidence_status == "confirmed",
            },
        )
        return EvidenceBundle(
            transaction=transaction,
            device=device,
            customer_history=history,
            authentication=authentication,
        )
