import logging
import sys
import os
from logging import Logger
from logging.handlers import RotatingFileHandler

def setup_logger(name: str = "requirement_genie", level: int = logging.INFO) -> Logger:
    """
    Sets up a logger that logs to both console and file.
    Log files are stored in backend/logs/<name>.log
    """

    logger = logging.getLogger(name)
    if logger.handlers:  # Avoid adding duplicate handlers
        return logger

    # -----------------------------------------------------------
    # Create logs directory (backend/logs)
    # -----------------------------------------------------------
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    log_dir = os.path.join(base_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)

    log_file_path = os.path.join(log_dir, f"{name}.log")

    # -----------------------------------------------------------
    # Create handlers: console + rotating file
    # -----------------------------------------------------------
    console_handler = logging.StreamHandler(stream=sys.stdout)
    file_handler = RotatingFileHandler(
        log_file_path, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )

    # -----------------------------------------------------------
    # Define formatters
    # -----------------------------------------------------------
    log_format = "%(asctime)s — %(name)s — %(levelname)s — %(message)s"
    formatter = logging.Formatter(log_format)

    console_handler.setFormatter(formatter)
    file_handler.setFormatter(formatter)

    # -----------------------------------------------------------
    # Configure logger
    # -----------------------------------------------------------
    logger.setLevel(level)
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
