from os import path
import logging
from datetime import datetime, timezone
from logger import logger
import yaml
import yaml.error
from recurrent.event_parser import RecurringEvent
from dateutil.rrule import rrulestr


def parse_replication_from_yaml(content: str) -> str | None:
    try:
        data = yaml.safe_load(content)
    except yaml.error.YAMLError:
        logger.log(logging.ERROR, f"Error parsing yaml content")
        return None
    return data.get("replication")


def parse_replication_from_markdown(content: str) -> str | None:
    if not content.startswith("---"):
        return None
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None
    front_matter = parts[1]
    return parse_replication_from_yaml(front_matter)


def extract_replication_rule(filepath: str, content: str) -> str | None:
    _, extension = path.splitext(filepath)
    if extension == ".md":
        replication = parse_replication_from_markdown(content)
    else: # .yml or .yaml
        replication = parse_replication_from_yaml(content)

    if not isinstance(replication, str):
        return None
    return replication


def is_replication_due(replication: str, last_issue_date: datetime) -> bool | None:
    recurrent = RecurringEvent()
    recurrent.parse(replication)

    if not recurrent.is_recurring:
        logger.log(logging.ERROR, "Replication rule not recurrent")
        return None

    logger.log(logging.DEBUG, f"Replication rule: {recurrent.get_RFC_rrule()}")

    # NOTE: If no dtstart is provided, rrulestr defaults to the current time.
    # This causes rr.after(past_time) to return a recurrence after now
    # instead of the past. To ensure correct behavior, dtstart is set to the last
    # issue creation date. (This overwrites dtstart in set in replication text)
    replication_rule = rrulestr(recurrent.get_RFC_rrule(),
                                dtstart=last_issue_date)
    return replication_rule.after(last_issue_date) <= datetime.now(timezone.utc)
