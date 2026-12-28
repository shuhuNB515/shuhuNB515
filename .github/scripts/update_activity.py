import email.utils
import html as _h
import json
import math
import os
import re
import urllib.request
import xml.etree.ElementTree as ET

USERNAME = "shuhuNB515"
EXCLUDED_ORGS = ("GeWu-academy",)
BLOG_RSS_URL = "https://shu560.cn/rss.xml"
README_PATH = "README.md"
TERMINAL_SVG_PATH = "assets/neofetch-terminal.svg"
TELEMETRY_SVG_PATH = "assets/github-telemetry.svg"
TELEMETRY_BAR_SVG_PATH = "assets/telemetry-bar.svg"
OSS_SVG_PATH = "assets/oss-contributions.svg"
HERO_SVG_PATH = "assets/hero-stats.svg"
TROPHY_SVG_PATH = "assets/trophy-constellation.svg"
CONTRIB_3D_SVG_PATH = "assets/contrib-3d-constellation.svg"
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

    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt == 2:
                raise


def github_graphql(query):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    body = json.dumps({"query": query}).encode("utf-8")
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=body,
                method="POST",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "User-Agent": f"{USERNAME}-profile-updater",
                },
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt == 2:
                raise


def fmt_stars(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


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


def fetch_user_summary():
    try:
        user = github_get(f"users/{USERNAME}")
        repos = github_get(f"users/{USERNAME}/repos?per_page=100")
        stars = sum(r.get("stargazers_count", 0) for r in repos)
        orig_stars = sum(r.get("stargazers_count", 0) for r in repos if not r.get("fork"))
        return {
            "followers": user.get("followers", 0),
            "public_repos": user.get("public_repos", len(repos)),
            "stars": stars,
            "orig_stars": orig_stars,
        }
    except Exception:
        return None


def update_terminal_svg(user_summary):
    if not user_summary or not os.path.exists(TERMINAL_SVG_PATH):
        return
    with open(TERMINAL_SVG_PATH, "r", encoding="utf-8") as f:
        svg = f.read()

    svg = re.sub(
        r"<!-- REPOS_START -->.*?<!-- REPOS_END -->",
        f"<!-- REPOS_START -->{user_summary['public_repos']} Public Repositories<!-- REPOS_END -->",
        svg,
        flags=re.DOTALL,
    )
    svg = re.sub(
        r"<!-- STARS_START -->.*?<!-- STARS_END -->",
        f"<!-- STARS_START -->{user_summary['stars']} Stars Earned<!-- STARS_END -->",
        svg,
        flags=re.DOTALL,
    )
    with open(TERMINAL_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def generate_telemetry_bar_svg(user_summary, oss_summary):
    """Lightweight single-bar live telemetry replacing slow external shields.io/komarev badges."""
    followers = user_summary["followers"] if user_summary else 0
    repos_n = user_summary["public_repos"] if user_summary else 0
    stars = user_summary["stars"] if user_summary else 0
    c100k = oss_summary["count_100k"] if oss_summary else 0
    merged = oss_summary["total_merged"] if oss_summary else 0

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 42" width="1000" height="42">
  <defs>
    <linearGradient id="bar-bg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#09090b"/>
      <stop offset="50%" stop-color="#0e080d"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <style>
      .tag {{ font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace; font-size:10px; letter-spacing:1.2px; fill:#a1a1aa; }}
      .val {{ fill:#fafafa; font-weight:700; }}
      .acc {{ fill:#fda4af; font-weight:700; }}
      .cy {{ fill:#67e8f9; font-weight:700; }}
      .gd {{ fill:#fcd34d; font-weight:700; }}
      .dot {{ animation: blink 2.4s ease-in-out infinite; }}
      @keyframes blink {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.25; }} }}
    </style>
  </defs>
  <rect x="0.5" y="0.5" width="999" height="41" rx="9" fill="url(#bar-bg)" stroke="#27272a"/>
  <circle cx="22" cy="21" r="3.2" fill="#f43f5e" class="dot"/>
  <text x="34" y="25" class="tag"><tspan class="acc">LIVE</tspan>  ·  FOLLOWERS <tspan class="val">{followers}</tspan>  ·  REPOS <tspan class="val">{repos_n}</tspan>  ·  STARS <tspan class="gd">★ {stars}</tspan>  ·  OSS PRs <tspan class="acc">{merged}</tspan>  ·  100K★ CLUB <tspan class="cy">{c100k} REPOS</tspan></text>
  <text x="978" y="25" text-anchor="end" class="tag">SCORPIUS ♏ · <tspan class="acc">α SCO</tspan></text>
</svg>
"""
    os.makedirs(os.path.dirname(TELEMETRY_BAR_SVG_PATH), exist_ok=True)
    with open(TELEMETRY_BAR_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def generate_oss_contributions_svg():
    """High-Star OSS Hall of Fame: excludes personal and own-org repos, ranks top projects by Stars + shows latest high-star merged PRs."""
    org_exclusions = "".join(f"+-org:{org}" for org in EXCLUDED_ORGS)
    counts = {}
    all_items = []
    total_merged = 0
    try:
        for page in range(1, 6):
            data = github_get(
                f"search/issues?q=is:pr+is:merged+author:{USERNAME}+-user:{USERNAME}{org_exclusions}"
                f"&sort=updated&order=desc&per_page=100&page={page}"
            )
            items = data.get("items", [])
            total_merged = data.get("total_count", total_merged)
            for it in items:
                repo = it["repository_url"].split("/repos/")[-1]
                counts[repo] = counts.get(repo, 0) + 1
                all_items.append(it)
            if len(items) < 100:
                break
    except Exception:
        return None
    if not counts:
        return None

    stars = {}
    for name in counts:
        try:
            stars[name] = github_get(f"repos/{name}").get("stargazers_count", 0)
        except Exception:
            stars[name] = 0

    ranked = sorted(counts.items(), key=lambda kv: (stars.get(kv[0], 0), kv[1]), reverse=True)
    top_repos = ranked[:8]
    repos_n = len(counts)
    count_100k = sum(1 for r in counts if stars.get(r, 0) >= 100_000)
    count_10k = sum(1 for r in counts if stars.get(r, 0) >= 10_000)
    count_1k = sum(1 for r in counts if stars.get(r, 0) >= 1_000)
    total_star_reach = sum(stars.values())

    # Left column: Top 8 High-Star Repositories (sorted by Stars DESC)
    left_rows = []
    for i, (name, pr_cnt) in enumerate(top_repos):
        y = 100 + i * 28
        st = stars.get(name, 0)
        if st >= 100_000:
            tier, t_fg, t_bg, t_bd = "100K+", "#fda4af", "#4c0519", "#f43f5e"
        elif st >= 10_000:
            tier, t_fg, t_bg, t_bd = "10K+", "#d8b4fe", "#2e1065", "#a855f7"
        elif st >= 1_000:
            tier, t_fg, t_bg, t_bd = "1K+", "#67e8f9", "#083344", "#06b6d4"
        else:
            tier, t_fg, t_bg, t_bd = "OSS", "#a1a1aa", "#18181b", "#3f3f46"

        short_name = name if len(name) <= 34 else name[:33] + "…"
        pr_label = f"{pr_cnt} PR" if pr_cnt == 1 else f"{pr_cnt} PRs"
        left_rows.append(
            f'<rect x="24" y="{y - 12}" width="44" height="17" rx="4" fill="{t_bg}" stroke="{t_bd}" stroke-opacity="0.6"/>'
            f'<text x="46" y="{y}" text-anchor="middle" class="tier" fill="{t_fg}">{tier}</text>'
            f'<text x="78" y="{y}" class="repo">{_h.escape(short_name)}</text>'
            f'<text x="476" y="{y}" text-anchor="end" class="star">★ {fmt_stars(st)}</text>'
            f'<rect x="490" y="{y - 12}" width="62" height="17" rx="4" fill="#14141b" stroke="#27272a"/>'
            f'<text x="521" y="{y}" text-anchor="middle" class="prn">{pr_label}</text>'
        )

    # Right column: 5 Most Recently Merged PRs in High-Star (>= 1k) Repos
    recent_high_star = []
    for it in all_items:
        repo = it["repository_url"].split("/repos/")[-1]
        st = stars.get(repo, 0)
        if st < 1_000:
            continue
        merged_at = (it.get("pull_request") or {}).get("merged_at") or it.get("closed_at") or it.get("updated_at") or ""
        recent_high_star.append((merged_at, repo, st, it.get("number", 0), (it.get("title") or "").strip()))
    recent_high_star.sort(key=lambda x: x[0], reverse=True)

    right_rows = []
    for i, (merged_at, repo, st, num, title) in enumerate(recent_high_star[:5]):
        y = 100 + i * 38
        dt = merged_at[5:10].replace("-", ".") if len(merged_at) >= 10 else "LIVE"
        short_repo = repo.split("/")[-1]
        if len(short_repo) > 22:
            short_repo = short_repo[:21] + "…"
        clean_title = re.sub(r"\s+", " ", title)
        short_title = clean_title if len(clean_title) <= 44 else clean_title[:43] + "…"
        right_rows.append(
            f'<rect x="596" y="{y - 12}" width="40" height="16" rx="3" fill="#18181b" stroke="#27272a"/>'
            f'<text x="616" y="{y - 1}" text-anchor="middle" class="pdt">{_h.escape(dt)}</text>'
            f'<text x="644" y="{y - 1}" class="pr-repo">{_h.escape(short_repo)}#{num}</text>'
            f'<text x="974" y="{y - 1}" text-anchor="end" class="pr-st">★ {fmt_stars(st)}</text>'
            f'<text x="596" y="{y + 15}" class="pr-ttl">{_h.escape(short_title)}</text>'
        )

    height = 342
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}" width="1000" height="{height}">
  <defs>
    <linearGradient id="oss-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0a0a0f"/><stop offset="100%" stop-color="#050508"/>
    </linearGradient>
    <radialGradient id="oss-neb" cx="84%" cy="84%" r="34%">
      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.18"/>
      <stop offset="60%" stop-color="#a855f7" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#050508" stop-opacity="0"/>
    </radialGradient>
    <style>
      .hdr {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; letter-spacing:2px; fill:#fb7185; font-weight:700; }}
      .subhdr {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10px; letter-spacing:1.4px; fill:#71717a; font-weight:600; }}
      .sum {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#a1a1aa; }}
      .tier {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9px; font-weight:700; }}
      .repo {{ font-family:'Inter',-apple-system,sans-serif; font-size:12.5px; fill:#f4f4f5; font-weight:500; }}
      .star {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; fill:#fbbf24; font-weight:600; }}
      .prn {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10px; fill:#fda4af; font-weight:700; }}
      .pdt {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9px; fill:#a1a1aa; }}
      .pr-repo {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#fda4af; font-weight:600; }}
      .pr-st {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; fill:#fbbf24; }}
      .pr-ttl {{ font-family:'Inter',-apple-system,sans-serif; font-size:11px; fill:#a1a1aa; }}
      .foot {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; letter-spacing:1px; fill:#71717a; }}
      .live {{ animation: blink 2.2s ease-in-out infinite; }}
      @keyframes blink {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.25; }} }}
      .cflow {{ stroke-dasharray: 28 240; stroke-dashoffset: 268; animation: cf 5s ease-in-out infinite; }}
      @keyframes cf {{ 0% {{ stroke-dashoffset:268; opacity:0; }} 15% {{ opacity:1; }} 85% {{ opacity:.9; }} 100% {{ stroke-dashoffset:-28; opacity:0; }} }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="999" height="{height - 1}" rx="14" fill="url(#oss-bg)" stroke="#27272a"/>
  <rect x="1" y="1" width="998" height="{height - 2}" rx="13" fill="url(#oss-neb)"/>

  <!-- Header -->
  <circle cx="26" cy="30" r="3.4" fill="#f43f5e" class="live"/>
  <text x="38" y="34" class="hdr">HIGH-STAR OSS HALL OF FAME · MERGED CONTRIBUTIONS</text>
  <text x="974" y="34" text-anchor="end" class="sum">
    <tspan fill="#fda4af" font-weight="700">{count_100k} × 100K★</tspan>  ·  <tspan fill="#d8b4fe" font-weight="700">{count_10k} × 10K★</tspan>  ·  <tspan fill="#67e8f9" font-weight="700">{count_1k} × 1K★</tspan>  ·  <tspan fill="#fafafa" font-weight="700">{total_merged} PRs</tspan>
  </text>
  <line x1="24" y1="50" x2="976" y2="50" stroke="#18181b"/>

  <!-- Left Column: Top 8 Ranked by Stars -->
  <text x="24" y="72" class="subhdr">TIER</text>
  <text x="78" y="72" class="subhdr">EXTERNAL REPOSITORY (RANKED BY STARS)</text>
  <text x="476" y="72" text-anchor="end" class="subhdr">STARS</text>
  <text x="521" y="72" text-anchor="middle" class="subhdr">MERGED</text>
  {"".join(left_rows)}
  <text x="24" y="324" class="foot">TOTAL REACH <tspan fill="#fcd34d" font-weight="700">{fmt_stars(total_star_reach)}★</tspan> ACROSS <tspan fill="#e4e4e7" font-weight="700">{repos_n}</tspan> EXTERNAL PROJECTS (EXCLUDES PERSONAL &amp; OWN-ORG)</text>

  <!-- Vertical Divider -->
  <line x1="574" y1="60" x2="574" y2="324" stroke="#18181b"/>

  <!-- Right Column: Latest Merged High-Star PRs + Mini Scorpius Ribbon -->
  <text x="596" y="72" class="subhdr">LATEST MERGED HIGH-STAR PRs</text>
  {"".join(right_rows)}

  <!-- Bottom Right Mini Scorpius Constellation Emblem -->
  <g transform="translate(596, 290)">
    <rect width="378" height="36" rx="8" fill="#101016" stroke="#27272a"/>
    <path d="M 18 22 L 42 14 L 68 18 L 96 10 L 122 24 L 146 20 L 164 12" fill="none" stroke="#fb7185" stroke-opacity="0.55" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M 18 22 L 42 14 L 68 18 L 96 10 L 122 24 L 146 20 L 164 12" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="cflow"/>
    <circle cx="18" cy="22" r="2" fill="#d8b4fe"/>
    <circle cx="68" cy="18" r="2.8" fill="#ffffff"/>
    <circle cx="122" cy="24" r="2.2" fill="#fda4af"/>
    <circle cx="164" cy="12" r="2.5" fill="#67e8f9"/>
    <text x="364" y="22" text-anchor="end" class="foot">AUTO-SYNCED EVERY 6H · <tspan fill="#fda4af">SCORPIUS ♏</tspan></text>
  </g>
</svg>
"""
    os.makedirs(os.path.dirname(OSS_SVG_PATH), exist_ok=True)
    with open(OSS_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    return {
        "total_merged": total_merged,
        "repos_n": repos_n,
        "count_100k": count_100k,
        "count_10k": count_10k,
        "count_1k": count_1k,
        "total_star_reach": total_star_reach,
    }


def generate_hero_stats_svg(oss, user_summary):
    """Zero-blur, zero-sweep high-impact 4-card stats strip."""
    if not oss or not user_summary:
        return
    cards = [
        (oss["total_merged"], "EXTERNAL PRs", f"merged in {oss['repos_n']} OSS projects", "#f43f5e", "#fda4af"),
        (oss["count_100k"], "100K★ PROJECTS", f"{oss['count_10k']} × 10k★ · {oss['count_1k']} × 1k★ OSS", "#a855f7", "#d8b4fe"),
        (user_summary["public_repos"], "REPOSITORIES", "built &amp; shipped", "#06b6d4", "#67e8f9"),
        (user_summary["stars"], "TOTAL STARS", "across your repos", "#f59e0b", "#fcd34d"),
    ]
    parts = []
    for i, (val, label, sub, c1, c2) in enumerate(cards):
        x = 8 + i * 248
        parts.append(f"""
  <g transform="translate({x},8)">
    <rect width="236" height="128" rx="14" fill="url(#card-bg)" stroke="{c1}" stroke-opacity="0.48"/>
    <ellipse cx="118" cy="56" rx="74" ry="34" fill="url(#rad{i})"/>
    <g opacity="0.55">
      <line x1="18" y1="22" x2="42" y2="16" stroke="{c2}" stroke-opacity="0.45" stroke-width="0.9"/>
      <line x1="42" y1="16" x2="54" y2="30" stroke="{c1}" stroke-opacity="0.4" stroke-width="0.9"/>
      <circle cx="18" cy="22" r="1.7" fill="{c2}"/>
      <circle cx="42" cy="16" r="1.5" fill="#ffffff"/>
      <circle cx="54" cy="30" r="1.5" fill="{c1}"/>
      <path d="M 212 14 L 213 20 L 219 21 L 213 22 L 212 28 L 211 22 L 205 21 L 211 20 Z" fill="{c2}"/>
    </g>
    <text x="118" y="66" text-anchor="middle" class="big" fill="url(#g{i})">{val}</text>
    <text x="118" y="93" text-anchor="middle" class="lbl" fill="{c2}">{label}</text>
    <text x="118" y="111" text-anchor="middle" class="sub">{sub}</text>
  </g>""")

    defs = "".join(
        f'<linearGradient id="g{i}" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="{c2}"/><stop offset="100%" stop-color="{c1}"/></linearGradient>'
        f'<radialGradient id="rad{i}" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="{c1}" stop-opacity="0.20"/><stop offset="100%" stop-color="#050508" stop-opacity="0"/></radialGradient>'
        for i, (_, _, _, c1, c2) in enumerate(cards)
    )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 144" width="1000" height="144">
  <defs>
    {defs}
    <linearGradient id="card-bg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0d0d12"/><stop offset="100%" stop-color="#050508"/></linearGradient>
    <style>
      .big {{ font-family:'Inter',-apple-system,'SF Pro Display',sans-serif; font-size:48px; font-weight:800; letter-spacing:-1px; }}
      .lbl {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11.5px; letter-spacing:2.4px; font-weight:700; }}
      .sub {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; fill:#71717a; letter-spacing:0.6px; }}
    </style>
  </defs>
  {"".join(parts)}
</svg>
"""
    with open(HERO_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def generate_trophy_constellation_svg(oss):
    """Dynamic zero-animation constellation achievement strip synced to live OSS metrics."""
    merged = oss["total_merged"] if oss else 154
    c100k = oss["count_100k"] if oss else 5
    c10k = oss["count_10k"] if oss else 8
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 134" width="1000" height="134">
  <defs>
    <linearGradient id="tr-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d0d13"/><stop offset="100%" stop-color="#050508"/>
    </linearGradient>
    <style>
      .t-rank {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; font-weight:700; letter-spacing:1.3px; }}
      .t-title {{ font-family:'Inter',-apple-system,sans-serif; font-size:13px; font-weight:700; fill:#fafafa; }}
      .t-sub {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; fill:#a1a1aa; }}
    </style>
  </defs>

  <g transform="translate(4, 6)">
    <rect width="190" height="120" rx="14" fill="url(#tr-bg)" stroke="#f43f5e" stroke-opacity="0.52" stroke-width="1.2"/>
    <polygon points="95,16 116,28 116,52 95,64 74,52 74,28" fill="#4c0519" stroke="#fb7185" stroke-width="1.4"/>
    <path d="M 95 28 L 97 38 L 107 40 L 97 42 L 95 52 L 93 42 L 83 40 L 93 38 Z" fill="#ffffff"/>
    <text x="95" y="83" text-anchor="middle" class="t-rank" fill="#fda4af">S+ · CONSTELLATION</text>
    <text x="95" y="99" text-anchor="middle" class="t-title">OSS Hunter</text>
    <text x="95" y="113" text-anchor="middle" class="t-sub">{merged}+ Merged PRs</text>
  </g>

  <g transform="translate(204, 6)">
    <rect width="190" height="120" rx="14" fill="url(#tr-bg)" stroke="#a855f7" stroke-opacity="0.52" stroke-width="1.2"/>
    <polygon points="95,16 116,28 116,52 95,64 74,52 74,28" fill="#2e1065" stroke="#d8b4fe" stroke-width="1.4"/>
    <circle cx="95" cy="40" r="10" fill="none" stroke="#d8b4fe" stroke-width="1.2" stroke-dasharray="2 3"/>
    <circle cx="95" cy="40" r="4" fill="#ffffff"/>
    <text x="95" y="83" text-anchor="middle" class="t-rank" fill="#d8b4fe">S · STARLIGHT</text>
    <text x="95" y="99" text-anchor="middle" class="t-title">100K★ Hall of Fame</text>
    <text x="95" y="113" text-anchor="middle" class="t-sub">{c100k} × 100k★ · {c10k} × 10k★</text>
  </g>

  <g transform="translate(404, 6)">
    <rect width="190" height="120" rx="14" fill="url(#tr-bg)" stroke="#06b6d4" stroke-opacity="0.52" stroke-width="1.2"/>
    <polygon points="95,16 116,28 116,52 95,64 74,52 74,28" fill="#083344" stroke="#67e8f9" stroke-width="1.4"/>
    <path d="M 95 27 L 106 33 L 106 44 C 106 50 95 54 95 54 C 95 54 84 50 84 44 L 84 33 Z" fill="none" stroke="#67e8f9" stroke-width="1.6"/>
    <circle cx="95" cy="40" r="3" fill="#ffffff"/>
    <text x="95" y="83" text-anchor="middle" class="t-rank" fill="#67e8f9">A+ · RING 0</text>
    <text x="95" y="99" text-anchor="middle" class="t-title">Kernel Guardian</text>
    <text x="95" y="113" text-anchor="middle" class="t-sub">eBPF · Linux 6.x</text>
  </g>

  <g transform="translate(604, 6)">
    <rect width="190" height="120" rx="14" fill="url(#tr-bg)" stroke="#10b981" stroke-opacity="0.52" stroke-width="1.2"/>
    <polygon points="95,16 116,28 116,52 95,64 74,52 74,28" fill="#022c22" stroke="#6ee7b7" stroke-width="1.4"/>
    <ellipse cx="95" cy="40" rx="12" ry="6" fill="none" stroke="#6ee7b7" stroke-width="1.3" transform="rotate(-20 95 40)"/>
    <ellipse cx="95" cy="40" rx="12" ry="6" fill="none" stroke="#6ee7b7" stroke-width="1.3" transform="rotate(20 95 40)"/>
    <circle cx="95" cy="40" r="3" fill="#ffffff"/>
    <text x="95" y="83" text-anchor="middle" class="t-rank" fill="#6ee7b7">A+ · NEURAL</text>
    <text x="95" y="99" text-anchor="middle" class="t-title">AI Agent Builder</text>
    <text x="95" y="113" text-anchor="middle" class="t-sub">Multimodal · MCP</text>
  </g>

  <g transform="translate(804, 6)">
    <rect width="190" height="120" rx="14" fill="url(#tr-bg)" stroke="#f59e0b" stroke-opacity="0.52" stroke-width="1.2"/>
    <polygon points="95,16 116,28 116,52 95,64 74,52 74,28" fill="#451a03" stroke="#fcd34d" stroke-width="1.4"/>
    <circle cx="95" cy="40" r="9" fill="none" stroke="#fcd34d" stroke-width="1.4"/>
    <line x1="95" y1="27" x2="95" y2="53" stroke="#fcd34d" stroke-width="1.1"/>
    <line x1="82" y1="40" x2="108" y2="40" stroke="#fcd34d" stroke-width="1.1"/>
    <circle cx="95" cy="40" r="2.8" fill="#ffffff"/>
    <text x="95" y="83" text-anchor="middle" class="t-rank" fill="#fcd34d">A · OFFENSIVE</text>
    <text x="95" y="99" text-anchor="middle" class="t-title">CTF &amp; SRC Player</text>
    <text x="95" y="113" text-anchor="middle" class="t-sub">RealWorld · BugHunt</text>
  </g>
</svg>
"""
    with open(TROPHY_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def generate_github_telemetry_svg():
    query = """
    {
      user(login: "%s") {
        followers { totalCount }
        pullRequests { totalCount }
        issues { totalCount }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
          }
        }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          totalCount
          nodes {
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
      }
    }
    """ % USERNAME
    try:
        res = github_graphql(query)
        if not res or "data" not in res:
            return
        u = res["data"]["user"]
        total_contribs = u["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        total_commits = (
            u["contributionsCollection"]["totalCommitContributions"]
            + u["contributionsCollection"]["restrictedContributionsCount"]
        )
        total_prs = u["pullRequests"]["totalCount"]
        total_issues = u["issues"]["totalCount"]
        owned_repos = u["repositories"]["totalCount"]
        total_stars = sum(n["stargazerCount"] for n in u["repositories"]["nodes"])

        lang_sizes = {}
        lang_colors = {}
        for node in u["repositories"]["nodes"]:
            for edge in node["languages"]["edges"]:
                lname = edge["node"]["name"]
                lang_sizes[lname] = lang_sizes.get(lname, 0) + edge["size"]
                if edge["node"].get("color"):
                    lang_colors[lname] = edge["node"]["color"]
    except Exception:
        return

    sorted_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)[:6]
    total_bytes = sum(sz for _, sz in sorted_langs) or 1

    score = min(1.0, (total_contribs / 500.0) * 0.55 + (total_stars / 80.0) * 0.25 + (total_prs / 60.0) * 0.20)
    if score >= 0.85:
        grade = "A+"
    elif score >= 0.70:
        grade = "A"
    elif score >= 0.55:
        grade = "A-"
    elif score >= 0.40:
        grade = "B+"
    else:
        grade = "B"

    circ = 2 * 3.14159 * 42
    dash_filled = round(circ * max(0.25, score), 1)
    dash_gap = round(circ - dash_filled, 1)

    bar_x = 536.0
    bar_w = 428.0
    bar_segments = []
    cur_x = bar_x
    for lname, sz in sorted_langs:
        seg_w = round(bar_w * (sz / total_bytes), 2)
        col = lang_colors.get(lname, "#fb7185")
        bar_segments.append(f'<rect x="{cur_x:.2f}" y="76" width="{seg_w:.2f}" height="10" fill="{col}"/>')
        cur_x += seg_w

    lang_rows = []
    for idx, (lname, sz) in enumerate(sorted_langs):
        pct = sz * 100.0 / total_bytes
        col = lang_colors.get(lname, "#fb7185")
        col_idx = idx % 2
        row_idx = idx // 2
        lx = 536 + col_idx * 222
        ly = 116 + row_idx * 36
        mini_w = max(8.0, round(180.0 * (pct / 100.0), 1))
        lang_rows.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4" fill="{col}"/>'
            f'<text x="{lx + 16}" y="{ly}" class="lang-name">{_h.escape(lname)}</text>'
            f'<text x="{lx + 190}" y="{ly}" text-anchor="end" class="lang-pct">{pct:.1f}%</text>'
            f'<rect x="{lx + 16}" y="{ly + 7}" width="174" height="3" rx="1.5" fill="#18181b"/>'
            f'<rect x="{lx + 16}" y="{ly + 7}" width="{mini_w}" height="3" rx="1.5" fill="{col}" fill-opacity="0.85"/>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 226" width="1000" height="226">
  <defs>
    <linearGradient id="tel-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090b"/><stop offset="100%" stop-color="#050508"/>
    </linearGradient>
    <clipPath id="lang-bar-clip">
      <rect x="536" y="76" width="428" height="10" rx="5"/>
    </clipPath>
    <style>
      .sec-hdr {{ font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace; font-size:11px; letter-spacing:2px; fill:#fb7185; font-weight:600; }}
      .m-label {{ font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif; font-size:12.5px; fill:#a1a1aa; }}
      .m-val {{ font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace; font-size:13px; fill:#fafafa; font-weight:700; }}
      .grade-txt {{ font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif; font-size:26px; fill:#fafafa; font-weight:700; }}
      .grade-sub {{ font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace; font-size:8.5px; letter-spacing:1.5px; fill:#fda4af; }}
      .lang-name {{ font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif; font-size:12px; fill:#e4e4e7; font-weight:500; }}
      .lang-pct {{ font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace; font-size:11px; fill:#a1a1aa; }}
      .ring-orbit {{ transform-origin: 416px 128px; animation: ringSpin 24s linear infinite; }}
      @keyframes ringSpin {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="490" height="225" rx="12" fill="url(#tel-bg)" stroke="#27272a" stroke-width="1"/>
  <circle cx="24" cy="30" r="3.2" fill="#f43f5e"/>
  <text x="36" y="34" class="sec-hdr">GITHUB LIVE TELEMETRY</text>
  <line x1="20" y1="48" x2="470" y2="48" stroke="#18181b" stroke-width="1"/>

  <g transform="translate(26, 78)">
    <text x="0" y="0" class="m-label">Stars · Original Repos</text>
    <text x="278" y="0" text-anchor="end" class="m-val">{total_stars}</text>
    <text x="0" y="28" class="m-label">Yearly Contributions</text>
    <text x="278" y="28" text-anchor="end" class="m-val">{total_contribs}</text>
    <text x="0" y="56" class="m-label">Total Commits (1Y)</text>
    <text x="278" y="56" text-anchor="end" class="m-val">{total_commits}</text>
    <text x="0" y="84" class="m-label">Pull Requests</text>
    <text x="278" y="84" text-anchor="end" class="m-val">{total_prs}</text>
    <text x="0" y="112" class="m-label">Issues · Original Repos</text>
    <text x="278" y="112" text-anchor="end" class="m-val">{total_issues} · {owned_repos}</text>
  </g>

  <g class="ring-orbit">
    <circle cx="416" cy="128" r="54" fill="none" stroke="#a855f7" stroke-opacity="0.26" stroke-width="1" stroke-dasharray="3 7"/>
    <circle cx="416" cy="74" r="2.6" fill="#fda4af"/>
    <circle cx="470" cy="128" r="2.2" fill="#67e8f9"/>
  </g>
  <circle cx="416" cy="128" r="42" fill="none" stroke="#27272a" stroke-width="6"/>
  <circle cx="416" cy="128" r="42" fill="none" stroke="#fb7185" stroke-width="5.5" stroke-linecap="round"
          stroke-dasharray="{dash_filled} {dash_gap}" transform="rotate(-90 416 128)"/>
  <text x="416" y="133" text-anchor="middle" class="grade-txt">{grade}</text>
  <text x="416" y="150" text-anchor="middle" class="grade-sub">LIVE · ♏</text>

  <rect x="509.5" y="0.5" width="490" height="225" rx="12" fill="url(#tel-bg)" stroke="#27272a" stroke-width="1"/>
  <circle cx="536" cy="30" r="3.2" fill="#a855f7"/>
  <text x="548" y="34" class="sec-hdr">MOST USED LANGUAGES</text>
  <line x1="528" y1="48" x2="978" y2="48" stroke="#18181b" stroke-width="1"/>

  <g clip-path="url(#lang-bar-clip)">
    {"".join(bar_segments)}
  </g>
  {"".join(lang_rows)}
</svg>
"""
    os.makedirs(os.path.dirname(TELEMETRY_SVG_PATH), exist_ok=True)
    with open(TELEMETRY_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


FEATURED = ["KubeVigil", "Sentio-AI", "Argus", "hunter-skill"]
LANG_COLORS = {
    "Go": "#00ADD8", "Python": "#3572A5", "TypeScript": "#3178c6", "Vue": "#41b883",
    "PHP": "#4F5D95", "JavaScript": "#f1e05a", "HTML": "#e34c26", "C": "#9ca3af",
    "Rust": "#dea584", "Shell": "#89e051",
}


def _wrap_text(text, max_units=56, max_lines=2):
    lines, cur, units = [], "", 0
    for ch in text:
        w = 2 if ord(ch) > 0x2E80 else 1
        if units + w > max_units:
            lines.append(cur)
            cur, units = "", 0
            if len(lines) == max_lines:
                break
        cur += ch
        units += w
    if len(lines) < max_lines and cur:
        lines.append(cur)
    elif len(lines) == max_lines and cur is not None:
        lines[-1] = lines[-1].rstrip()[:-1] + "…"
    return lines[:max_lines]


def _card_constellation(name, col):
    """Lightweight cosmic constellation on right side of each card (only 2 GPU animations total)."""
    if name == "KubeVigil":
        return f"""
  <g transform="translate(366, 84)">
    <circle r="52" fill="url(#neb)"/>
    <circle r="44" fill="none" stroke="{col}" stroke-opacity="0.24" stroke-width="1" stroke-dasharray="3 5" class="spin-cw"/>
    <polygon points="0,-34 29,-17 29,17 0,34 -29,17 -29,-17" fill="none" stroke="{col}" stroke-opacity="0.65" stroke-width="1.2"/>
    <polygon points="0,-34 29,-17 29,17 0,34 -29,17 -29,-17" fill="none" stroke="#ffffff" stroke-width="1.8" class="const-flow"/>
    <circle cx="0" cy="-34" r="2.5" fill="#ffffff"/>
    <circle cx="29" cy="-17" r="2.2" fill="#67e8f9"/>
    <circle cx="29" cy="17" r="2.5" fill="#fda4af"/>
    <circle cx="0" cy="34" r="2.2" fill="#ffffff"/>
    <circle cx="-29" cy="17" r="2.4" fill="#67e8f9"/>
    <circle cx="-29" cy="-17" r="2.2" fill="#fda4af"/>
    <circle r="13" fill="url(#core)"/>
    <path d="M 0 -10 L 1.2 -1.2 L 10 0 L 1.2 1.2 L 0 10 L -1.2 1.2 L -10 0 L -1.2 -1.2 Z" fill="#ffffff" fill-opacity="0.9"/>
    <circle r="3" fill="#ffffff"/>
  </g>"""
    if name == "Sentio-AI":
        return f"""
  <g transform="translate(366, 84)">
    <circle r="52" fill="url(#neb)"/>
    <circle r="46" fill="none" stroke="{col}" stroke-opacity="0.24" stroke-width="1" stroke-dasharray="4 6" class="spin-cw"/>
    <ellipse rx="42" ry="18" fill="none" stroke="{col}" stroke-opacity="0.5" stroke-width="1.2" transform="rotate(-18)"/>
    <ellipse rx="42" ry="18" fill="none" stroke="#f43f5e" stroke-opacity="0.4" stroke-width="1.1" transform="rotate(18)"/>
    <path d="M -38 0 Q -18 -26 0 -16 T 38 0 Q 18 26 0 16 T -38 0" fill="none" stroke="#ffffff" stroke-width="1.6" class="const-flow"/>
    <circle cx="-38" cy="0" r="2.5" fill="#a7f3d0"/>
    <circle cx="38" cy="0" r="2.5" fill="#fda4af"/>
    <circle cx="0" cy="-22" r="2.2" fill="#ffffff"/>
    <circle cx="0" cy="22" r="2.2" fill="#67e8f9"/>
    <circle r="13" fill="url(#core)"/>
    <path d="M 0 -11 L 1.3 -1.3 L 11 0 L 1.3 1.3 L 0 11 L -1.3 1.3 L -11 0 L -1.3 -1.3 Z" fill="#ffffff" fill-opacity="0.92"/>
    <circle r="3.2" fill="#ffffff"/>
  </g>"""
    if name == "Argus":
        return f"""
  <g transform="translate(366, 84)">
    <circle r="52" fill="url(#neb)"/>
    <circle r="45" fill="none" stroke="{col}" stroke-opacity="0.26" stroke-width="1" stroke-dasharray="2 5" class="spin-cw"/>
    <path d="M -36 -18 L 0 -32 L 36 -10 L 20 30 L -24 26 Z" fill="none" stroke="{col}" stroke-opacity="0.6" stroke-width="1.2"/>
    <path d="M -36 -18 L 0 -32 L 36 -10 L 20 30 L -24 26 Z" fill="none" stroke="#ffffff" stroke-width="1.7" class="const-flow"/>
    <circle cx="-36" cy="-18" r="2.4" fill="#67e8f9"/>
    <circle cx="0" cy="-32" r="2.8" fill="#ffffff"/>
    <circle cx="36" cy="-10" r="2.4" fill="#d8b4fe"/>
    <circle cx="20" cy="30" r="2.3" fill="#fda4af"/>
    <circle cx="-24" cy="26" r="2.4" fill="#ffffff"/>
    <circle r="13" fill="url(#core)"/>
    <path d="M 0 -10 L 1.2 -1.2 L 10 0 L 1.2 1.2 L 0 10 L -1.2 1.2 L -10 0 L -1.2 -1.2 Z" fill="#ffffff" fill-opacity="0.9"/>
    <circle r="3" fill="#ffffff"/>
  </g>"""
    return f"""
  <g transform="translate(366, 84)">
    <circle r="52" fill="url(#neb)"/>
    <circle r="44" fill="none" stroke="#f43f5e" stroke-opacity="0.24" stroke-width="1" stroke-dasharray="3 5" class="spin-cw"/>
    <path d="M -36 -24 L -14 -14 L 0 -4 L 10 18 L 28 24 L 38 6 L 26 -6" fill="none" stroke="#fda4af" stroke-opacity="0.72" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M -36 -24 L -14 -14 L 0 -4 L 10 18 L 28 24 L 38 6 L 26 -6" fill="none" stroke="#ffffff" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" class="const-flow"/>
    <circle cx="-36" cy="-24" r="2.5" fill="#ffffff"/>
    <circle cx="-14" cy="-14" r="2.2" fill="#d8b4fe"/>
    <circle cx="10" cy="18" r="2.4" fill="#fda4af"/>
    <circle cx="28" cy="24" r="2.5" fill="#ffffff"/>
    <circle cx="38" cy="6" r="2.3" fill="#fb7185"/>
    <circle cx="26" cy="-6" r="2.7" fill="#ffffff"/>
    <circle cx="0" cy="-4" r="13" fill="url(#core)"/>
    <path d="M 0 -14 L 1.2 -5.2 L 10 -4 L 1.2 -2.8 L 0 6 L -1.2 -2.8 L -10 -4 L -1.2 -5.2 Z" fill="#ffffff" fill-opacity="0.9"/>
    <circle cx="0" cy="-4" r="3.2" fill="#ffffff"/>
  </g>"""


def generate_project_cards():
    for name in FEATURED:
        try:
            r = github_get(f"repos/{USERNAME}/{name}")
        except Exception:
            continue
        desc = (r.get("description") or "No description yet.").strip().replace("\n", " ")
        lines = _wrap_text(desc, max_units=36, max_lines=3)
        lang = r.get("language") or "Code"
        col = LANG_COLORS.get(lang, "#fb7185")
        stars, forks = r.get("stargazers_count", 0), r.get("forks_count", 0)
        desc_svg = "".join(
            f'<text x="22" y="{66 + i * 20}" class="d">{_h.escape(l)}</text>' for i, l in enumerate(lines)
        )
        constellation = _card_constellation(name, col)
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 160" width="440" height="160">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0d0d12"/><stop offset="100%" stop-color="#050508"/></linearGradient>
    <linearGradient id="bar" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="440" y2="0"><stop offset="0%" stop-color="{col}"/><stop offset="100%" stop-color="#f43f5e"/></linearGradient>
    <radialGradient id="neb" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="{col}" stop-opacity="0.22"/><stop offset="60%" stop-color="#f43f5e" stop-opacity="0.06"/><stop offset="100%" stop-color="#050508" stop-opacity="0"/></radialGradient>
    <radialGradient id="core" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#ffffff" stop-opacity="1"/><stop offset="35%" stop-color="{col}" stop-opacity="0.7"/><stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/></radialGradient>
    <clipPath id="c"><rect width="440" height="160" rx="14"/></clipPath>
    <style>
      .n {{ font-family:'Inter',-apple-system,sans-serif; font-size:18px; font-weight:700; fill:#fafafa; }}
      .d {{ font-family:'Inter',-apple-system,'PingFang SC','Microsoft YaHei',sans-serif; font-size:12.5px; fill:#a1a1aa; }}
      .m {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; fill:#d4d4d8; }}
      .spin-cw {{ animation: scw 28s linear infinite; }}
      @keyframes scw {{ from {{ transform:rotate(0deg); }} to {{ transform:rotate(360deg); }} }}
      .const-flow {{ stroke-dasharray: 28 220; stroke-dashoffset: 248; animation: cflow 4.8s ease-in-out infinite; }}
      @keyframes cflow {{ 0% {{ stroke-dashoffset:248; opacity:0; }} 15% {{ opacity:.95; }} 85% {{ opacity:.9; }} 100% {{ stroke-dashoffset:-28; opacity:0; }} }}
    </style>
  </defs>
  <g clip-path="url(#c)">
    <rect width="440" height="160" fill="url(#bg)"/>
    <rect width="440" height="3.5" fill="url(#bar)"/>
    {constellation}
  </g>
  <rect x="0.75" y="0.75" width="438.5" height="158.5" rx="13.5" fill="none" stroke="{col}" stroke-opacity="0.52" stroke-width="1.3"/>
  <text x="22" y="40" class="n">{_h.escape(name)}</text>
  {desc_svg}
  <circle cx="28" cy="138" r="4.6" fill="{col}"/>
  <text x="40" y="142" class="m">{_h.escape(lang)}</text>
  <text x="132" y="142" class="m" fill="#fbbf24" style="fill:#fbbf24">★ {stars}</text>
  <text x="190" y="142" class="m">⑂ {forks}</text>
</svg>
"""
        with open(f"assets/card-{name}.svg", "w", encoding="utf-8") as f:
            f.write(svg)


def generate_3d_constellation_svg():
    """Lightweight dark-neon 3D isometric contribution terrain: unified base grid + active crystal pillars only + Scorpius dome."""
    query = """
    {
      user(login: "%s") {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                weekday
              }
            }
          }
        }
      }
    }
    """ % USERNAME
    try:
        res = github_graphql(query)
        if not res or "data" not in res:
            return
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        total = cal["totalContributions"]
        weeks = cal["weeks"][-52:]
    except Exception:
        return
    if not weeks:
        return

    all_days = [d for w in weeks for d in w["contributionDays"]]
    max_c = max((d["contributionCount"] for d in all_days), default=1) or 1
    active_days = sum(1 for d in all_days if d["contributionCount"] > 0)
    peak_day = max(all_days, key=lambda d: d["contributionCount"])
    peak_val = peak_day["contributionCount"]
    peak_date = peak_day["date"][5:].replace("-", ".")

    dx_w, dy_w = 14.0, 4.35
    dx_d, dy_d = -13.5, 6.2
    origin_x, origin_y = 148.0, 128.0
    tw, th = 6.4, 3.0

    def iso(w_idx, d_idx, h=0.0):
        x = origin_x + w_idx * dx_w + d_idx * dx_d
        y = origin_y + w_idx * dy_w + d_idx * dy_d - h
        return round(x, 1), round(y, 1)

    # Single lightweight isometric base platform instead of 300+ empty day polygons
    nw = iso(-0.5, -0.5, 0.0)
    ne = iso(len(weeks) - 0.5, -0.5, 0.0)
    se = iso(len(weeks) - 0.5, 6.5, 0.0)
    sw = iso(-0.5, 6.5, 0.0)
    base_grid = [
        f'<polygon points="{nw[0]},{nw[1]} {ne[0]},{ne[1]} {se[0]},{se[1]} {sw[0]},{sw[1]}" fill="#0d0d14" stroke="#222230" stroke-width="1"/>'
    ]
    for d in range(1, 7):
        a, b = iso(-0.5, d - 0.5, 0.0), iso(len(weeks) - 0.5, d - 0.5, 0.0)
        base_grid.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#191924" stroke-width="0.6"/>')
    for w in range(4, len(weeks), 4):
        a, b = iso(w - 0.5, -0.5, 0.0), iso(w - 0.5, 6.5, 0.0)
        base_grid.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#191924" stroke-width="0.6"/>')

    def pillar_colors(c):
        if c <= 4:
            return ("#8b5cf6", "#5b21b6", "#3b0764")
        if c <= 15:
            return ("#f43f5e", "#be123c", "#881337")
        if c <= 40:
            return ("#fb7185", "#e11d48", "#9f1239")
        return ("#ffe4e6", "#fb7185", "#be123c")

    pillars_svg = []
    peak_points = []
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            c = day["contributionCount"]
            if c <= 0:
                continue
            di = day["weekday"]
            h = 7.0 + (math.log1p(c) / math.log1p(max_c)) * 86.0
            top_c, left_c, right_c = pillar_colors(c)
            cx, cy = iso(wi, di, h)
            bx, by = iso(wi, di, 0.0)

            p_n = (cx, round(cy - th, 1))
            p_e = (round(cx + tw, 1), cy)
            p_s = (cx, round(cy + th, 1))
            p_w = (round(cx - tw, 1), cy)
            b_e = (round(bx + tw, 1), by)
            b_s = (bx, round(by + th, 1))
            b_w = (round(bx - tw, 1), by)

            pillars_svg.append(
                f'<polygon points="{p_w[0]},{p_w[1]} {p_s[0]},{p_s[1]} {b_s[0]},{b_s[1]} {b_w[0]},{b_w[1]}" fill="{left_c}"/>'
                f'<polygon points="{p_s[0]},{p_s[1]} {p_e[0]},{p_e[1]} {b_e[0]},{b_e[1]} {b_s[0]},{b_s[1]}" fill="{right_c}"/>'
                f'<polygon points="{p_n[0]},{p_n[1]} {p_e[0]},{p_e[1]} {p_s[0]},{p_s[1]} {p_w[0]},{p_w[1]}" fill="{top_c}"/>'
            )
            if c >= max(5, int(max_c * 0.08)):
                peak_points.append((wi, di, cx, cy, c))

    peak_points.sort(key=lambda t: t[0])
    const_stars = []
    for pt in peak_points:
        if not const_stars or (pt[0] - const_stars[-1][0] >= 3):
            const_stars.append(pt)
        elif pt[4] > const_stars[-1][4]:
            const_stars[-1] = pt
    if len(const_stars) > 8:
        const_stars = sorted(sorted(const_stars, key=lambda t: t[4], reverse=True)[:8], key=lambda t: t[0])

    const_path_svg = ""
    const_nodes_svg = []
    if len(const_stars) >= 2:
        d_str = "M " + " L ".join(f"{pt[2]} {round(pt[3] - 4, 1)}" for pt in const_stars)
        const_path_svg = f'<path d="{d_str}" fill="none" stroke="#fb7185" stroke-opacity="0.82" stroke-width="1.8" stroke-dasharray="4 4"/>'
    for _wi, _di, sx, sy, sc in const_stars:
        star_y = round(sy - 4, 1)
        if sc == peak_val:
            const_nodes_svg.append(
                f'<line x1="{sx}" y1="92" x2="{sx}" y2="{star_y}" stroke="url(#beam-down)" stroke-width="1.4" stroke-dasharray="3 4"/>'
                f'<circle cx="{sx}" cy="{star_y}" r="16" fill="url(#c3d-core)"/>'
                f'<path d="M {sx} {star_y - 12} L {sx + 1.5} {star_y - 1.5} L {sx + 12} {star_y} L {sx + 1.5} {star_y + 1.5} L {sx} {star_y + 12} L {sx - 1.5} {star_y + 1.5} L {sx - 12} {star_y} L {sx - 1.5} {star_y - 1.5} Z" fill="#ffffff"/>'
                f'<text x="{sx}" y="{star_y - 16}" text-anchor="middle" class="pk-lbl">★ {sc} ({peak_date})</text>'
            )
        else:
            const_nodes_svg.append(
                f'<circle cx="{sx}" cy="{star_y}" r="8" fill="url(#c3d-core)"/>'
                f'<circle cx="{sx}" cy="{star_y}" r="2.8" fill="#ffffff"/>'
            )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 440" width="1000" height="440">
  <defs>
    <linearGradient id="c3d-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090d"/><stop offset="55%" stop-color="#0d0611"/><stop offset="100%" stop-color="#040407"/>
    </linearGradient>
    <radialGradient id="c3d-neb1" cx="68%" cy="34%" r="52%">
      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.24"/><stop offset="50%" stop-color="#9f1239" stop-opacity="0.08"/><stop offset="100%" stop-color="#040407" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="c3d-neb2" cx="28%" cy="28%" r="44%">
      <stop offset="0%" stop-color="#a855f7" stop-opacity="0.16"/><stop offset="100%" stop-color="#040407" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="c3d-core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="1"/><stop offset="34%" stop-color="#fda4af" stop-opacity="0.88"/><stop offset="68%" stop-color="#f43f5e" stop-opacity="0.3"/><stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sky-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#c4b5fd" stop-opacity="0.75"/>
      <stop offset="45%" stop-color="#fb7185" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#fda4af" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="beam-down" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fda4af" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="#f43f5e" stop-opacity="0.05"/>
    </linearGradient>
    <clipPath id="c3d-clip"><rect width="1000" height="440" rx="14"/></clipPath>
    <style>
      .hdr {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; letter-spacing:2.2px; fill:#fb7185; font-weight:700; }}
      .stat {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#a1a1aa; }}
      .s-hi {{ fill:#fafafa; font-weight:700; }}
      .s-pk {{ fill:#fda4af; font-weight:700; }}
      .pk-lbl {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#ffe4e6; font-weight:700; }}
      .sky-lbl {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; letter-spacing:1.8px; fill:#fda4af; font-weight:700; }}
      .sky-sub {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:8.5px; letter-spacing:1.4px; fill:#a1a1aa; }}
      .leg {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; fill:#71717a; letter-spacing:1px; }}
      .sky-flow {{ stroke-dasharray: 64 560; stroke-dashoffset: 624; animation: sf 4.8s ease-in-out infinite; }}
      @keyframes sf {{ 0% {{ stroke-dashoffset:624; opacity:0; }} 12% {{ opacity:1; }} 85% {{ opacity:1; }} 100% {{ stroke-dashoffset:-64; opacity:0; }} }}
    </style>
  </defs>

  <g clip-path="url(#c3d-clip)">
    <rect width="1000" height="440" fill="url(#c3d-bg)"/>
    <rect width="1000" height="440" fill="url(#c3d-neb1)"/>
    <rect width="1000" height="440" fill="url(#c3d-neb2)"/>

    <g>
      <ellipse cx="500" cy="460" rx="520" ry="370" fill="none" stroke="#a855f7" stroke-opacity="0.14" stroke-width="1" stroke-dasharray="4 8"/>
      <ellipse cx="500" cy="460" rx="380" ry="285" fill="none" stroke="#f43f5e" stroke-opacity="0.14" stroke-width="1" stroke-dasharray="3 7"/>

      <g opacity="0.78">
        <path d="M 104 132 L 154 88 L 218 112 L 182 162 Z" fill="none" stroke="#a855f7" stroke-opacity="0.7" stroke-width="1.3"/>
        <line x1="182" y1="162" x2="210" y2="202" stroke="#a855f7" stroke-opacity="0.55" stroke-width="1.1"/>
        <line x1="104" y1="132" x2="86" y2="178" stroke="#a855f7" stroke-opacity="0.55" stroke-width="1.1"/>
        <circle cx="104" cy="132" r="2.6" fill="#d8b4fe"/>
        <circle cx="154" cy="88" r="3.2" fill="#ffffff"/>
        <circle cx="218" cy="112" r="2.6" fill="#c4b5fd"/>
        <circle cx="182" cy="162" r="2.5" fill="#ffffff"/>
        <text x="154" y="76" text-anchor="middle" class="sky-sub">LIBRA · ♎</text>
      </g>

      <g opacity="0.78">
        <path d="M 862 124 L 896 96 L 938 112 L 948 154 L 892 162 Z" fill="none" stroke="#06b6d4" stroke-opacity="0.7" stroke-width="1.3"/>
        <line x1="896" y1="96" x2="914" y2="74" stroke="#67e8f9" stroke-opacity="0.6" stroke-width="1.1"/>
        <circle cx="862" cy="124" r="2.5" fill="#67e8f9"/>
        <circle cx="896" cy="96" r="3.0" fill="#ffffff"/>
        <circle cx="938" cy="112" r="2.5" fill="#67e8f9"/>
        <circle cx="948" cy="154" r="2.5" fill="#ffffff"/>
        <circle cx="892" cy="162" r="2.5" fill="#67e8f9"/>
        <text x="914" y="65" text-anchor="middle" class="sky-sub">SAGITTARIUS · ♐</text>
      </g>
    </g>

    <circle cx="28" cy="30" r="3.5" fill="#f43f5e"/>
    <text x="40" y="34" class="hdr">3D SCORPIUS CONSTELLATION TERRAIN · 52 WEEKS</text>
    <text x="972" y="34" text-anchor="end" class="stat">
      TOTAL <tspan class="s-hi">{total}</tspan>  ·  ACTIVE DAYS <tspan class="s-hi">{active_days}</tspan>  ·  PEAK <tspan class="s-pk">{peak_val}</tspan> ({peak_date})
    </text>
    <line x1="24" y1="48" x2="976" y2="48" stroke="#18181b"/>

    <!-- Luminous Scorpius Sky Constellation -->
    <g>
      <circle cx="542" cy="126" r="46" fill="none" stroke="#f43f5e" stroke-opacity="0.32" stroke-width="1.2" stroke-dasharray="4 6"/>
      <circle cx="542" cy="126" r="68" fill="none" stroke="#a855f7" stroke-opacity="0.20" stroke-width="1" stroke-dasharray="3 8"/>
      <path d="M 412 88 L 434 118 L 452 152" fill="none" stroke="url(#sky-line)" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M 412 88 L 434 118 L 494 120 L 542 126 L 584 148 L 626 178 L 678 196 L 736 196 L 788 176 L 818 142 L 798 112 L 774 106"
            fill="none" stroke="url(#sky-line)" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M 412 88 L 434 118 L 494 120 L 542 126 L 584 148 L 626 178 L 678 196 L 736 196 L 788 176 L 818 142 L 798 112 L 774 106"
            fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" class="sky-flow"/>

      <circle cx="412" cy="88" r="3.4" fill="#ffffff"/>
      <circle cx="434" cy="118" r="3.8" fill="#fecdd3"/>
      <circle cx="452" cy="152" r="2.8" fill="#e4e4e7"/>
      <circle cx="494" cy="120" r="2.8" fill="#e4e4e7"/>
      <circle cx="542" cy="126" r="26" fill="url(#c3d-core)"/>
      <path d="M 542 104 L 544.2 123.8 L 564 126 L 544.2 128.2 L 542 148 L 539.8 128.2 L 520 126 L 539.8 123.8 Z" fill="#ffffff"/>
      <circle cx="542" cy="126" r="4.8" fill="#ffffff"/>
      <circle cx="584" cy="148" r="2.8" fill="#fda4af"/>
      <circle cx="626" cy="178" r="3.4" fill="#fecdd3"/>
      <circle cx="678" cy="196" r="3.0" fill="#fda4af"/>
      <circle cx="736" cy="196" r="3.2" fill="#ffffff"/>
      <circle cx="788" cy="176" r="3.5" fill="#fecdd3"/>
      <circle cx="818" cy="142" r="3.0" fill="#fda4af"/>
      <circle cx="798" cy="112" r="2.8" fill="#e4e4e7"/>
      <circle cx="774" cy="106" r="13" fill="url(#c3d-core)"/>
      <path d="M 774 96 L 775.4 104.6 L 784 106 L 775.4 107.4 L 774 116 L 772.6 107.4 L 764 106 L 772.6 104.6 Z" fill="#ffffff"/>
      <circle cx="774" cy="106" r="3.6" fill="#ffffff"/>
      <text x="562" y="102" class="sky-lbl">ANTARES · α SCORPII</text>
      <text x="794" y="96" class="sky-sub">SHAULA · λ</text>
      <text x="412" y="74" class="sky-sub">GRAFFIAS · β</text>
    </g>

    <!-- 3D Isometric Crystal Contribution Terrain -->
    <g transform="translate(0, 28)">
      {"".join(base_grid)}
      {"".join(pillars_svg)}
      {const_path_svg}
      {"".join(const_nodes_svg)}
    </g>

    <g transform="translate(28, 420)">
      <text x="0" y="0" class="leg">INTENSITY:</text>
      <rect x="74" y="-8" width="12" height="8" rx="2" fill="#12121a" stroke="#27272a"/>
      <rect x="92" y="-8" width="12" height="8" rx="2" fill="#8b5cf6"/>
      <rect x="110" y="-8" width="12" height="8" rx="2" fill="#f43f5e"/>
      <rect x="128" y="-8" width="12" height="8" rx="2" fill="#fb7185"/>
      <rect x="146" y="-8" width="12" height="8" rx="2" fill="#ffe4e6"/>
      <text x="168" y="0" class="leg">SUPERGIANT PEAK  ·  SCORPIUS ♏</text>
    </g>
  </g>
  <rect x="0.5" y="0.5" width="999" height="439" rx="13.5" fill="none" stroke="#27272a"/>
</svg>
"""
    os.makedirs(os.path.dirname(CONTRIB_3D_SVG_PATH), exist_ok=True)
    with open(CONTRIB_3D_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def generate_terminal_writing_svg(blog_items, user_summary):
    repo_count = user_summary["public_repos"] if user_summary else 85
    star_count = user_summary["stars"] if user_summary else 207

    post_rows = []
    for i, (dt, title) in enumerate(blog_items[:5]):
        y = 82 + i * 38
        short_t = title if len(title) <= 22 else title[:21] + "…"
        post_rows.append(
            f'<rect x="536" y="{y - 13}" width="78" height="20" rx="4" fill="#18181b" stroke="#27272a"/>'
            f'<text x="575" y="{y}" text-anchor="middle" class="pdate">{_h.escape(dt)}</text>'
            f'<text x="626" y="{y}" class="ptitle">{_h.escape(short_t)}</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 286" width="1000" height="286">
  <defs>
    <linearGradient id="tw-bg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0d0d12"/><stop offset="100%" stop-color="#050508"/></linearGradient>
    <linearGradient id="tw-bar" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#14141a"/><stop offset="100%" stop-color="#0e0e14"/></linearGradient>
    <style>
      .wt {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10px; fill:#71717a; }}
      .pu {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; fill:#fb7185; font-weight:600; }}
      .pc {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; fill:#e4e4e7; }}
      .as {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#f43f5e; font-weight:600; }}
      .ad {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#9f1239; }}
      .k {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#fda4af; font-weight:600; }}
      .v {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#d4d4d8; }}
      .va {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#67e8f9; }}
      .hdr {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; letter-spacing:2px; fill:#fb7185; font-weight:700; }}
      .sub {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10px; fill:#71717a; }}
      .pdate {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10px; fill:#fda4af; }}
      .ptitle {{ font-family:'Inter',-apple-system,'PingFang SC','Microsoft YaHei',sans-serif; font-size:13px; fill:#e4e4e7; font-weight:500; }}
      .blink {{ animation: tb 1.1s step-end infinite; }}
      @keyframes tb {{ 0%,50% {{ opacity:1; }} 51%,100% {{ opacity:0; }} }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="490" height="285" rx="14" fill="url(#tw-bg)" stroke="#27272a"/>
  <path d="M 1 14 Q 1 1 14 1 L 476 1 Q 489 1 489 14 L 489 32 L 1 32 Z" fill="url(#tw-bar)"/>
  <line x1="1" y1="32" x2="489" y2="32" stroke="#18181b"/>
  <circle cx="18" cy="16.5" r="4.5" fill="#f43f5e" fill-opacity="0.9"/>
  <circle cx="33" cy="16.5" r="4.5" fill="#f59e0b" fill-opacity="0.9"/>
  <circle cx="48" cy="16.5" r="4.5" fill="#10b981" fill-opacity="0.9"/>
  <text x="245" y="20" text-anchor="middle" class="wt">shu@scorpius:~ — zsh</text>

  <g transform="translate(18, 54)">
    <text x="0" y="0" class="pu">shu@scorpius</text>
    <text x="84" y="0" class="pc">:~$ neofetch --minimal</text>
  </g>
  <g transform="translate(20, 80)">
    <text x="0" y="14" class="ad">   .  *   .</text>
    <text x="0" y="30" class="as"> *  α SCO</text>
    <text x="0" y="46" class="as">   \\ ●   .</text>
    <text x="0" y="62" class="as">    \\</text>
    <text x="0" y="78" class="as">     \\  *</text>
    <text x="0" y="94" class="as">      \\__/</text>
    <text x="0" y="110" class="ad"> SCORPIUS ♏</text>
  </g>
  <g transform="translate(132, 78)">
    <text x="0" y="14" class="pu">shu@github.com</text>
    <line x1="0" y1="22" x2="210" y2="22" stroke="#27272a"/>
    <text x="0" y="40" class="k">Role</text><text x="68" y="40" class="v">Security Researcher &amp; AI Builder</text>
    <text x="0" y="60" class="k">Kernel</text><text x="68" y="60" class="v">eBPF · K8s Runtime · Linux 6.x</text>
    <text x="0" y="80" class="k">AI Stack</text><text x="68" y="80" class="v">Multimodal · Agents · SRC Skills</text>
    <text x="0" y="100" class="k">Repos</text><text x="68" y="100" class="va">{repo_count} Public Repositories</text>
    <text x="0" y="120" class="k">Stars</text><text x="68" y="120" class="va">{star_count} Stars Across Repos</text>
    <text x="0" y="140" class="k">Links</text><text x="68" y="140" class="v">shu560.cn · zpoint.studio</text>
    <g transform="translate(0, 156)">
      <rect x="0" y="0" width="16" height="6" rx="2" fill="#f43f5e"/>
      <rect x="20" y="0" width="16" height="6" rx="2" fill="#fb7185"/>
      <rect x="40" y="0" width="16" height="6" rx="2" fill="#fda4af"/>
      <rect x="60" y="0" width="16" height="6" rx="2" fill="#a855f7"/>
      <rect x="80" y="0" width="16" height="6" rx="2" fill="#06b6d4"/>
      <rect x="100" y="0" width="16" height="6" rx="2" fill="#fafafa"/>
    </g>
  </g>
  <g transform="translate(18, 266)">
    <text x="0" y="0" class="pu">shu@scorpius</text>
    <text x="84" y="0" class="pc">:~$ </text>
    <rect x="112" y="-10" width="6.5" height="12" rx="1" fill="#fb7185" class="blink"/>
  </g>

  <rect x="509.5" y="0.5" width="490" height="285" rx="14" fill="url(#tw-bg)" stroke="#27272a"/>
  <g opacity="0.55">
    <path d="M 886 68 L 916 96 L 948 86 L 966 122 L 942 158 L 968 192 L 938 228" fill="none" stroke="#fb7185" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="3 4"/>
    <circle cx="886" cy="68" r="2" fill="#d8b4fe"/>
    <circle cx="916" cy="96" r="2.6" fill="#ffffff"/>
    <circle cx="948" cy="86" r="2" fill="#fda4af"/>
    <circle cx="966" cy="122" r="2.4" fill="#67e8f9"/>
    <circle cx="942" cy="158" r="2.2" fill="#ffffff"/>
    <circle cx="968" cy="192" r="2.4" fill="#fda4af"/>
    <path d="M 938 218 L 939.2 226.8 L 948 228 L 939.2 229.2 L 938 238 L 936.8 229.2 L 928 228 L 936.8 226.8 Z" fill="#ffffff"/>
  </g>
  <circle cx="536" cy="30" r="3.2" fill="#f43f5e"/>
  <text x="548" y="34" class="hdr">LATEST WRITING · SHU560.CN · ♏</text>
  <line x1="530" y1="48" x2="978" y2="48" stroke="#18181b"/>
  {"".join(post_rows)}
  <text x="536" y="266" class="sub">AUTO-SYNCED EVERY 6H VIA RSS · CLICK CARD TO READ ↗</text>
</svg>
"""
    with open("assets/terminal-writing.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def generate_activity_now_svg(events_data):
    badge_colors = {
        "PUSH": ("#06b6d4", "#083344"),
        "CREATE": ("#a855f7", "#2e1065"),
        "STAR": ("#f59e0b", "#451a03"),
        "PR": ("#f43f5e", "#4c0519"),
        "ISSUE": ("#10b981", "#022c22"),
    }
    act_rows = []
    for i, (dt, kind, repo_label) in enumerate(events_data[:5]):
        y = 78 + i * 28
        fg, bg = badge_colors.get(kind, ("#fb7185", "#4c0519"))
        short_r = repo_label if len(repo_label) <= 34 else repo_label[:33] + "…"
        act_rows.append(
            f'<text x="24" y="{y}" class="dt">{_h.escape(dt)}</text>'
            f'<rect x="94" y="{y - 12}" width="54" height="17" rx="4" fill="{bg}" stroke="{fg}" stroke-opacity="0.5"/>'
            f'<text x="121" y="{y}" text-anchor="middle" class="bdg" fill="{fg}">{_h.escape(kind)}</text>'
            f'<text x="160" y="{y}" class="rp">{_h.escape(short_r)}</text>'
        )

    now_items = [
        ("01", "深耕 eBPF 内核态可观测性与云原生运行时防御"),
        ("02", "探索 AI Agent × 自动化安全研究工作流"),
        ("03", "打造低延迟、极简审美的多模态交互产品"),
        ("04", "从内核到底层协议，再到上层智能，保持好奇心"),
    ]
    now_rows = []
    for i, (num, txt) in enumerate(now_items):
        y = 82 + i * 33
        now_rows.append(
            f'<rect x="536" y="{y - 13}" width="28" height="19" rx="4" fill="#18181b" stroke="#f43f5e" stroke-opacity="0.45"/>'
            f'<text x="550" y="{y}" text-anchor="middle" class="num">{num}</text>'
            f'<text x="576" y="{y}" class="nt">{_h.escape(txt)}</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 226" width="1000" height="226">
  <defs>
    <linearGradient id="an-bg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0d0d12"/><stop offset="100%" stop-color="#050508"/></linearGradient>
    <style>
      .hdr {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; letter-spacing:2px; fill:#fb7185; font-weight:700; }}
      .dt {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#71717a; }}
      .bdg {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:9.5px; font-weight:700; }}
      .rp {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11.5px; fill:#e4e4e7; }}
      .num {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:10.5px; fill:#fda4af; font-weight:700; }}
      .nt {{ font-family:'Inter',-apple-system,'PingFang SC','Microsoft YaHei',sans-serif; font-size:12.5px; fill:#d4d4d8; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="490" height="225" rx="14" fill="url(#an-bg)" stroke="#27272a"/>
  <circle cx="24" cy="30" r="3.2" fill="#06b6d4"/>
  <text x="36" y="34" class="hdr">RECENT ACTIVITY</text>
  <g opacity="0.72">
    <line x1="424" y1="24" x2="444" y2="32" stroke="#06b6d4" stroke-opacity="0.45" stroke-width="1"/>
    <line x1="444" y1="32" x2="462" y2="22" stroke="#fb7185" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="424" cy="24" r="1.8" fill="#67e8f9"/>
    <circle cx="444" cy="32" r="2.2" fill="#ffffff"/>
    <circle cx="462" cy="22" r="1.8" fill="#fda4af"/>
  </g>
  <line x1="20" y1="48" x2="470" y2="48" stroke="#18181b"/>
  {"".join(act_rows)}

  <rect x="509.5" y="0.5" width="490" height="225" rx="14" fill="url(#an-bg)" stroke="#27272a"/>
  <circle cx="536" cy="30" r="3.2" fill="#a855f7"/>
  <text x="548" y="34" class="hdr">NOW &amp; PHILOSOPHY</text>
  <g opacity="0.75">
    <path d="M 962 18 L 963.2 24.8 L 970 26 L 963.2 27.2 L 962 34 L 960.8 27.2 L 954 26 L 960.8 24.8 Z" fill="#d8b4fe"/>
    <circle cx="942" cy="30" r="1.8" fill="#fda4af"/>
    <line x1="942" y1="30" x2="962" y2="26" stroke="#a855f7" stroke-opacity="0.45" stroke-width="1"/>
  </g>
  <line x1="528" y1="48" x2="978" y2="48" stroke="#18181b"/>
  {"".join(now_rows)}
</svg>
"""
    with open("assets/activity-now.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    events_data = []
    try:
        events = github_get(f"users/{USERNAME}/events/public?per_page=30")
        act_lines = []
        seen = set()
        for ev in events:
            line = format_event(ev)
            key = (ev.get("type"), ev.get("repo", {}).get("name"))
            if line and line not in seen and key not in seen:
                seen.add(line)
                seen.add(key)
                act_lines.append(line)
                etype = ev.get("type", "")
                repo = ev.get("repo", {}).get("name", "")
                dt = ev.get("created_at", "")[5:10].replace("-", ".")
                kind_map = {
                    "PushEvent": "PUSH",
                    "CreateEvent": "CREATE",
                    "WatchEvent": "STAR",
                    "PullRequestEvent": "PR",
                    "IssuesEvent": "ISSUE",
                }
                kind = kind_map.get(etype, "EVENT")
                payload = ev.get("payload", {})
                if etype == "PullRequestEvent" and payload.get("number"):
                    repo = f"{repo}#{payload['number']}"
                elif etype == "IssuesEvent" and payload.get("issue", {}).get("number"):
                    repo = f"{repo}#{payload['issue']['number']}"
                events_data.append((dt, kind, repo))
            if len(act_lines) >= MAX_ACTIVITY:
                break
        content = replace_section(content, "activity", act_lines)
    except Exception:
        pass

    blog_items = []
    try:
        blog_lines = fetch_blog_posts()
        content = replace_section(content, "blog", blog_lines)
        for bl in blog_lines:
            m = re.search(r"`([^`]+)`.*?\[([^\]]+)\]", bl)
            if m:
                blog_items.append((m.group(1), m.group(2)))
    except Exception:
        pass

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(content)

    user_summary = fetch_user_summary()
    oss_summary = generate_oss_contributions_svg()
    update_terminal_svg(user_summary)
    generate_telemetry_bar_svg(user_summary, oss_summary)
    generate_hero_stats_svg(oss_summary, user_summary)
    generate_trophy_constellation_svg(oss_summary)
    generate_github_telemetry_svg()
    generate_project_cards()
    generate_terminal_writing_svg(blog_items, user_summary)
    generate_activity_now_svg(events_data)
    generate_3d_constellation_svg()


if __name__ == "__main__":
    main()
