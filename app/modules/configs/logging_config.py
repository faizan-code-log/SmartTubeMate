"""
Centralized Logging Configuration

Provides a unified logging setup for the entire application with:
- Organized log files by component
- Log rotation to prevent file size issues
- Consistent formatting
- Environment-based log levels
"""

import os
import logging
import logging.handlers
from pathlib import Path
from typing import Optional

# Log directory
LOG_DIR = Path("./app/logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Log file paths
LOG_FILES = {
    "app": LOG_DIR / "app.log",
    "api": LOG_DIR / "api.log",
    "database": LOG_DIR / "database.log",
    "pipeline": LOG_DIR / "pipeline.log",
    "audio": LOG_DIR / "audio.log",
    "transcription": LOG_DIR / "transcription.log",
    "ingestion": LOG_DIR / "ingestion.log",
    "chat": LOG_DIR / "chat.log",
    "jobs": LOG_DIR / "jobs.log",
    "errors": LOG_DIR / "errors.log",  # All errors go here
}

# Log format
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Log rotation settings
MAX_BYTES = 10 * 1024 * 1024  # 10MB
BACKUP_COUNT = 5  # Keep 5 backup files


def get_log_level() -> int:
    """Get log level from environment variable."""
    level_str = os.getenv("LOG_LEVEL", "INFO").upper()
    return getattr(logging, level_str, logging.INFO)


def setup_logging(log_level: Optional[int] = None):
    """
    Setup centralized logging configuration.
    
    Args:
        log_level: Logging level (defaults to environment variable or INFO)
    """
    if log_level is None:
        log_level = get_log_level()
    
    # Clear any existing handlers
    root_logger = logging.getLogger()
    root_logger.handlers = []
    root_logger.setLevel(log_level)
    
    # Create formatters
    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    error_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(funcName)s() - %(message)s",
        DATE_FORMAT
    )
    
    # Console handler (for development)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # File handlers for each component
    handlers = {}
    
    for component, log_file in LOG_FILES.items():
        # Use RotatingFileHandler for automatic log rotation
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=MAX_BYTES,
            backupCount=BACKUP_COUNT,
            encoding='utf-8'
        )
        file_handler.setLevel(log_level)
        
        # Use error formatter for errors.log, regular formatter for others
        if component == "errors":
            file_handler.setFormatter(error_formatter)
            file_handler.setLevel(logging.ERROR)  # Only errors
        else:
            file_handler.setFormatter(formatter)
        
        handlers[component] = file_handler
        root_logger.addHandler(file_handler)
    
    # Configure specific loggers
    configure_loggers()
    
    logging.info("Logging configuration initialized")


def configure_loggers():
    """Configure specific loggers with appropriate handlers."""
    
    # Module-specific loggers
    module_loggers = {
        "app": ["app.app", "app"],
        "api": ["app.app"],
        "database": [
            "app.modules.configs.db",
            "app.modules.configs.database",
            "app.modules.configs.db.connection",
            "app.modules.configs.db.operations",
        ],
        "pipeline": ["app.modules.update_channel.pipeline"],
        "audio": ["app.modules.update_channel.yt_audio"],
        "transcription": ["app.modules.update_channel.yt_transcription"],
        "ingestion": ["app.modules.vectordb.db_ingestion"],
        "chat": ["app.modules.chat", "app.modules.chat.chatbot", "app.modules.chat.utils"],
        "jobs": ["app.modules.jobs", "app.modules.jobs.job_manager"],
    }
    
    # Get file handlers
    root_logger = logging.getLogger()
    file_handlers = {h.baseFilename: h for h in root_logger.handlers if isinstance(h, logging.handlers.RotatingFileHandler)}
    
    for component, logger_names in module_loggers.items():
        log_file = str(LOG_FILES[component])
        handler = file_handlers.get(log_file)
        
        if handler:
            for logger_name in logger_names:
                logger = logging.getLogger(logger_name)
                logger.addHandler(handler)
                logger.setLevel(get_log_level())
                logger.propagate = True  # Also send to root logger
    
    # Suppress noisy loggers
    logging.getLogger("watchfiles.main").setLevel(logging.ERROR)
    logging.getLogger("chromadb").setLevel(logging.WARNING)
    logging.getLogger("chromadb.telemetry").setLevel(logging.ERROR)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a module.
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        Configured logger instance
    """
    return logging.getLogger(name)


# Error handler that logs to errors.log
class ErrorFileHandler(logging.Handler):
    """Custom handler that logs all ERROR and CRITICAL messages to errors.log."""
    
    def __init__(self):
        super().__init__()
        self.error_handler = logging.handlers.RotatingFileHandler(
            LOG_FILES["errors"],
            maxBytes=MAX_BYTES,
            backupCount=BACKUP_COUNT,
            encoding='utf-8'
        )
        self.error_handler.setLevel(logging.ERROR)
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(funcName)s() - %(message)s\n%(exc_info)s",
            DATE_FORMAT
        )
        self.error_handler.setFormatter(formatter)
    
    def emit(self, record):
        """Emit a record to errors.log if it's ERROR or CRITICAL."""
        if record.levelno >= logging.ERROR:
            self.error_handler.emit(record)


# Initialize logging when module is imported
# This ensures logging is configured before any other modules use it
# Import this module early in your application startup (e.g., in app.py)
setup_logging()

