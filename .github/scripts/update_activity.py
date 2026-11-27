import email.utils
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET

USERNAME = "shuhuNB515"
BLOG_RSS_URL = "https://shu560.cn/rss.xml"
README_PATH = "README.md"
TERMINAL_SVG_PATH = "assets/neofetch-terminal.svg"
MAX_ACTIVITY = 5
MAX_POSTS = 5


def github_get(path):
    url = f"https://api.github.com/{path}"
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


def fetch_blog_posts():
    req = urllib.request.Request(
        BLOG_RSS_URL,
        headers={"User-Agent": "Mozilla/5.0 (compatible; GitHubProfileSync/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    lines = []
    for item in root.findall(".//item")[:MAX_POSTS]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        date_str = ""
        if pub_raw:
            try:
                dt = email.utils.parsedate_to_datetime(pub_raw)
                date_str = dt.strftime("%Y.%m.%d")
            except Exception:
                date_str = pub_raw[:10]
        if title and link:
            if date_str:
                lines.append(f"- `{date_str}` — **[{title}]({link})**")
            else:
                lines.append(f"- **[{title}]({link})**")
    return lines


def replace_section(content, section_name, lines):
    if not lines:
        return content
    marker_start = f"<!-- START_SECTION:{section_name} -->"
    marker_end = f"<!-- END_SECTION:{section_name} -->"
    replacement = f"{marker_start}\n" + "\n".join(lines) + f"\n{marker_end}"
    return re.sub(
        rf"{re.escape(marker_start)}.*?{re.escape(marker_end)}",
        replacement,
        content,
        flags=re.DOTALL,
    )


def update_terminal_svg():
    if not os.path.exists(TERMINAL_SVG_PATH):
        return
    try:
        repos = github_get(f"users/{USERNAME}/repos?per_page=100")
        repo_count = len(repos)
        star_count = sum(r.get("stargazers_count", 0) for r in repos)
    except Exception:
        return

    with open(TERMINAL_SVG_PATH, "r", encoding="utf-8") as f:
        svg = f.read()

    svg = re.sub(
        r"<!-- REPOS_START -->.*?<!-- REPOS_END -->",
        f"<!-- REPOS_START -->{repo_count} Public Repositories<!-- REPOS_END -->",
        svg,
        flags=re.DOTALL,
    )
    svg = re.sub(
        r"<!-- STARS_START -->.*?<!-- STARS_END -->",
        f"<!-- STARS_START -->{star_count} Stars Earned<!-- STARS_END -->",
        svg,
        flags=re.DOTALL,
    )

    with open(TERMINAL_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    try:
        events = github_get(f"users/{USERNAME}/events/public?per_page=30")
        act_lines = []
        seen = set()
        for ev in events:
            line = format_event(ev)
            if line and line not in seen:
                seen.add(line)
                act_lines.append(line)
            if len(act_lines) >= MAX_ACTIVITY:
                break
        content = replace_section(content, "activity", act_lines)
    except Exception:
        pass

    try:
        blog_lines = fetch_blog_posts()
        content = replace_section(content, "blog", blog_lines)
    except Exception:
        pass

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(content)

    update_terminal_svg()


if __name__ == "__main__":
    main()
