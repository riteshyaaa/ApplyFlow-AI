import pytest

from backend.app.core.config import get_settings
from backend.app.processing.documents import DocumentError, clean_text, extract_document
from backend.tests.processing_helpers import RESUME, pdf_bytes


def test_actual_pdf_text_and_evidence_source():
    kind, text, warnings = extract_document(pdf_bytes(), "resume.pdf", get_settings())
    assert kind == "pdf" and "Python" in text and "Bachelor of Computer Science" in text
    assert warnings
    from backend.app.processing.evidence import local_profile, validate_profile
    profile = validate_profile(local_profile(text, kind), text)
    assert all(text[e.start:e.end] == e.quote for e in profile.evidence)


@pytest.mark.parametrize("name,data,code", [
    ("resume.exe", b"MZ untrusted program bytes", "UNSUPPORTED_FILE"),
    ("resume.txt", b"", "EMPTY_DOCUMENT"),
    ("resume.txt", b"\xff\x00malformed", "INVALID_TEXT"),
    ("resume.txt", b"%PDF-1.7 not text", "FORMAT_MISMATCH"),
    ("resume.pdf", b"not a pdf", "INVALID_PDF"),
    ("resume.pdf", b"%PDF-1.7 broken document", "INVALID_PDF"),
    ("resume.pdf", pdf_bytes(encrypted=True), "ENCRYPTED_PDF"),
    ("resume.pdf", pdf_bytes(text=""), "INSUFFICIENT_TEXT"),
])
def test_unsafe_malformed_empty_and_scanned_documents(name, data, code):
    with pytest.raises(DocumentError) as exc:
        extract_document(data, name, get_settings())
    assert exc.value.code == code


def test_txt_and_pasted_are_real_text_with_contact_redaction():
    source = RESUME + "\nContact: applicant@example.test +1 (555) 123-4567"
    _, extracted, _ = extract_document(source.encode(), "UPPER.TXT", get_settings())
    pasted, _ = clean_text(source)
    assert pasted == extracted
    assert "applicant@example.test" not in extracted and "123-4567" not in extracted
    assert "3 years of professional" in extracted


def test_document_size_page_and_extraction_limits():
    settings = get_settings()
    with pytest.raises(DocumentError) as exc:
        extract_document(b"x" * 1025, "resume.txt", settings.model_copy(update={"max_upload_bytes": 1024}))
    assert exc.value.status == 413
    with pytest.raises(DocumentError) as exc:
        extract_document(pdf_bytes(pages=2), "resume.pdf", settings.model_copy(update={"max_resume_pages": 1}))
    assert exc.value.code == "PAGE_LIMIT"
    with pytest.raises(DocumentError) as exc:
        extract_document(pdf_bytes(), "resume.pdf", settings.model_copy(update={"max_resume_characters": 100}))
    assert exc.value.code == "DOCUMENT_TOO_LONG"
    with pytest.raises(DocumentError):
        clean_text(RESUME, maximum=50)
