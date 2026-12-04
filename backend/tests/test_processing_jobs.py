import asyncio

import httpx
import pytest

from backend.app.core.config import get_settings
from backend.app.processing.jobs import retrieve_job, validate_destination, validate_job_url
from backend.app.workflows.exceptions import StepFailure


async def public_dns(host):
    return [(2, 1, 6, "", ("8.8.8.8", 443))]


@pytest.mark.parametrize("url", [
    "http://jobs.lever.co/test", "https://localhost", "https://127.0.0.1", "https://[::1]/",
    "https://10.0.0.1", "https://169.254.169.254/latest/meta-data", "file:///etc/passwd",
    "https://user:password@jobs.lever.co/test", "https://jobs.lever.co.evil.test/", "https://jobs.lever.co:8443/",
    "https://evil.jobs.lever.co/", "https://jobs.lever.co\\@localhost/",
])
def test_unsafe_urls_are_rejected(url):
    with pytest.raises(ValueError):
        validate_job_url(url)


def test_dns_private_address_rejected_even_on_allowlist():
    async def private(host):
        return [(2, 1, 6, "", ("127.0.0.1", 443))]
    with pytest.raises(ValueError):
        asyncio.run(validate_destination("https://jobs.lever.co/test", private))


def fetch(handler, settings=None):
    return asyncio.run(retrieve_job("https://jobs.lever.co/test", settings or get_settings(), transport=httpx.MockTransport(handler), resolver=public_dns))


def test_supported_html_extraction_ignores_scripts():
    text = fetch(lambda request: httpx.Response(200, headers={"content-type": "text/html"}, text="<h1>Engineering internship</h1><h2>Required skills</h2><p>Python and React for accessible reliable web applications.</p><p>Work with mentors to build tested software.</p><script>do_not_include_secret_instruction()</script>"))
    assert "Required skills" in text and "do_not_include" not in text


@pytest.mark.parametrize("handler", [
    lambda request: httpx.Response(401),
    lambda request: httpx.Response(503),
    lambda request: httpx.Response(302, headers={"location": "http://169.254.169.254/"}),
    lambda request: httpx.Response(200, headers={"content-type": "text/html"}, text="Sign in to view"),
    lambda request: httpx.Response(200, headers={"content-type": "application/octet-stream"}, content=b"not a document"),
])
def test_unavailable_login_and_unsafe_redirects_wait_for_paste(handler):
    with pytest.raises(StepFailure) as exc:
        fetch(handler)
    assert exc.value.code == "JOB_INPUT_REQUIRED"


def test_timeout_and_oversized_response_fallback():
    def timeout(request):
        raise httpx.ReadTimeout("private transport detail")
    for handler, settings in [
        (timeout, get_settings()),
        (lambda r: httpx.Response(200, headers={"content-type": "text/plain"}, text="x" * 2048), get_settings().model_copy(update={"job_max_response_bytes": 1024})),
    ]:
        with pytest.raises(StepFailure):
            fetch(handler, settings)
