"""Run the API; managed services provide PORT. No migrations at startup."""
import logging
import os

import uvicorn

from backend.app.main import create_app
from backend.app.core.config import get_settings
from backend.app.core.middleware import JsonFormatter


if __name__ == "__main__":
    application = create_app()
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    for name in ("uvicorn", "uvicorn.error"):
        target = logging.getLogger(name)
        target.handlers = [handler]
        target.propagate = False
    uvicorn.run(application, host="0.0.0.0", port=get_settings().port, access_log=False, log_config=None, proxy_headers=True, forwarded_allow_ips="127.0.0.1")
