from typing import TypedDict
import argparse
import logging
from logger import logger


class SchedulerConfig(TypedDict):
    config_file_path: str
    daemon_mode: bool
    scan_interval: int  # seconds


def parse() -> SchedulerConfig:
    parser = argparse.ArgumentParser("Gitea Issue Scheduler", add_help=False)
    parser.add_argument(
        "--help", "-h",
        help="Show this help message", action="help")
    parser.add_argument(
        "--config", "-c", default="config.toml",
        help="Config file path")
    parser.add_argument(
        "--log-file", "-l",
        help="Write logs to file")
    parser.add_argument(
        "--verbose", "-v",
        help="Enable detailed logging", action="store_true")
    parser.add_argument(
        "--daemon", "-d",
        help="Run continuously", action="store_true")
    parser.add_argument(
        "--scan-interval", "-s",
        default=86400,
        help="Scan interval in seconds (only used with --daemon mode)")
    args = parser.parse_args()

    if args.log_file:
        logger.add_file(args.log_file)

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    if args.daemon:
        try:
            ivalue = int(args.scan_interval)
        except ValueError:
            logger.log(logging.FATAL,
                       "Invalid scan interval: must be an integer")
            exit(1)
        if ivalue <= 0:
            logger.log(logging.FATAL,
                       "Invalid scan interval: must be positive")
            exit(1)

    return {
        "config_file_path": args.config,
        "daemon_mode": args.daemon,
        "scan_interval": int(args.scan_interval)
    }
