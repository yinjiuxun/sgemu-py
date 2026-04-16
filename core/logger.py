"""Thin wrapper around logging (port of Core/Logger.go subset)."""

import logging

LOG_DEBUG = 1
LOG_WARNING = 2
LOG_INFO = 4
LOG_ALL = LOG_DEBUG | LOG_WARNING | LOG_INFO


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
