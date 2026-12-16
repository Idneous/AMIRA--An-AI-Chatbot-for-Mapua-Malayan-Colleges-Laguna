"""
predict.py

Loads the fine-tuned intent classifier and exposes classify_intent(), which
returns the predicted intent, confidence score, and routing decision in one
call. This is the function the rest of AMIRA's pipeline (RAG router, ticket
creation) would import and call.

Usage as a script (quick manual check):
    python src/predict.py "Magkano po ang tuition ng BSCS?"

Usage as a module (what the rest of the system calls):
    from predict import classify_intent
    result = classify_intent("Magkano po ang tuition ng BSCS?")
"""

import argparse
import os
import sys

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from config import CONFIDENCE_THRESHOLD, INTENT_LABELS, MAX_SEQ_LENGTH, ROUTING_MAP

# Resolved relative to THIS file's location, not the current working directory,
# so this works whether you run it from src/, the project root, or anywhere else.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_MODEL_DIR = os.path.join(_SCRIPT_DIR, "model_comparison","distilbert_seed42_v2", "best_model")
_tokenizer = None
_model = None


def _load_model(model_dir=_MODEL_DIR):
    global _tokenizer, _model
    if _tokenizer is None or _model is None:
        _tokenizer = AutoTokenizer.from_pretrained(model_dir)
        _model = AutoModelForSequenceClassification.from_pretrained(model_dir)
        _model.eval()
    return _tokenizer, _model


def classify_intent(text, model_dir=_MODEL_DIR):
    """
    Returns a dict:
        {
            "text": original input,
            "predicted_intent": label or "General Inquiry" if below threshold,
            "confidence": float,
            "is_fallback": bool,   # True if confidence was below threshold
            "routing": { "domain": ..., "escalate_to": ..., "bypass_rag": ... }
        }
    """
    if not text or not text.strip():
        return {
            "text": text,
            "predicted_intent": "General Inquiry",
            "confidence": 0.0,
            "is_fallback": True,
            "routing": ROUTING_MAP["General Inquiry"],
        }

    tokenizer, model = _load_model(model_dir)

    with torch.no_grad():
        inputs = tokenizer(
            text, return_tensors="pt", truncation=True, max_length=MAX_SEQ_LENGTH
        )
        logits = model(**inputs).logits
        probs = torch.softmax(logits, dim=-1).numpy()[0]

    top_idx = int(np.argmax(probs))
    top_confidence = float(probs[top_idx])
    predicted_label = INTENT_LABELS[top_idx]

    if top_confidence < CONFIDENCE_THRESHOLD:
        predicted_label = "General Inquiry"
        is_fallback = True
    else:
        is_fallback = False

    return {
        "text": text,
        "predicted_intent": predicted_label,
        "confidence": round(top_confidence, 4),
        "is_fallback": is_fallback,
        "routing": ROUTING_MAP[predicted_label],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="*", help="The inquiry text to classify")
    parser.add_argument("--model_dir", default=_MODEL_DIR)
    args = parser.parse_args()

    query = " ".join(args.query) or "Magkano po ang tuition ng BSCS?"
    result = classify_intent(query, model_dir=args.model_dir)
    print(result)
