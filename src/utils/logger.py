import logging
from src.config.environment import get_environment_config
from src.config.settings import LOGS_DIR

LOGGER_NAME = "ecommerce_pipeline"
LOG_FILE = LOGS_DIR / "pipeline.log"
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

def setup_logger():
    """Configure and return the pipeline logger without side effects on import.

    Retrieves LOG_LEVEL from get_environment_config(), attaches a terminal
    StreamHandler and a UTF-8 append-mode FileHandler pointing to LOG_FILE,
    prevents duplicate handlers on repeated calls, disables log propagation,
    and returns the configured logger.
    """
    env_config = get_environment_config()
    log_level = env_config["LOG_LEVEL"]

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(log_level)
    logger.propagate = False

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    if not logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)

        file_handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
        file_handler.setFormatter(formatter)

        logger.addHandler(stream_handler)
        logger.addHandler(file_handler)
    else:
        for handler in logger.handlers:
            handler.setFormatter(formatter)

    return logger