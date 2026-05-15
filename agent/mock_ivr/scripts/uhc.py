UHC_SCRIPT = [
    {
        "type": "prompt",
        "text": (
            "Thank you for calling UnitedHealthcare provider services. "
            "To verify benefits, please state the provider NPI number."
        ),
    },
    {"type": "expect", "timeout_s": 8},
    {
        "type": "prompt",
        "text": "Thank you. And what is the member's ID number?",
    },
    {"type": "expect", "timeout_s": 8},
    {
        "type": "prompt",
        "text": "Thank you. What is the member's date of birth?",
    },
    {"type": "expect", "timeout_s": 6},
    {
        "type": "prompt",
        "text": "Thank you. Please hold while I connect you to a benefits specialist.",
    },
    {"type": "hold", "duration_s": 8},
    {
        "type": "rep",
        "text": (
            "Thank you for holding. This is Alex with UnitedHealthcare provider services. "
            "How can I help you today?"
        ),
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "I can verify that for you. "
            "The procedure is covered under the member's plan as an in-network benefit. "
            "The member's annual deductible is one thousand five hundred dollars, "
            "of which two hundred dollars has been met so far this plan year. "
            "The coinsurance rate is 30 percent after the deductible is met. "
            "There is a copay of fifty dollars per visit. "
            "Prior authorization is not required for this procedure. "
            "Is there anything else I can assist you with today?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]
