FIELDS = ["covered", "copay", "coinsurance", "deductible_met", "prior_auth_required"]
WEIGHTS = {
    "covered": 0.35,
    "copay": 0.25,
    "coinsurance": 0.15,
    "deductible_met": 0.15,
    "prior_auth_required": 0.10,
}


def score_call(result: dict, transcript: str) -> float:
    if not result or not any(result.get(f) is not None for f in FIELDS):
        return 0.0
    score = sum(
        WEIGHTS[field]
        for field in FIELDS
        if result.get(field) is not None
    )
    return round(min(score, 1.0), 3)
