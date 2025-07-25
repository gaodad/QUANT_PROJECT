"""
Logging configuration for the quantitative trading framework.
"""

import sys
from pathlib import Path
from loguru import logger
from config.settings_simple import get_settings


def setup_logging() -> None:
    """Setup logging configuration using loguru."""
    settings = get_settings()

    # Remove default handler
    logger.remove()

    # Console handler
    logger.add(
        sys.stdout,
        level=settings.logging.log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>",
        colorize=True,
    )

    # File handler
    log_file = Path(settings.logging.log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    logger.add(
        log_file,
        level=settings.logging.log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        rotation=settings.logging.log_rotation,
        retention=settings.logging.log_retention,
        compression="zip",
    )

    # Error file handler
    error_log_file = log_file.parent / "error.log"
    logger.add(
        error_log_file,
        level="ERROR",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        rotation=settings.logging.log_rotation,
        retention=settings.logging.log_retention,
        compression="zip",
    )


def get_logger(name: str):
    """Get a logger instance with the given name."""
    return logger.bind(name=name)


# Initialize logging when module is imported
setup_logging()
