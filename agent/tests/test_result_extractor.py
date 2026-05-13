import pytest
import os

from agent.result_extractor import extract_result, CoverageResult


def test_extract_returns_coverage_result_type():
    result = extract_result("", procedure="MRI")
    assert isinstance(result, CoverageResult)


def test_empty_transcript_returns_zero_confidence():
    result = extract_result("", procedure="MRI")
    assert result.confidence == 0.0
    assert result.covered is None


def test_extract_covered_with_copay():
    # This test calls Gemini API — requires GOOGLE_API_KEY set
    if not os.getenv("GOOGLE_API_KEY"):
        pytest.skip("GOOGLE_API_KEY not set")
    transcript = """
    Agent: Is MRI Scan covered under this plan?
    Rep: Yes, MRI scans are covered as an in-network benefit.
    Agent: What is the copay?
    Rep: Your copay is $200 per visit.
    Agent: And the coinsurance?
    Rep: After your deductible, you pay 20% coinsurance.
    Agent: Has the deductible been met?
    Rep: Yes, your deductible has been met for this year.
    Agent: Is prior authorization required?
    Rep: Yes, you will need a prior authorization before the procedure.
    """
    result = extract_result(transcript, procedure="MRI Scan")
    assert result.covered is True
    assert result.copay == 200
    assert result.coinsurance == 20
    assert result.deductible_met is True
    assert result.prior_auth_required is True
