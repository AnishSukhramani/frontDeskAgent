import logging
import re

_PATTERNS = (
    re.compile(r"sk-lf-[A-Za-z0-9_\-]+"),
    re.compile(r"pk-lf-[A-Za-z0-9_\-]+"),
    re.compile(r"(?i)(bearer\s+)\S+"),
    re.compile(r"(?i)((?:api[_-]?key|secret|token|password|authorization)\s*[=:]\s*)\S+"),
    re.compile(r"sk-[A-Za-z0-9_\-]{6,}"),
)


def redact(message: str) -> str:
    redacted = message
    for pattern in _PATTERNS:
        redacted = pattern.sub(_replacement, redacted)
    return redacted


def _replacement(match: re.Match[str]) -> str:
    if match.lastindex:
        return match.group(1) + "**********"
    token = match.group(0)
    if token.startswith("sk-lf-"):
        return "sk-lf-**********"
    if token.startswith("pk-lf-"):
        return "pk-lf-**********"
    if token.startswith("sk-"):
        return "sk-**********"
    return "**********"


class SecretRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        record.msg = redact(message)
        record.args = ()
        return True


def configure_logging() -> None:
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    redactor = SecretRedactionFilter()
    if not any(isinstance(item, SecretRedactionFilter) for item in root.filters):
        root.addFilter(redactor)
    for handler in root.handlers:
        if not any(isinstance(item, SecretRedactionFilter) for item in handler.filters):
            handler.addFilter(redactor)
    for name in ("httpx", "httpcore", "openai", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)
