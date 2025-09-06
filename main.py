import tomllib
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json
import base64
import yaml
from slugify import slugify
import random
from datetime import datetime, timezone
from recurrent.event_parser import RecurringEvent
from dateutil.rrule import rrulestr
from dateutil.parser import isoparse


CONFIG = "config.toml"
API_PREFIX = "/api/v1"
API_ISSUE_TEMPLATES = API_PREFIX + "/repos/{owner}/{repo}/issue_templates"
API_FILE            = API_PREFIX + "/repos/{owner}/{repo}/contents/{filepath}"
API_GET_LABELS      = API_PREFIX + "/repos/{owner}/{repo}/labels" # GET
API_LABEL_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/labels" # POST
API_ISSUES_SEARCH   = API_PREFIX + "/repos/issues/search?owner={owner}&labels={labels}&state=all"
API_ISSUE_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/issues"


def api_request(base_url: str, path: str, token: str, data=None):
    headers = {
        "Accept": "application/json",
        "Authorization": f"token {token}",
        "Content-Type": "application/json"
    }
    request = Request(base_url + path, headers=headers, data=data)
    # try:
    with urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))
    # except urllib.error.HTTPError as err:
    #     body = err.read().decode()
    #     pass

def get_replication_string(content: str) -> str | None:
    if not content.startswith("---"):
        return None
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None
    front_matter = parts[1]
    data = yaml.safe_load(front_matter)
    return data.get("replication")

def random_color() -> str:
    red = random.randint(0, 255)
    green = random.randint(0, 255)
    blue = random.randint(0, 255)
    return f"#{red:02x}{green:02x}{blue:02x}"

def handle_repo(url: str, token: str):
    split_url = urlsplit(url)
    base_url = f"{split_url.scheme}://{split_url.netloc}"
    path_parts = split_url.path[1:].split("/")
    owner, repo_name = filter(lambda part: part != "", path_parts)

    templates_data = api_request(base_url,
                                 API_ISSUE_TEMPLATES.format(owner=owner, repo=repo_name),
                                 token)

    for template in templates_data:
        template_file_data = api_request(base_url,
                                         API_FILE.format(owner=owner, repo=repo_name, filepath=template["file_name"]),
                                         token)

        # TODO: check if file is yaml or md
        replication = get_replication_string(
            base64.b64decode(template_file_data["content"]).decode()
        )
        if replication == None or type(replication) != str:
            continue

        recurrent = RecurringEvent()
        recurrent.parse(replication)
        replication_rule = rrulestr(recurrent.get_RFC_rrule())

        # Does the label exist?
        target_label = f"replicated/{slugify(template["name"])}"
        labels_data: list[dict] = api_request(base_url,
                                              API_GET_LABELS.format(owner=owner, repo=repo_name),
                                              token)

        label_id = None
        for label in labels_data:
            if label["name"] == target_label:
                label_id = int(label["id"])
                break
        else:
            # Create Label
            create_label_data = api_request(base_url,
                                            API_LABEL_CREATE.format(owner=owner, repo=repo_name),
                                            token,
                                            json.dumps({
                                                "name": target_label,
                                                "color": random_color(),
                                            }).encode())
            label_id = int(create_label_data["id"])

        # Get all issues with label
        issues = api_request(base_url,
                             API_ISSUES_SEARCH.format(owner=owner, labels=target_label),
                             token)
        last_issue_create_date = datetime.min.replace(tzinfo=timezone.utc)

        for issue in issues:
            if issue["state"] == "open":
                return
            create_at = isoparse(issue["created_at"])
            if create_at > last_issue_create_date:
                last_issue_create_date = create_at

        def create_issue():
            api_request(base_url,
                        API_ISSUE_CREATE.format(owner=owner, repo=repo_name),
                        token,
                        json.dumps({
                            "title": template["title"] if template["title"] else template["name"],
                            "body": template["content"],
                            "labels": [label_id]
                        }).encode())

        # No issues (Create issue)
        if last_issue_create_date == datetime.min.replace(tzinfo=timezone.utc):
            create_issue()
            return

        # Check if's time to create issue
        if replication_rule.after(last_issue_create_date.replace(tzinfo=None)) <= datetime.now(): # not working
            create_issue()


def main():
    with open(CONFIG, "rb") as file:
        data = tomllib.load(file)

    repos = data.get("repo")
    if repos == None:
        raise Exception("No repos found in config file")

    for repo in repos:
        if repo.get("url") == None:
            raise Exception("repo: url missing")
        if repo.get("token") == None:
            raise Exception("repo: token missing")

        handle_repo(repo["url"], repo["token"])


if __name__ == "__main__":
    main()


# TODO: handle errors in api request
# TODO: handle errors in yaml parsing
# TODO: add issue due date?
# TODO: support more labels, different ref, assignees, milestone, auto-close?
# TODO: support specific label color?
