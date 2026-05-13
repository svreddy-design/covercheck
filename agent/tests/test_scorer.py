import pytest
from agent.training.scorer import score_call


def test_full_result_scores_high():
    result = {
        "covered": True,
        "copay": 200,
        "coinsurance": 20,
        "deductible_met": True,
        "prior_auth_required": False,
    }
    score = score_call(result, transcript="Agent successfully obtained all benefits information.")
    assert score >= 0.8


def test_empty_result_scores_zero():
    result = {
        "covered": None,
        "copay": None,
        "coinsurance": None,
        "deductible_met": None,
        "prior_auth_required": None,
    }
    score = score_call(result, transcript="")
    assert score == 0.0


def test_partial_result_scores_medium():
    result = {
        "covered": True,
        "copay": 200,
        "coinsurance": None,
        "deductible_met": None,
        "prior_auth_required": None,
    }
    score = score_call(result, transcript="Partial info obtained.")
    assert 0.3 <= score <= 0.7
