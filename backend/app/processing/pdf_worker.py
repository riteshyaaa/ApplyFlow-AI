"""Isolated PDF parser. stdin/stdout are private process pipes, not server logs."""
import io
import json
import resource
import sys


def main():
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024 * 1024, 384 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(sys.stdin.buffer.read(5 * 1024 * 1024 + 1)), strict=True)
        if reader.is_encrypted:
            return {"ok": False, "code": "ENCRYPTED_PDF"}
        if len(reader.pages) > int(sys.argv[1]):
            return {"ok": False, "code": "PAGE_LIMIT"}
        chunks, count = [], 0
        for page in reader.pages:
            text = page.extract_text() or ""
            count += len(text)
            if count > int(sys.argv[2]):
                return {"ok": False, "code": "DOCUMENT_TOO_LONG"}
            chunks.append(text)
        return {"ok": True, "text": "\n".join(chunks)}
    except Exception:
        return {"ok": False, "code": "INVALID_PDF"}


if __name__ == "__main__":
    print(json.dumps(main()))
