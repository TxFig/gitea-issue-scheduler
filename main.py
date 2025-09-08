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


def ensure_label_exists(req_data: api.RequestData, label_name: str) -> int:
    labels = api.get_labels(req_data)

    for label in labels:
        if label["name"] == label_name:
            return int(label["id"])

    logger.log(logging.INFO, f"Creating label {label_name}")
    label = api.create_label(req_data, label_name, generate_color())
    return int(label["id"])


def find_latest_issue_by_label(
    req_data: api.RequestData, label_name: str
) -> api.Issue | None:
    issues = api.get_issues(req_data, label_name)
    if len(issues) == 0:
        return None
    return sorted(issues,
                  key=lambda issue: isoparse(issue["created_at"]),
                  reverse=True)[0]


def process_issue_template(req_data: api.RequestData, template: api.Template):
    template_file = api.get_file(req_data, template["file_name"])

    content = base64.b64decode(template_file["content"]).decode()
    replication = scheduler.extract_replication_rule(template_file["name"], content)
    if replication is None:
        logger.log(logging.INFO, f"Replication text not found or invalid")
        return
    logger.log(logging.INFO, f"Replication text: \"{replication}\"")

    label_name = f"replicated/{slugify(template["name"])}"
    logger.log(logging.INFO, f"Label name: {label_name}")
    label_id = ensure_label_exists(req_data, label_name)
    logger.log(logging.DEBUG, f"Label id: {label_id}")

    latest_issue = find_latest_issue_by_label(req_data, label_name)
    if latest_issue is None:
        logger.log(logging.INFO, f"No issues found with label")
        logger.log(logging.INFO, f"Creating new issue")
        api.create_issue(req_data, template, label_id)
        return

    if latest_issue["state"] == "open":
        logger.log(logging.INFO, "Found open issue with label")
        return
    last_issue_date = isoparse(latest_issue["created_at"])
    logger.log(logging.INFO, f"Last issue with label: {last_issue_date}")

    if scheduler.is_replication_due(replication, last_issue_date):
        logger.log(logging.INFO, f"Creating new issue")
        api.create_issue(req_data, template, label_id)
    else:
        logger.log(logging.INFO, f"Minimum interval not reached")


class Repository(TypedDict):
    url: str
    token: str


def process_repository(repo: Repository):
    split_url = urlsplit(repo["url"])
    base_url = f"{split_url.scheme}://{split_url.netloc}"
    path_parts = split_url.path[1:].split("/")
    owner, repo_name = filter(lambda part: part != "", path_parts)

    req_data: api.RequestData = {
        "base_url": base_url,
        "owner": owner,
        "repo_name": repo_name,
        "token": repo["token"],
    }
    templates = api.get_issue_templates(req_data)

    for index, template in enumerate(templates):
        logger.log(logging.INFO,
                   f"Processing template {index+1}/{len(templates)}:\
                    \"{template["file_name"]}\"")
        with logger.indented():
            process_issue_template(req_data, template)


def process_repos(repos: list[Repository]):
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

            process_repository(repo)


def main(program_config: cli.SchedulerConfig):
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


if __name__ == "__main__":
    try:
        config = cli.parse()
        main(config)
    except KeyboardInterrupt:
        exit(0)
    except Exception as err:
        logger.log(logging.FATAL, f"Unhandled Error: {err}")
        traceback.print_exception()
        exit(1)


# TODO: support more labels, different ref, assignees, milestone
# TODO: add --dry-run
# TODO: parallel mode? (run repos and templates in parallel)
