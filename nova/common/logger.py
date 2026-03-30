from typing import Optional
import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler


class LogColors:
    """ANSI color codes for terminal output."""
    RESET = "\033[0m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    GRAY = "\033[90m"


class ColoredFormatter(logging.Formatter):
    """Custom formatter with color support for console output."""
    
    LEVEL_COLORS = {
        logging.DEBUG: LogColors.GRAY,
        logging.INFO: LogColors.GREEN,
        logging.WARNING: LogColors.YELLOW,
        logging.ERROR: LogColors.RED,
        logging.CRITICAL: LogColors.MAGENTA,
    }
    
    def __init__(
        self, 
        fmt: Optional[str] = None, 
        use_color: bool = True
    ) -> None:
        """Initialize colored formatter.
        
        Args:
            fmt: Log format string
            use_color: Whether to use colors in output
        """
        super().__init__(fmt)
        self.use_color = use_color
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors.
        
        Args:
            record: Log record to format
            
        Returns:
            str: Formatted log string
        """
        if self.use_color:
            levelname = record.levelname
            level_color = self.LEVEL_COLORS.get(record.levelno, LogColors.WHITE)
            record.levelname = f"{level_color}{levelname}{LogColors.RESET}"
            record.name = f"{LogColors.CYAN}{record.name}{LogColors.RESET}"
        
        return super().format(record)


def setup_logger(
    name: str,
    level: int = logging.INFO,
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None,
    console: bool = True,
    file_logging: bool = True,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
    use_color: bool = True,
) -> logging.Logger:
    """Setup and configure a logger.
    
    Args:
        name: Logger name
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Log file name (default: {name}.log)
        log_dir: Directory for log files (default: ./logs)
        console: Whether to log to console
        file_logging: Whether to log to file
        max_bytes: Maximum size of log file before rotation
        backup_count: Number of backup files to keep
        use_color: Whether to use colors in console output
        
    Returns:
        logging.Logger: Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        
        console_format = "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
        console_formatter = ColoredFormatter(console_format, use_color=use_color)
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    
    if file_logging:
        if log_dir is None:
            log_dir = "./logs"
        
        log_dir_path = Path(log_dir)
        log_dir_path.mkdir(parents=True, exist_ok=True)
        
        if log_file is None:
            log_file = f"{name}.log"
        
        log_file_path = log_dir_path / log_file
        
        file_handler = RotatingFileHandler(
            log_file_path,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        
        file_format = "%(asctime)s | %(name)s | %(levelname)s | %(funcName)s:%(lineno)d | %(message)s"
        file_formatter = logging.Formatter(file_format)
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    logger.propagate = False
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance by name.
    
    If the logger doesn't exist, creates one with default settings.
    
    Args:
        name: Logger name (typically __name__ of the module)
        
    Returns:
        logging.Logger: Logger instance
    """
    logger = logging.getLogger(name)
    
    if not logger.handlers:
        if not logger.parent or logger.parent == logging.root:
            logger = setup_logger(
                name=name.split('.')[0],  # Use root module name
                level=logging.INFO,
                console=True,
                file_logging=True,
            )
    
    return logger


def set_log_level(
    level: int, 
    logger_name: Optional[str] = None
) -> None:
    """Set logging level for a logger or all loggers.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        logger_name: Specific logger name, or None for all loggers
    """
    if logger_name:
        logger = logging.getLogger(logger_name)
        logger.setLevel(level)
        for handler in logger.handlers:
            handler.setLevel(level)
    else:
        logging.root.setLevel(level)
        for logger in logging.Logger.manager.loggerDict.values():
            if isinstance(logger, logging.Logger):
                logger.setLevel(level)
                for handler in logger.handlers:
                    handler.setLevel(level)