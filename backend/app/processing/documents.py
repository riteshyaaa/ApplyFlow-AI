"""Bounded decoding. Uploaded PDFs are parsed in a resource-limited subprocess.

No original files are retained; validated, redacted extracted text is durable.
"""
import json
import re
import subprocess
import sys


class DocumentError(ValueError):
    def __init__(self, code, message, status=422):
        self.code, self.message, self.status = code, message, status
        super().__init__(message)


def clean_text(text: str, maximum=50000):
    if len(text) > maximum:
        raise DocumentError("DOCUMENT_TOO_LONG", "The extracted text is too long. Use a shorter resume.")
    if "\x00" in text or any(ord(c) < 9 for c in text):
        raise DocumentError("INVALID_TEXT", "Upload a UTF-8 text file or paste readable text.")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(re.sub(r"\s", "", text)) < 30:
        raise DocumentError("INSUFFICIENT_TEXT", "Not enough readable text was found. Scanned PDFs need OCR elsewhere; paste your resume text here.")
    warnings = ["Contact redaction is best effort. Review extracted text before starting analysis."]
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email removed]", text)
    text = re.sub(r"(?<!\w)\+?\d[\d ()-]{8,}\d(?!\w)", lambda m: "[phone removed]" if sum(c.isdigit() for c in m[0]) >= 10 else m[0], text)
    text = re.sub(r"https?://\S+", "[contact URL removed]", text)
    return text, warnings


def extract_document(content: bytes, filename: str, settings):
    if not content:
        raise DocumentError("EMPTY_DOCUMENT", "The document is empty.")
    if len(content) > settings.max_upload_bytes:
        raise DocumentError("UPLOAD_TOO_LARGE", "Resume uploads must be no larger than the configured limit.", 413)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "txt":
        if content.startswith(b"%PDF"):
            raise DocumentError("FORMAT_MISMATCH", "The file contents do not match its TXT extension.")
        try:
            text = content.decode("utf-8-sig", errors="strict")
        except UnicodeError:
            raise DocumentError("INVALID_TEXT", "TXT files must be UTF-8. You can also paste the text.") from None
    elif extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentError("INVALID_PDF", "The file does not contain a supported PDF document.")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "backend.app.processing.pdf_worker", str(settings.max_resume_pages), str(settings.max_resume_characters)],
                input=content, capture_output=True, timeout=8, check=False,
            )
            response = json.loads(result.stdout)
        except (subprocess.TimeoutExpired, ValueError):
            raise DocumentError("PDF_LIMIT", "PDF extraction exceeded safe limits. Paste the resume text instead.") from None
        if not response.get("ok"):
            code = response.get("code", "INVALID_PDF")
            messages = {"ENCRYPTED_PDF": "Encrypted PDFs are not supported. Upload an unencrypted copy or paste text.", "PAGE_LIMIT": "The PDF has too many pages. Upload a shorter resume.", "DOCUMENT_TOO_LONG": "The extracted resume is too long."}
            raise DocumentError(code, messages.get(code, "This PDF could not be read safely. Paste its text instead."))
        text = response["text"]
    else:
        raise DocumentError("UNSUPPORTED_FILE", "Only PDF and UTF-8 TXT files are supported.")
    text, warnings = clean_text(text, settings.max_resume_characters)
    return extension, text, warnings
