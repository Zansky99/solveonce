"""Token accounting. Estimator is explicit and reproducible: ~4 chars/token
for English prose (the standard rough GPT-family heuristic), counted on the
exact strings that would be stuffed into a prompt vs. the retrieved slice."""
import math

def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))

def savings(baseline: int, actual: int) -> dict:
    saved = max(0, baseline - actual)
    return {
        "baseline_tokens": baseline,
        "slice_tokens": actual,
        "saved_tokens": saved,
        "saved_pct": round(100.0 * saved / baseline, 1) if baseline else 0.0,
        "ratio": round(baseline / actual, 1) if actual else 0.0,
    }
