import pytest
from agent.payer_runner import load_payer_config, PayerRunner

def test_load_aetna_config():
    config = load_payer_config("aetna")
    assert config["phone"] is not None
    assert len(config["steps"]) > 0

def test_load_uhc_config():
    config = load_payer_config("uhc")
    assert config["phone"] is not None

def test_unknown_payer_raises():
    with pytest.raises(ValueError, match="Unknown payer"):
        load_payer_config("unknown_payer_xyz")

def test_payer_runner_builds_task_prompt():
    config = load_payer_config("aetna")
    prompt = PayerRunner._build_task_prompt(
        config,
        member_id="XYZ123",
        procedure="MRI Scan",
        npi="1234567890",
    )
    assert "MRI Scan" in prompt
    assert "XYZ123" in prompt
