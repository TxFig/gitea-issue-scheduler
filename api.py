from urllib.request import Request, urlopen
import urllib.error
import json
from typing import TypedDict, Literal
import logging
from logger import logger


API_PREFIX = "/api/v1"
API_ISSUE_TEMPLATES = API_PREFIX + "/repos/{owner}/{repo}/issue_templates"
API_FILE            = API_PREFIX + "/repos/{owner}/{repo}/contents/{filepath}"
API_GET_LABELS      = API_PREFIX + "/repos/{owner}/{repo}/labels"  # GET
API_LABEL_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/labels"  # POST
API_ISSUES_SEARCH   = API_PREFIX + "/repos/issues/search?state=all&owner={owner}&labels={labels}"
API_ISSUE_CREATE    = API_PREFIX + "/repos/{owner}/{repo}/issues"


def call_api(base_url: str, path: str, token: str, data=None):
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

def get_issue_templates(data: RequestData) -> list[Template]:
    return call_api(
        data["base_url"],
        API_ISSUE_TEMPLATES.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"])


class File(TypedDict):
    name: str
    content: str

def get_file(data: RequestData, filepath: str) -> File:
    return call_api(
        data["base_url"],
        API_FILE.format(
            owner=data["owner"], repo=data["repo_name"],
            filepath=filepath),
        data["token"])


class Label(TypedDict):
    name: str
    id: int

def get_labels(data: RequestData) -> list[Label]:
    return call_api(
        data["base_url"],
        API_GET_LABELS.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"]
    )


def create_label(data: RequestData, name: str, color: str) -> Label:
    return call_api(
        data["base_url"],
        API_LABEL_CREATE.format(owner=data["owner"], repo=data["repo_name"]),
        data["token"],
        json.dumps({
            "name": name,
            "color": color,
        }).encode())


class Issue(TypedDict):
    state: Literal["open"] | Literal["closed"]
    created_at: str

def get_issues(data: RequestData, label_name: str) -> list[Issue]:
    issues = call_api(
        data["base_url"],
        API_ISSUES_SEARCH.format(owner=data["owner"], labels=label_name),
        data["token"]
    )
    return list(filter(
        lambda issue: issue["repository"]["name"] == data["repo_name"],
        issues))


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
