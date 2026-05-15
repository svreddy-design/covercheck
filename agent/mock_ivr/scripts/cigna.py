CIGNA_SCRIPT = [
    {
        "type": "prompt",
        "text": (
            "Thank you for calling Cigna provider services. "
            "For benefits verification, please state the member's ID number."
        ),
    },
    {"type": "expect", "timeout_s": 8},
    {
        "type": "prompt",
        "text": "Thank you. What is the member's date of birth?",
    },
    {"type": "expect", "timeout_s": 6},
    {
        "type": "prompt",
        "text": "Thank you. Please hold while I transfer you to our benefits verification team.",
    },
    {"type": "hold", "duration_s": 8},
    {
        "type": "rep",
        "text": (
            "Hello, this is Jennifer with Cigna provider services. "
            "I can help you with benefits verification today."
        ),
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "I have that information for you. "
            "The procedure is covered under the member's PPO plan as an in-network benefit. "
            "The member's deductible has been fully met for this plan year. "
            "The coinsurance rate is 20 percent after the deductible. "
            "The copay is one hundred dollars per visit. "
            "Prior authorization is required for this procedure. "
            "Please submit a prior authorization request through our provider portal before scheduling. "
            "Is there anything else you need today?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]
