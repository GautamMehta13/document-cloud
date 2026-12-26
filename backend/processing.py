"""Shared document extraction and analysis."""
import re
from collections import Counter

MAX_BYTES = 5 * 1024 * 1024
TEXT_TYPES = {".txt", ".md", ".csv", ".log"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg"}
SUPPORTED = TEXT_TYPES | IMAGE_TYPES

def summarize(text):
    words = re.findall(r"\b[\w'-]+\b", text.lower(), re.UNICODE)
    stop = {"the", "and", "for", "that", "with", "this", "from", "are", "was", "you", "have"}
    keywords = Counter(w for w in words if len(w) > 2 and w not in stop)
    return {
        "words": len(words),
        "characters": len(text),
        "lines": len(text.splitlines()),
        "keywords": [{"word": word, "count": count} for word, count in keywords.most_common(8)],
        "preview": text[:12000],
    }
