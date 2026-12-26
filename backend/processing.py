"""Shared document extraction and analysis."""
import re
from io import BytesIO
from collections import Counter

MAX_BYTES = 5 * 1024 * 1024
TEXT_TYPES = {".txt", ".md", ".csv", ".log"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg"}
PDF_TYPES = {".pdf"}
DOCUMENT_TYPES = TEXT_TYPES | PDF_TYPES
SUPPORTED = DOCUMENT_TYPES | IMAGE_TYPES
MAX_PDF_PAGES = 50

def extract_document(data, suffix):
    if suffix in TEXT_TYPES:
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("Text documents must be UTF-8 encoded.") from error
    if suffix not in PDF_TYPES:
        raise ValueError("Unsupported document type.")
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    try:
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ValueError("Password-protected PDFs are unsupported.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError("PDFs must contain 50 pages or fewer.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except (PdfReadError, TypeError, KeyError) as error:
        raise ValueError("This PDF could not be read.") from error
    if not text.strip():
        raise ValueError("This PDF contains no extractable text. Scanned PDFs require OCR.")
    return text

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
