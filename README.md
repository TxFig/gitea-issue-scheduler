# gitea-issue-scheduler

This service converts Issue (or PR) templates into a lightweight maintenance scheduler.
Add a replication: field to the front-matter of any template and write a plain-English rule such as “weekly on Wednesday” or “monthly on the 1st Monday”. Whenever the rule resolves to “today”, the service raises a new Issue; when the task is done you close it as usual.