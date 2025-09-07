import logging
from colorlog import ColoredFormatter
from contextlib import contextmanager


class IndentFormatter(ColoredFormatter):
    indent_level: int

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.indent_level = 0

    def format(self, record):
        prefix = " " * self.indent_level
        record.msg = prefix + str(record.getMessage())
        return super().format(record)

class Logger(logging.Logger):
    LOG_INDENT_SIZE = 4
    Format = "%(black)s[%(asctime)s] (%(name)s) %(log_color)s%(levelname)s%(reset)s: %(green)s%(message)s"
    Colors = {
        "DEBUG": "cyan",
        "INFO": "blue",
        "WARNING": "yellow",
        "ERROR": "red",
        "CRITICAL": "bold_red"
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        handler = logging.StreamHandler()
        handler.setFormatter(IndentFormatter(
            Logger.Format,
            log_colors=Logger.Colors
        ))
        self.addHandler(handler)
        self.setLevel(logging.INFO)

    def increase_indent(self):
        self.handlers[0].formatter.indent_level += Logger.LOG_INDENT_SIZE

    def decrease_indent(self):
        self.handlers[0].formatter.indent_level -= Logger.LOG_INDENT_SIZE

    @contextmanager
    def indented(self):
        self.increase_indent()
        try:
            yield
        finally:
            self.decrease_indent()
