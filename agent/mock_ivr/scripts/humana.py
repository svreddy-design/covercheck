HUMANA_SCRIPT = [
    {
        "type": "prompt",
        "text": (
            "Thank you for calling Humana provider services. "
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
        "text": "Thank you. One moment while I locate that account. Please hold.",
    },
    {"type": "hold", "duration_s": 8},
    {
        "type": "rep",
        "text": (
            "Good day, this is Lisa with Humana provider services. "
            "How can I help you today?"
        ),
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "I can verify those benefits for you. "
            "The procedure is covered as an in-network benefit under the member's plan. "
            "The member's deductible is fully met for the current plan year. "
            "The coinsurance rate is 15 percent after the deductible. "
            "The copay for this procedure is seventy-five dollars per visit. "
            "Prior authorization is not required for this procedure. "
            "Is there anything else I can help you with today?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]
