import json
import os
import re
import urllib.request

USERNAME = "shuhuNB515"
README_PATH = "README.md"
MAX_ITEMS = 5


def fetch_events():
    url = f"https://api.github.com/users/{USERNAME}/events/public?per_page=30"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-updater",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_event(event):
    etype = event.get("type", "")
    repo = event.get("repo", {}).get("name", "")
    if not repo or repo == f"{USERNAME}/{USERNAME}":
        return None

    date = event.get("created_at", "")[:10].replace("-", ".")
    repo_url = f"https://github.com/{repo}"
    payload = event.get("payload", {})

    if etype == "PushEvent":
        branch = payload.get("ref", "").replace("refs/heads/", "") or "main"
        return f"- `{date}` · `PUSH` — **[{repo}]({repo_url})** (`{branch}`)"
    if etype == "CreateEvent":
        ref = payload.get("ref") or payload.get("master_branch") or "main"
        return f"- `{date}` · `CREATE` — **[{repo}]({repo_url})** (`{ref}`)"
    if etype == "WatchEvent":
        return f"- `{date}` · `STAR` — **[{repo}]({repo_url})**"
    if etype == "PullRequestEvent":
        action = payload.get("action", "updated").upper()
        pr_num = payload.get("number", "")
        return f"- `{date}` · `PR {action}` — **[{repo}#{pr_num}]({repo_url}/pull/{pr_num})**"
    if etype == "IssuesEvent":
        action = payload.get("action", "updated").upper()
        issue_num = payload.get("issue", {}).get("number", "")
        return f"- `{date}` · `ISSUE {action}` — **[{repo}#{issue_num}]({repo_url}/issues/{issue_num})**"
    if etype == "ReleaseEvent":
        tag = payload.get("release", {}).get("tag_name", "")
        return f"- `{date}` · `RELEASE` — **[{repo}]({repo_url})** (`{tag}`)"
    return None


def main():
    events = fetch_events()
    lines = []
    seen = set()

    for ev in events:
        line = format_event(ev)
        if line and line not in seen:
            seen.add(line)
            lines.append(line)
        if len(lines) >= MAX_ITEMS:
            break

    if not lines:
        return

    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    replacement = "<!-- START_SECTION:activity -->\n" + "\n".join(lines) + "\n<!-- END_SECTION:activity -->"
    updated = re.sub(
        r"<!-- START_SECTION:activity -->.*?<!-- END_SECTION:activity -->",
        replacement,
        content,
        flags=re.DOTALL,
    )

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(updated)


if __name__ == "__main__":
    main()
