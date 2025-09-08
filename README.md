# Gitea Issue Scheduler

This service converts Issue (or PR) templates into a lightweight maintenance scheduler.
Add a `replication:` field to the front-matter of any template and write a plain-English rule such as “**weekly on Wednesday**” or “**monthly on the 1st Monday**”. Whenever the rule resolves to “today”, the service raises a new Issue; when the task is done you close it as usual.

---

## Design

* **Repo + token list** – A small config file maps repositories to personal-access tokens; the daemon authenticates with the standard `Authorization: token …` header used by the Gitea REST API. ([Gitea Documentation][1])
* **Template scan** – Each repository is checked for `ISSUE_TEMPLATE*.{md,yml}` files that Gitea recognises, and their YAML/MD front-matter is parsed. ([Gitea Documentation][2])
* **Schedule parsing** – The text in `replication:` is fed to a natural-language recurrence parser (**recurrent**) to obtain an RRULE-like object. ([GitHub][3])
* **Decision engine** – If `rrule.after(last_issue_time) ≤ now` and no open Issue with label `replicated/<template-slug>` exists, the service POSTs a new Issue; closed Issues serve as the audit trail.
* **Observability** – CLI flags enable dry-run mode and expose Prometheus metrics.

---

## Example `replication:` phrases

```
weekly
weekly on Wednesday
monthly
monthly on the 13th
monthly on the 1st Monday
```

---

### Out of scope

* No back-filling of schedules; only future occurrences are created.
* Cron syntax is intentionally excluded to keep templates readable by non-developers.

---

## Installation

Requires python >= 3.8 ([Python][4])

### 1. Clone Repository
```shell
git clone https://gitea.alluna.pt/Alluna/gitea-issue-scheduler
cd gitea-issue-scheduler
```

### 2. Initialize python virtual environment
```shell
python -m venv .venv
./.venv/Scripts/activate
```

### 3. Install dependencies
```shell
pip install -r requirements.txt
```

---

## Run

In python virtual environment:
```
python main.py
```
---

## CLI Arguments

- `--config <filepath>`: Config file path (default: `config.toml`)
- `--log-file <filepath>`: Write logs to file
- `--verbose`: Enable detailed logging
- `--daemon`: Run continuously
- `--scan-interval <interval>`: Scan interval in seconds (only used with `--daemon` mode)


[1]: https://docs.gitea.io/en-us/development/api-usage/ "API Usage | Gitea Documentation"
[2]: https://docs.gitea.com/usage/issue-pull-request-templates "Issue and Pull Request Templates | Gitea Documentation"
[3]: https://github.com/kvh/recurrent "recurrent"
[4]: https://python.org/ "Python"
