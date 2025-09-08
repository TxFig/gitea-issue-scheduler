import logging
from colorlog import ColoredFormatter
from contextlib import contextmanager


class IndentFormatter(logging.Formatter):
    indent_level: int

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.indent_level = 0

    def format(self, record):
        prefix = " " * self.indent_level
        record.indented_message = prefix + record.getMessage()
        return super().format(record)


class ColoredIndentFormatter(IndentFormatter, ColoredFormatter):
    pass


class Logger(logging.Logger):
    LOG_INDENT_SIZE = 4
    Stream_Format = "%(black)s[%(asctime)s] (%(name)s)\
        %(log_color)s%(levelname)s%(reset)s: %(green)s%(indented_message)s"
    Colors = {
        "DEBUG": "white",
        "INFO": "blue",
        "WARNING": "yellow",
        "ERROR": "red",
        "CRITICAL": "light_red"
    }
    File_Format = "[%(asctime)s] (%(name)s) %(levelname)s: %(indented_message)s"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        handler = logging.StreamHandler()
        self.file_formatter = IndentFormatter(Logger.File_Format)
        self.stream_formatter = ColoredIndentFormatter(
            Logger.Stream_Format,
            log_colors=Logger.Colors
        )
        handler.setFormatter(self.stream_formatter)
        self.addHandler(handler)
        self.setLevel(logging.INFO)

    def increase_indent(self):
        self.stream_formatter.indent_level += Logger.LOG_INDENT_SIZE
        self.file_formatter.indent_level += Logger.LOG_INDENT_SIZE

    def decrease_indent(self):
        self.stream_formatter.indent_level -= Logger.LOG_INDENT_SIZE
        self.file_formatter.indent_level -= Logger.LOG_INDENT_SIZE

    @contextmanager
    def indented(self):
        self.increase_indent()
        try:
            yield
        finally:
            self.decrease_indent()

    def add_file(self, filepath: str):
        file_handler = logging.FileHandler(filepath)
        file_handler.setFormatter(self.file_formatter)
        self.addHandler(file_handler)


logger = Logger(__name__)
