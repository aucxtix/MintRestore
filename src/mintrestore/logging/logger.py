"""Structured logging and operation log collector."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class MemoryLogHandler(logging.Handler):
    """Collects formatted log lines in memory for GUI/report output."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(self.format(record))


def setup_logger(
    log_file: Path | None = None,
    name: str = "mintrestore",
    level: int = logging.INFO,
) -> tuple[logging.Logger, MemoryLogHandler]:
    """Configure a rotating file + memory logger without leaking open file handles."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    for existing in list(logger.handlers):
        logger.removeHandler(existing)
        try:
            existing.close()
        except Exception:
            pass

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    mem_handler = MemoryLogHandler()
    mem_handler.setFormatter(fmt)
    logger.addHandler(mem_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    return logger, mem_handler
