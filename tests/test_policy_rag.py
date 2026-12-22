from fraudcapstone.policy_rag import PolicyRetriever


def test_policy_retrieval_returns_versioned_citations(policy_dir):
    retriever = PolicyRetriever(policy_dir)
    result = retriever.retrieve(
        "unauthorized transaction location mismatch unrecognized device authentication evidence human review",
        document="FinTrust Card Dispute and Fraud Review Policy",
        version="1.0",
    )
    assert result.abstained is False
    assert result.citations
    citation = result.citations[0]
    assert citation.document == "FinTrust Card Dispute and Fraud Review Policy"
    assert citation.version == "1.0"
    assert citation.section
    assert citation.chunk_id
    assert citation.text


def test_policy_retrieval_abstains_when_evidence_missing(policy_dir):
    retriever = PolicyRetriever(policy_dir)
    result = retriever.retrieve("xyzzy quantum unrelated gibberish")
    assert result.abstained is True
    assert result.citations == []
    assert "policy evidence is missing" in result.abstention_reason
