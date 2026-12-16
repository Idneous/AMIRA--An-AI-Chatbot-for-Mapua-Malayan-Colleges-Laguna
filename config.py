"""
config.py

Single source of truth for intent labels, routing destinations, and the
confidence threshold used for fallback. train.py, predict.py, and the test
suite all import from here so nothing drifts out of sync.

This mirrors Table 3 (Proposed Intent Classification Class Schema and
Metadata Training Map) in the thesis document.
"""

# Order matters: this is the label order the model's classification head
# is trained against (label id == index in this list).
INTENT_LABELS = [
    "Tuition Inquiry",
    "Admission Requirements",
    "Application Process",
    "Scholarship Inquiry",
    "Program Inquiry",
    "Enrollment Schedule",
    "Entrance Examination",
    "Transferee Inquiry",
    "Registrar Concern",
    "Treasury Concern",
    "Student Services Concern",
    "General Inquiry",
    "Payment/Fee Concern",
    "Failed Exam/Retake",
    "Mid-Enrollment Program Change",
    "Institutional USP / Program Comparison",
]

# Confidence below this threshold falls back to General Inquiry / clarification
# instead of trusting the raw top prediction. Tune this against your real
# validation set once you have one; 0.60 is a reasonable placeholder.
CONFIDENCE_THRESHOLD = 0.60

# domain: "admissions" | "marketing" | "escalate"
# escalate_to: department name if domain == "escalate", else None
# bypass_rag: True means this intent skips retrieval entirely and goes
#             straight to a ticket + referral message (see 3.11.4 / Appendix K)
ROUTING_MAP = {
    "Tuition Inquiry":                       {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Admission Requirements":                {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Application Process":                   {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Scholarship Inquiry":                   {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Program Inquiry":                       {"domain": "marketing",  "escalate_to": None,        "bypass_rag": False},
    "Enrollment Schedule":                   {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Entrance Examination":                  {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Transferee Inquiry":                    {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Registrar Concern":                     {"domain": "escalate",   "escalate_to": "Registrar", "bypass_rag": True},
    "Treasury Concern":                      {"domain": "escalate",   "escalate_to": "Treasury",  "bypass_rag": True},
    "Student Services Concern":              {"domain": "escalate",   "escalate_to": "Student Affairs Office", "bypass_rag": True},
    "General Inquiry":                       {"domain": "admissions", "escalate_to": None,        "bypass_rag": False},
    "Payment/Fee Concern":                   {"domain": "escalate",   "escalate_to": "Treasury",  "bypass_rag": True},
    "Failed Exam/Retake":                    {"domain": "escalate",   "escalate_to": "Admissions", "bypass_rag": True},
    "Mid-Enrollment Program Change":         {"domain": "escalate",   "escalate_to": "Admissions / Registrar / Treasury", "bypass_rag": True},
    "Institutional USP / Program Comparison": {"domain": "marketing", "escalate_to": None,        "bypass_rag": False},
}

MODEL_CHECKPOINT = "xlm-roberta-base"  # swap if a different base is preferred
MAX_SEQ_LENGTH = 64
