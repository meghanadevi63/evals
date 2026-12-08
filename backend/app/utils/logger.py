import logging
import re
import sys


class APIKeyFilter(logging.Filter):
    """Redacts or blocks sensitive API keys from log records."""

    SENSITIVE_PATTERNS = [
        re.compile(r"(api_key['\"]?\s*[:=]\s*['\"]?)([^'\",\s}]+)", re.IGNORECASE),
        re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"),
        re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for pattern in self.SENSITIVE_PATTERNS:
            msg = pattern.sub(r"\1[REDACTED]" if pattern.groups else "[REDACTED]", msg)
        record.msg = msg
        record.args = ()
        return True


def setup_logger(name: str = "rag_evaluation") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    handler.setFormatter(formatter)
    handler.addFilter(APIKeyFilter())
    logger.addHandler(handler)
    return logger


logger = setup_logger()