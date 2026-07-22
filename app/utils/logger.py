"""
Loguru Logger Setup module for rich CLI formatting and persistent log files.
"""
import sys
from loguru import logger
from app.utils.config import settings


def setup_logger() -> None:
    """Configures Loguru handlers for console output and file rotation."""
    logger.remove()

    # Ensure logs directory exists
    log_dir = settings.BASE_DIR / settings.LOGS_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "collector.log"

    # Console log handler
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:10}</level> | <cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO",
        colorize=True,
    )

    # Persistent log file handler
    logger.add(
        str(log_file),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level:10} | {name}:{line} - {message}",
        level="DEBUG",
        rotation="10 MB",
        retention="7 days",
        encoding="utf-8",
    )


setup_logger()
