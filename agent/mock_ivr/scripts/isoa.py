ISOA_SCRIPT = [
    {
        "type": "prompt",
        "text": (
            "Thank you for calling SISCO Benefits, administrator for ISO Student Health Insurance. "
            "For benefits verification, please state the member's ID number."
        ),
    },
    {"type": "expect", "timeout_s": 8},
    {
        "type": "prompt",
        "text": "Thank you. Please state the member's date of birth.",
    },
    {"type": "expect", "timeout_s": 6},
    {
        "type": "prompt",
        "text": "Thank you. Please hold while I transfer you to a benefits specialist.",
    },
    {"type": "hold", "duration_s": 10},
    {
        "type": "rep",
        "text": (
            "Thank you for holding. This is Sarah with SISCO Benefits, ISO Student Health Insurance. "
            "How can I help you today?"
        ),
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "I can verify those benefits for you. "
            "The MRI procedure is covered as an in-network benefit under the ISO student health plan. "
            "There is no copay for this procedure. "
            "The member's deductible has not yet been met for this plan year. "
            "Coinsurance is 20 percent after the deductible is satisfied. "
            "Prior authorization is required for MRI procedures — "
            "please submit a prior auth request through the SISCO provider portal at siscobenefits.com "
            "or call us at 833-577-2586 before scheduling. "
            "Is there anything else I can help you with today?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]
