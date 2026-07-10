import logging
import json
import sys
from datetime import datetime, timezone

# Fix: Changed import from 'config' to 'core.config' to match folder structure
from core.config import settings


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        """Transforms standard log records into strict JSON format."""
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }

        if hasattr(record, "extra_context"):
            log_entry.update(record.extra_context)

        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry)


def get_logger(name: str) -> "StructuredLogger":
    """Factory to retrieve a configured structured logger."""
    base_logger = logging.getLogger(name)

    if not base_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        base_logger.addHandler(handler)

    base_logger.setLevel(settings.log_level)
    base_logger.propagate = False
    return StructuredLogger(base_logger)


class StructuredLogger:
    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def _log(self, level: int, event: str, **kwargs):
        self.logger.log(level, event, extra={"extra_context": kwargs})

    def info(self, event: str, **kwargs):
        self._log(logging.INFO, event, **kwargs)

    def error(self, event: str, **kwargs):
        self._log(logging.ERROR, event, **kwargs)

    def warning(self, event: str, **kwargs):
        self._log(logging.WARNING, event, **kwargs)

    def debug(self, event: str, **kwargs):
        self._log(logging.DEBUG, event, **kwargs)