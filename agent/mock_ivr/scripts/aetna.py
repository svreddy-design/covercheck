AETNA_SCRIPT = [
    {
        "type": "prompt",
        "text": (
            "Thank you for calling Aetna provider services. "
            "To verify benefits, please state the member's ID number."
        ),
    },
    {"type": "expect", "timeout_s": 8},
    {
        "type": "prompt",
        "text": "Thank you. And what is the member's date of birth?",
    },
    {"type": "expect", "timeout_s": 6},
    {
        "type": "prompt",
        "text": "Thank you. Please hold while I connect you to a benefits specialist.",
    },
    {"type": "hold", "duration_s": 6},
    {
        "type": "rep",
        "text": (
            "Thank you for holding. This is Sarah with Aetna provider services. "
            "How can I assist you today?"
        ),
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "Yes, I can verify that for you. "
            "The procedure is covered under this member's plan as an in-network benefit. "
            "The member's deductible has been fully met for this plan year. "
            "The coinsurance rate is 20 percent after the deductible. "
            "The copay for the procedure is $200 per visit. "
            "Prior authorization is required for this procedure — "
            "please submit a PA request before scheduling. "
            "Is there anything else I can help you with today?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]
