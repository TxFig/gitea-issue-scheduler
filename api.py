from urllib.parse import urljoin, quote_plus
from urllib.request import Request, urlopen
import urllib.error
import json
from typing import TypedDict, Literal, Any
import logging
from logger import logger


API_PREFIX = "/api/v1"
# NOTE: issue_templates endpoint only looks for folders with issue templates
API_ISSUE_TEMPLATES = API_PREFIX + "/repos/{owner}/{repo}/issue_templates"
API_FILE            = API_PREFIX + "/repos/{owner}/{repo}/contents/{filepath}"
API_GET_LABELS      = API_PREFIX + "/repos/{owner}/{repo}/labels"  # GET
API_LABEL_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/labels"  # POST
API_ISSUES_SEARCH   = API_PREFIX + "/repos/issues/search?state=all&owner={owner}&labels={labels}"
API_ISSUE_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/issues"


def call_api(base_url: str, path: str, token: str, data=None) -> Any | None:
    url = urljoin(base_url, path)
    if not data:
        logger.log(logging.DEBUG, f"Request GET {url}")
    else:
        logger.log(logging.DEBUG,
                   f"Request POST {url} (data = {data})")

    headers = {
        "Accept": "application/json",
        "Authorization": f"token {token}",
        "Content-Type": "application/json"
    }
    request = Request(url, data, headers)
    try:
        with urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        logger.log(logging.ERROR,
                   f"Http error: code: {err.code}, message: {err.msg}")
        return None


class RequestData(TypedDict):
    base_url: str
    owner: str
    repo_name: str
    token: str


class Template(TypedDict):
    title: str
    name: str
    content: str
    file_name: str

def get_issue_templates(data: RequestData) -> list[Template] | None:
    return call_api(
        data["base_url"],
        API_ISSUE_TEMPLATES.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"])


class File(TypedDict):
    name: str
    content: str

def get_file(data: RequestData, filepath: str) -> File | None:
    return call_api(
        data["base_url"],
        API_FILE.format(
            owner=data["owner"], repo=data["repo_name"],
            filepath=filepath),
        data["token"])


class Label(TypedDict):
    name: str
    id: str

def get_labels(data: RequestData) -> list[Label] | None:
    return call_api(
        data["base_url"],
        API_GET_LABELS.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"]
    )


def create_label(data: RequestData, name: str, color: str) -> Label | None:
    return call_api(
        data["base_url"],
        API_LABEL_CREATE.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"],
        json.dumps({
            "name": name,
            "color": color,
        }).encode())


class IssueRepository(TypedDict):
    name: str

class Issue(TypedDict):
    state: Literal["open"] | Literal["closed"]
    created_at: str
    repository: IssueRepository

def get_issues(data: RequestData, label_name: str) -> list[Issue] | None:
    issues: list[Issue] | None = call_api(
        data["base_url"],
        API_ISSUES_SEARCH.format(
            owner=data["owner"],
            labels=quote_plus(label_name)
        ),
        data["token"]
    )
    if issues is None:
        return None
    return [
        issue
        for issue in issues
        if issue["repository"]["name"] == data["repo_name"]
    ]


def create_issue(data: RequestData, template: Template, label_id: int) -> Issue:
    return call_api(
        data["base_url"],
        API_ISSUE_CREATE.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"],
        json.dumps({
            "title": template["title"] or template["name"],
            "body": template["content"],
            "labels": [label_id]
        }).encode())
