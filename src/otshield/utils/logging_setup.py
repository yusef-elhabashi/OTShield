"""Rotating file logging under logs/."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .paths import LOG_DIR

_configured = set()


def get_logger(name: str = "otshield", level: str = "INFO", filename: str = "otshield.log") -> logging.Logger:
    logger = logging.getLogger(name)
    key = (name, filename)
    if key in _configured:
        return logger
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    fh = RotatingFileHandler(LOG_DIR / filename, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    logger.addHandler(fh)
    logger.propagate = False
    _configured.add(key)
    return logger
