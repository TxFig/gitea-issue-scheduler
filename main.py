import binascii
import os.path
import tomllib
from urllib.parse import urlsplit
import base64
from slugify import slugify
import random
from dateutil.parser import isoparse
import logging
import time
from typing import TypedDict
import traceback

from logger import logger
import api
import cli
import scheduler


def generate_color() -> str:
    red = random.randint(0, 255)
    green = random.randint(0, 255)
    blue = random.randint(0, 255)
    return f"#{red:02x}{green:02x}{blue:02x}"


def ensure_label_exists(req_data: api.RequestData, label_name: str) -> int | None:
    labels = api.get_labels(req_data)
    if labels is None:
        logger.log(logging.ERROR, "Error getting labels")
        return None

    for label in labels:
        if label["name"] == label_name:
            return int(label["id"])

    logger.log(logging.INFO, f"Creating label {label_name}")
    label = api.create_label(req_data, label_name, generate_color())
    return int(label["id"])


def get_lastest_issue_by_created_at(issues: list[api.Issue]) -> api.Issue:
    return sorted(issues,
                  key=lambda issue: isoparse(issue["created_at"]),
                  reverse=True)[0]


def process_issue_template(req_data: api.RequestData, template: api.Template):
    template_file = api.get_file(req_data, template["file_name"])
    if template_file is None:
        logger.log(logging.ERROR, "Error getting issue template file")
        return

    try:
        content = base64.b64decode(template_file["content"]).decode()
    except (binascii.Error, ValueError, UnicodeEncodeError):
        logger.log(logging.ERROR, "Error decoding template issue file content")
        return
    replication = scheduler.extract_replication_rule(template_file["name"], content)
    if replication is None:
        logger.log(logging.ERROR, f"Replication text not found or invalid")
        return
    logger.log(logging.INFO, f"Replication text: \"{replication}\"")

    label_name = f"replicated/{slugify(template["name"])}"
    logger.log(logging.INFO, f"Label name: {label_name}")
    label_id = ensure_label_exists(req_data, label_name)
    if label_id is None:
        logger.log(logging.ERROR, f"Error getting label {label_name}")
        return
    logger.log(logging.DEBUG, f"Label id: {label_id}")

    issues = api.get_issues(req_data, label_name)
    if issues is None:
        logger.log(logging.ERROR, f"Error getting issues with label {label_name}")
        return

    if len(issues) == 0:
        logger.log(logging.INFO, f"No issues found with label")
        logger.log(logging.INFO, f"Creating new issue")
        api.create_issue(req_data, template, label_id)
        return

    latest_issue = get_lastest_issue_by_created_at(issues)
    if latest_issue["state"] == "open":
        logger.log(logging.INFO, "Found open issue with label")
        return
    last_issue_date = isoparse(latest_issue["created_at"])
    logger.log(logging.INFO, f"Last issue with label: {last_issue_date}")

    should_create_issue = scheduler.is_replication_due(replication, last_issue_date)
    if should_create_issue is None:
        return

    if should_create_issue:
        logger.log(logging.INFO, f"Creating new issue")
        api.create_issue(req_data, template, label_id)
    else:
        logger.log(logging.INFO, f"Minimum interval not reached")


class Repository(TypedDict):
    url: str
    token: str

def valid_repo(repo: Repository) -> bool:
    if repo.get("url") is None:
        logger.log(logging.ERROR, "Repo validation: url is missing")
        return False

    if not isinstance(repo["url"], str):
        logger.log(logging.ERROR, "Repo validation: url must be a string")
        return False

    if repo.get("token") is None:
        logger.log(logging.ERROR, "Repo validation: token is missing")
        return False

    if not isinstance(repo["token"], str):
        logger.log(logging.ERROR, "Repo validation: token must be a string")
        return False
    return True


def process_repo(repo: Repository):
    if not valid_repo(repo):
        return
    try:
        split_url = urlsplit(repo["url"])
    except ValueError:
        logger.log(logging.ERROR, "Error parsing url")
        return

    base_url = f"{split_url.scheme}://{split_url.netloc}"
    path_parts = [
        part
        for part in split_url.path.split("/")
        if part != ""
    ]
    if len(path_parts) != 2:
        logger.log(logging.ERROR, "Url path invalid (should only contain /user/repo)")
    owner, repo_name = path_parts

    req_data: api.RequestData = {
        "base_url": base_url,
        "owner": owner,
        "repo_name": repo_name,
        "token": repo["token"],
    }
    templates = api.get_issue_templates(req_data)
    if templates is None:
        logger.log(logging.ERROR, "Error getting issue templates")
        return

    for index, template in enumerate(templates):
        logger.log(logging.INFO,
                   f"Processing issue template {index+1}/{len(templates)}:")
        with logger.indented():
            process_issue_template(req_data, template)


def process_repos(repos: list[Repository]):
    for index, repo in enumerate(repos):
        logger.log(logging.INFO,
                   f"Processing repo {index+1}/{len(repos)}:")

        with logger.indented():
            process_repo(repo)


def main(program_config: cli.SchedulerConfig):
    config_exists = os.path.exists(program_config["config_file_path"])
    if not config_exists:
        logger.log(logging.FATAL,
                   f"Config file doesn't exist: \"{program_config["config_file_path"]}\"")
        exit(1)

    logger.log(logging.INFO,
               f"Config file \"{program_config["config_file_path"]}\"")

    with open(program_config["config_file_path"], "rb") as file:
        try:
            data = tomllib.load(file)
        except tomllib.TOMLDecodeError:
            logger.log(logging.FATAL,
                       "Error parsing config file")
            exit(1)

    repos = data.get("repo")
    if repos is None:
        logger.log(logging.FATAL, "No repo table found in config file")
        exit(1)

    if program_config["daemon_mode"]:
        logger.log(logging.INFO,
                   f"Starting daemon mode with interval {program_config["scan_interval"]}")
        while True:
            process_repos(repos)
            time.sleep(program_config["scan_interval"])

    process_repos(repos)


if __name__ == "__main__":
    try:
        config = cli.parse()
        main(config)
    except KeyboardInterrupt: pass
    except Exception as err:
        logger.log(logging.FATAL, f"Unhandled Error: {err}")
        traceback.print_exception(err)
        exit(1)


# TODO: support more labels, different ref, assignees, milestone
# TODO: add --dry-run
# TODO: parallel mode? (run repos and templates in parallel)
