AETNA_SCRIPT = [
    {"type": "prompt", "text": "Thank you for calling Aetna. For benefits, press 1."},
    {"type": "expect", "value": "1", "timeout_s": 10},
    {"type": "prompt", "text": "Please enter your CPT code followed by pound."},
    {"type": "expect", "value": "any_dtmf", "timeout_s": 15},
    {"type": "prompt", "text": "Please enter your member ID followed by pound."},
    {"type": "expect", "value": "any_dtmf", "timeout_s": 15},
    {"type": "prompt", "text": "Please enter the member date of birth as month day year."},
    {"type": "expect", "value": "any_dtmf", "timeout_s": 15},
    {"type": "prompt", "text": "Please hold while we connect you to a representative."},
    {"type": "hold", "duration_s": 5},
    {
        "type": "rep",
        "text": (
            "Thank you for holding. This is Sarah with Aetna provider services. "
            "How can I help you today?"
        ),
    },
    {
        "type": "rep_answer",
        "trigger": "covered",
        "text": (
            "Yes, that procedure is covered under this plan as an in-network benefit. "
            "The member's copay is $200 per procedure. "
            "After the deductible, which has been met, there is 20% coinsurance. "
            "Prior authorization is required for this procedure. "
            "Is there anything else I can help you with?"
        ),
    },
]
