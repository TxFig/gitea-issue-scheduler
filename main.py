import tomllib
import urllib.error
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json
import base64
import yaml
import yaml.error
from slugify import slugify
import random
from datetime import datetime, timezone
from recurrent.event_parser import RecurringEvent
from dateutil.rrule import rrulestr, rrule
from dateutil.parser import isoparse
from os import path
import logging
from logger import Logger
from typing import TypedDict, Literal
import argparse
import time


API_PREFIX = "/api/v1"
API_ISSUE_TEMPLATES = API_PREFIX + "/repos/{owner}/{repo}/issue_templates"
API_FILE            = API_PREFIX + "/repos/{owner}/{repo}/contents/{filepath}"
API_GET_LABELS      = API_PREFIX + "/repos/{owner}/{repo}/labels"  # GET
API_LABEL_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/labels"  # POST
API_ISSUES_SEARCH   = API_PREFIX + "/repos/issues/search?state=all&owner={owner}&labels={labels}"
API_ISSUE_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/issues"


logger = Logger(__name__)


def api_request(base_url: str, path: str, token: str, data=None):
    if not data:
        logger.log(logging.DEBUG, f"Request GET {base_url + path}")
    else:
        logger.log(logging.DEBUG,
                   f"Request POST {base_url + path} (data = {data})")

    headers = {
        "Accept": "application/json",
        "Authorization": f"token {token}",
        "Content-Type": "application/json"
    }
    request = Request(base_url + path, headers=headers, data=data)
    try:
        with urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        logger.log(logging.FATAL,
                   f"Http error: code: {err.code}, message: {err.msg}")
        exit(1)


def get_replication_string_yaml(yaml_string: str) -> str | None:
    try:
        data = yaml.safe_load(yaml_string)
    except yaml.error.YAMLError as err:
        logger.log(logging.FATAL, f"Yaml error: {err}")
        exit(1)
    return data.get("replication")


def get_replication_string_md(content: str) -> str | None:
    if not content.startswith("---"):
        return None
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None
    front_matter = parts[1]
    return get_replication_string_yaml(front_matter)


def get_replication(filepath: str, content: str) -> rrule | None:
    _, extension = path.splitext(filepath)
    if extension == ".md":
        replication = get_replication_string_md(content)
    else:
        replication = get_replication_string_yaml(content)

    if replication is None or not isinstance(replication, str):
        return None
    return replication


def random_color() -> str:
    red = random.randint(0, 255)
    green = random.randint(0, 255)
    blue = random.randint(0, 255)
    return f"#{red:02x}{green:02x}{blue:02x}"


class RequestData(TypedDict):
    base_url: str
    owner: str
    repo_name: str
    token: str


def get_or_create_label(info: RequestData, target_label: str) -> int:
    labels_data: list[dict] = api_request(
        info["base_url"],
        API_GET_LABELS.format(owner=info["owner"], repo=info["repo_name"]),
        info["token"])

    label_id = None
    for label in labels_data:
        if label["name"] == target_label:
            label_id = int(label["id"])
            break
    else:
        logger.log(logging.INFO, f"Creating label {target_label}")
        create_label_data = api_request(
            info["base_url"],
            API_LABEL_CREATE.format(owner=info["owner"], repo=info["repo_name"]),
            info["token"],
            json.dumps({
                "name": target_label,
                "color": random_color(),
            }).encode())
        label_id = int(create_label_data["id"])
    return label_id


def get_last_issue_with_label(
    info: RequestData, target_label: str
) -> Literal["open-issue"] | datetime | None:
    issues = api_request(
        info["base_url"],
        API_ISSUES_SEARCH.format(owner=info["owner"], labels=target_label),
        info["token"])
    issues = list(filter(
        lambda issue: issue["repository"]["name"] == info["repo_name"],
        issues))
    last_issue_create_date = datetime.min.replace(tzinfo=timezone.utc)

    for issue in issues:
        if issue["state"] == "open":
            return "open-issue"
        create_at = isoparse(issue["created_at"])
        if create_at > last_issue_create_date:
            last_issue_create_date = create_at

    if last_issue_create_date == datetime.min.replace(tzinfo=timezone.utc):
        return None
    return last_issue_create_date


def create_issue(info: RequestData, template: dict, label_id: int):
    logger.log(logging.INFO, f"Creating new issue")
    api_request(
        info["base_url"],
        API_ISSUE_CREATE.format(owner=info["owner"], repo=info["repo_name"]),
        info["token"],
        json.dumps({
            "title": template["title"] or template["name"],
            "body": template["content"],
            "labels": [label_id]
        }).encode())


def handle_template(info: RequestData, template):
    template_file_data = api_request(
        info["base_url"],
        API_FILE.format(
            owner=info["owner"], repo=info["repo_name"],
            filepath=template["file_name"]),
        info["token"])

    content = base64.b64decode(template_file_data["content"]).decode()
    replication = get_replication(template_file_data["name"], content)
    if replication is None:
        logger.log(logging.INFO, f"Replication text not found or invalid")
        return
    logger.log(logging.INFO, f"Replication text: \"{replication}\"")

    target_label = f"replicated/{slugify(template["name"])}"
    logger.log(logging.INFO, f"Label name: {target_label}")
    label_id = get_or_create_label(info, target_label)
    logger.log(logging.DEBUG, f"Label id: {label_id}")

    last_issue_create_date = get_last_issue_with_label(info, target_label)
    if last_issue_create_date == "open-issue":
        logger.log(logging.INFO, "Found open issue with label")
        return

    if last_issue_create_date is None:
        logger.log(logging.INFO, f"No issues found with label")
        create_issue(info, template, label_id)
        return
    logger.log(logging.INFO, f"Last issue with label: {last_issue_create_date}")

    recurrent = RecurringEvent()
    recurrent.parse(replication)
    logger.log(logging.DEBUG, f"Replication rule: {recurrent.get_RFC_rrule()}")

    # NOTE: If no dtstart is provided, rrulestr defaults to the current time.
    # This causes rr.after(past_time) to return a recurrence after "now"
    # instead of the past. To ensure correct behavior, set dtstart to the last
    # issue creation date.
    replication_rule = rrulestr(recurrent.get_RFC_rrule(),
                                dtstart=last_issue_create_date)

    if replication_rule.after(last_issue_create_date) <= datetime.now(timezone.utc):
        create_issue(info, template, label_id)
    else:
        logger.log(logging.INFO, f"Minimum interval not reached")


def handle_repo(url: str, token: str):
    split_url = urlsplit(url)
    base_url = f"{split_url.scheme}://{split_url.netloc}"
    path_parts = split_url.path[1:].split("/")
    owner, repo_name = filter(lambda part: part != "", path_parts)

    templates_data = api_request(
        base_url,
        API_ISSUE_TEMPLATES.format(owner=owner, repo=repo_name),
        token)

    for index, template in enumerate(templates_data):
        logger.log(logging.INFO,
                   f"Processing template {index+1}/{len(templates_data)}:\
                    \"{template["file_name"]}\"")
        with logger.indented():
            handle_template({
                "base_url": base_url,
                "owner": owner,
                "repo_name": repo_name,
                "token": token,
            }, template)


class ProgramConfig(TypedDict):
    config_file_path: str
    daemon_mode: bool
    scan_interval: int


def process_repos(repos: list[dict]):
    for index, repo in enumerate(repos):
        logger.log(logging.INFO,
                   f"Processing repo {index+1}/{len(repos)}:\
                    \"{repo.get("url")}\"")

        with logger.indented():
            if repo.get("url") is None:
                logger.log(logging.FATAL, "repo: url missing")
                exit(1)
            if repo.get("token") is None:
                logger.log(logging.FATAL, "repo: token missing")
                exit(1)

            handle_repo(repo["url"], repo["token"])


def main(program_config: ProgramConfig):
    logger.log(logging.INFO,
               f"Opening config file \"{program_config["config_file_path"]}\"")
    with open(program_config["config_file_path"], "rb") as file:
        data = tomllib.load(file)

    repos = data.get("repo")
    if repos is None:
        logger.log(logging.FATAL, "No repos found in config file")
        exit(1)

    if (program_config["daemon_mode"]):
        while True:
            process_repos(repos)
            time.sleep(program_config["scan_interval"])

    process_repos(repos)


def cli() -> ProgramConfig:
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


if __name__ == "__main__":
    try:
        config = cli()
        main(config)
    except KeyboardInterrupt:
        exit(0)
    except Exception as err:
        logger.log(logging.FATAL, f"Unhandled Error: {err}")
        exit(1)

# TODO: add issue due date?
# TODO: support more labels, different ref, assignees, milestone
# TODO: write tests
# TODO: add --dry-run
# TODO: parallel mode?
