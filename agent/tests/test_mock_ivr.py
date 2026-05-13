import pytest
from agent.mock_ivr.scripts.aetna import AETNA_SCRIPT

def test_aetna_script_has_required_step_types():
    step_types = [s["type"] for s in AETNA_SCRIPT]
    assert "prompt" in step_types
    assert "expect" in step_types
    assert "rep" in step_types

def test_aetna_script_has_hold_step():
    step_types = [s["type"] for s in AETNA_SCRIPT]
    assert "hold" in step_types

def test_aetna_script_last_step_is_rep_answer():
    last = AETNA_SCRIPT[-1]
    assert last["type"] == "rep_answer"
    assert "covered" in last["text"].lower() or "benefit" in last["text"].lower()

def test_aetna_script_rep_answer_has_copay():
    rep_answers = [s for s in AETNA_SCRIPT if s["type"] == "rep_answer"]
    assert len(rep_answers) > 0
    assert "$200" in rep_answers[0]["text"]
