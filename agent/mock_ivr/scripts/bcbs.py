BCBS_SCRIPT = [
    {
        "type": "prompt",
        "text": (
            "Thank you for calling Blue Cross Blue Shield provider services. "
            "To verify member benefits, please state the member's ID number."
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
        "text": "Please hold while I connect you to a benefits specialist.",
    },
    {"type": "hold", "duration_s": 8},
    {
        "type": "rep",
        "text": (
            "Hello, this is Mark with Blue Cross Blue Shield provider services. "
            "How can I assist you today?"
        ),
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "Yes, I can look that up for you. "
            "The procedure is covered under the member's HMO plan as an in-network benefit. "
            "The member's deductible is one thousand five hundred dollars, "
            "and seven hundred fifty dollars remains to be met for this plan year. "
            "The coinsurance rate after the deductible is 20 percent. "
            "The copay for this procedure is one hundred fifty dollars per visit. "
            "Prior authorization is not required for this procedure. "
            "Is there anything else I can help you with?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]
