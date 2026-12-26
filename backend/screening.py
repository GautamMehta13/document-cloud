"""Conservative file screening. This is not a full antivirus engine."""
from io import BytesIO

class UnsafeDocument(ValueError):
    pass

BLOCKED_PDF_KEYS = {"/JavaScript", "/JS", "/Launch", "/AA", "/EmbeddedFiles", "/RichMedia", "/XFA", "/SubmitForm", "/ImportData"}

def screen_upload(data, suffix):
    if b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE" in data:
        raise UnsafeDocument("File rejected by malware signature screening.")
    if suffix == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise UnsafeDocument("PDF signature is invalid.")
        from pypdf import PdfReader
        from pypdf.generic import DictionaryObject, ArrayObject, IndirectObject
        try:
            reader = PdfReader(BytesIO(data), strict=False)
            if reader.is_encrypted:
                raise UnsafeDocument("Password-protected PDFs cannot be screened.")
            pending = [reader.trailer]
            seen = set()
            while pending:
                node = pending.pop()
                if isinstance(node, IndirectObject):
                    identity = (node.idnum, node.generation)
                    if identity in seen:
                        continue
                    seen.add(identity)
                    if len(seen) > 20000:
                        raise UnsafeDocument("PDF is too complex to screen.")
                    node = node.get_object()
                if isinstance(node, DictionaryObject):
                    if BLOCKED_PDF_KEYS.intersection(node.keys()) or str(node.get("/S")) in BLOCKED_PDF_KEYS:
                        raise UnsafeDocument("PDF contains active content or embedded files.")
                    pending.extend(node.values())
                elif isinstance(node, ArrayObject):
                    pending.extend(node)
        except UnsafeDocument:
            raise
        except Exception as error:
            raise UnsafeDocument("PDF could not be safely screened.") from error
    elif suffix in {".txt", ".md", ".csv", ".log"}:
        if b"\x00" in data:
            raise UnsafeDocument("Text document contains binary data.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise UnsafeDocument("Text document is not valid UTF-8.") from error
    elif suffix == ".png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise UnsafeDocument("PNG signature is invalid.")
    elif suffix in {".jpg", ".jpeg"}:
        if not data.startswith(b"\xff\xd8\xff"):
            raise UnsafeDocument("JPEG signature is invalid.")
    else:
        raise UnsafeDocument("Unsupported file type.")
