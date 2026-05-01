import logging
import sys
from datetime import datetime
import threading
from functools import cache
from typing import Optional
import os


class Formatter(logging.Formatter):

    COLORS = {
        'DEBUG': '\033[0;36m',
        'INFO': '\033[0;32m',
        'WARNING': '\033[1;33m',
        'ERROR': '\033[0;31m',
        'CRITICAL': '\033[1;31m',
        'RESET': '\033[0m'
    }

    def __init__(self, use_color: bool = True):
        super().__init__()
        self.use_color = use_color and sys.stderr.isatty()

    def formatTime(self, record, datefmt=None):
        ct = datetime.fromtimestamp(record.created)
        if datefmt:
            return ct.strftime(datefmt)
        return ct.strftime("[%H:%M:%S]")

    def format(self, record):
        thread_name = threading.current_thread().name
        if thread_name == "MainThread":
            thread_name = "main"

        time_str = self.formatTime(record)

        level_name = record.levelname

        prefix = f"{time_str} [{thread_name}/{level_name}]: "

        message = record.getMessage()

        if self.use_color and level_name in self.COLORS:
            color = self.COLORS[level_name]
            reset = self.COLORS['RESET']
            return f"{color}{prefix}{message}{reset}"

        return f"{prefix}{message}"


class Logger(logging.Logger):
    def __init__(self, name: str = "minecraft", level: int = logging.INFO,
                 log_file: Optional[str] = None, use_color: bool = True):
        file_handler: Optional[logging.FileHandler] = None
        self.name = name
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        self.logger.handlers.clear()

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_formatter = Formatter(use_color=use_color)
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)

        if log_file:
            log_dir = os.path.dirname(log_file)
            if log_dir and not os.path.exists(log_dir):
                os.makedirs(log_dir, exist_ok=True)

            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(level)
            file_formatter = Formatter(use_color=False)
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)

        self.console_handler = console_handler
        self.file_handler = file_handler

    @classmethod
    @cache
    def get_logger(cls, name: str = "minecraft", level: int = logging.INFO,
                   log_file: Optional[str] = None, use_color: bool = True) -> logging.Logger:
        return cls(name, level, log_file, use_color).logger

    def set_level(self, level: int):
        self.logger.setLevel(level)
        if self.console_handler:
            self.console_handler.setLevel(level)
        if self.file_handler:
            self.file_handler.setLevel(level)

    def get_level_name(self) -> str:
        return logging.getLevelName(self.logger.getEffectiveLevel())

    def enable_debug(self):
        self.set_level(logging.DEBUG)

    def disable_debug(self):
        self.set_level(logging.INFO)

    def add_file_handler(self, log_file: str, level: int = logging.INFO):
        if self.file_handler:
            self.logger.removeHandler(self.file_handler)

        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)

        self.file_handler = logging.FileHandler(log_file, encoding='utf-8')
        self.file_handler.setLevel(level)
        file_formatter = Formatter(use_color=False)
        self.file_handler.setFormatter(file_formatter)
        self.logger.addHandler(self.file_handler)

    def remove_file_handler(self):
        if self.file_handler:
            self.logger.removeHandler(self.file_handler)
            self.file_handler = None


def getLogger(name: str = "pymcx") -> logging.Logger:
    return Logger.get_logger(name, level=logging.INFO, log_file=None, use_color=True)


def info(message: str, *args, **kwargs):
    logger = getLogger()
    logger.info(message, *args, **kwargs)


def debug(message: str, *args, **kwargs):
    logger = getLogger()
    logger.debug(message, *args, **kwargs)


def warning(message: str, *args, **kwargs):
    logger = getLogger()
    logger.warning(message, *args, **kwargs)


def error(message: str, *args, **kwargs):
    logger = getLogger()
    logger.error(message, *args, **kwargs)


def critical(message: str, *args, **kwargs):
    logger = getLogger()
    logger.critical(message, *args, **kwargs)


def set_log_level(level: int):
    instance = Logger()
    instance.set_level(level)
