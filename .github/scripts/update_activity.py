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
PULSE_SVG_PATH = "assets/contribution-pulse.svg"
TELEMETRY_SVG_PATH = "assets/github-telemetry.svg"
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


def github_graphql(query):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    body = json.dumps({"query": query}).encode("utf-8")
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


def generate_contribution_pulse_svg():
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
        days = [d for w in cal["weeks"] for d in w["contributionDays"]][-30:]
    except Exception:
        return

    if not days:
        return

    counts = [d["contributionCount"] for d in days]
    max_val = max(counts) if max(counts) > 0 else 1
    today_val = counts[-1]
    peak_idx = counts.index(max(counts))
    peak_val = counts[peak_idx]
    peak_date = days[peak_idx]["date"][5:].replace("-", ".")

    # Chart bounding box
    left, right = 54.0, 964.0
    top, bottom = 74.0, 206.0
    chart_w = right - left
    chart_h = bottom - top
    n = len(days)

    pts = []
    for i, d in enumerate(days):
        x = left + (chart_w * i / (n - 1)) if n > 1 else left
        ratio = d["contributionCount"] / max_val
        y = bottom - (ratio * chart_h * 0.92)
        pts.append((round(x, 1), round(y, 1), d["contributionCount"], d["date"]))

    # Smooth Catmull-Rom / cubic Bezier path
    path_parts = [f"M {pts[0][0]} {pts[0][1]}"]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i][0], pts[i][1]
        x1, y1 = pts[i + 1][0], pts[i + 1][1]
        cx = round((x0 + x1) / 2.0, 1)
        path_parts.append(f"C {cx} {y0}, {cx} {y1}, {x1} {y1}")
    line_path = " ".join(path_parts)
    area_path = f"{line_path} L {pts[-1][0]} {bottom} L {pts[0][0]} {bottom} Z"

    # Y-axis grid lines (4 levels)
    grid_lines = []
    for frac in (0.0, 0.33, 0.66, 1.0):
        gy = round(bottom - frac * chart_h * 0.92, 1)
        gval = int(round(max_val * frac))
        grid_lines.append(
            f'<line x1="{left}" y1="{gy}" x2="{right}" y2="{gy}" stroke="#18181b" stroke-width="1" stroke-dasharray="3 4"/>'
            f'<text x="{left - 10}" y="{gy + 3}" text-anchor="end" class="axis">{gval}</text>'
        )

    # X-axis date labels (every 5 days + last day)
    x_labels = []
    for i, (x, _y, _c, dt) in enumerate(pts):
        if i % 5 == 0 or i == n - 1:
            lbl = dt[5:].replace("-", ".")
            x_labels.append(f'<text x="{x}" y="{bottom + 20}" text-anchor="middle" class="axis">{lbl}</text>')

    # Active data nodes + value labels for non-zero days
    nodes_svg = []
    for idx, (x, y, c, _dt) in enumerate(pts):
        if c > 0:
            is_peak = idx == peak_idx
            r = 4.2 if is_peak else 3.0
            cls = "node-peak" if is_peak else "node-active"
            nodes_svg.append(f'<circle cx="{x}" cy="{y}" r="{r + 5}" fill="#f43f5e" fill-opacity="0.22" class="{cls}"/>')
            nodes_svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#ffffff" stroke="#fb7185" stroke-width="1.6"/>')
            label_y = max(top - 6, y - 10)
            nodes_svg.append(f'<text x="{x}" y="{label_y}" text-anchor="middle" class="val-lbl">{c}</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 248" width="100%" height="100%">
  <defs>
    <linearGradient id="pulse-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090b"/>
      <stop offset="100%" stop-color="#050508"/>
    </linearGradient>
    <linearGradient id="area-grad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.38"/>
      <stop offset="70%" stop-color="#9f1239" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="line-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#a855f7"/>
      <stop offset="45%" stop-color="#f43f5e"/>
      <stop offset="100%" stop-color="#fda4af"/>
    </linearGradient>
    <linearGradient id="energy-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fda4af" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="1"/>
      <stop offset="100%" stop-color="#fb7185" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="comet-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="1"/>
      <stop offset="40%" stop-color="#fda4af" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="scan-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0"/>
      <stop offset="50%" stop-color="#fb7185" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/>
    </linearGradient>
    <path id="pulse-curve-path" d="{line_path}"/>
    <clipPath id="pulse-clip">
      <rect width="1000" height="248" rx="12"/>
    </clipPath>
    <style>
      .hdr {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 11px;
        letter-spacing: 2px;
        fill: #fb7185;
        font-weight: 600;
      }}
      .stat {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 10.5px;
        fill: #a1a1aa;
      }}
      .stat-num {{
        fill: #fafafa;
        font-weight: 700;
      }}
      .stat-hi {{
        fill: #fda4af;
        font-weight: 700;
      }}
      .axis {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 9.5px;
        fill: #52525b;
      }}
      .val-lbl {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 9.5px;
        fill: #fecdd3;
        font-weight: 600;
      }}
      .energy-wave {{
        stroke-dasharray: 90 1200;
        stroke-dashoffset: 1290;
        animation: pulseFlow 4.5s ease-in-out infinite;
      }}
      @keyframes pulseFlow {{
        0% {{ stroke-dashoffset: 1290; opacity: 0; }}
        10% {{ opacity: 1; }}
        88% {{ opacity: 0.95; }}
        100% {{ stroke-dashoffset: -90; opacity: 0; }}
      }}
      .node-peak {{
        animation: peakBreath 2.2s ease-in-out infinite;
      }}
      .node-active {{
        animation: peakBreath 3.4s ease-in-out 0.7s infinite;
      }}
      @keyframes peakBreath {{
        0%, 100% {{ opacity: 0.95; }}
        50% {{ opacity: 0.2; }}
      }}
      .live-dot {{
        animation: liveBlink 1.8s ease-in-out infinite;
      }}
      @keyframes liveBlink {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.25; }}
      }}
      .scanner {{
        animation: scanX 7s ease-in-out infinite;
      }}
      @keyframes scanX {{
        0% {{ transform: translateX(-160px); }}
        100% {{ transform: translateX(1020px); }}
      }}
    </style>
  </defs>

  <g clip-path="url(#pulse-clip)">
    <rect width="1000" height="248" rx="12" fill="url(#pulse-bg)"/>
    <rect x="0" y="54" width="140" height="156" fill="url(#scan-grad)" class="scanner"/>

    <!-- Header -->
    <circle cx="28" cy="29" r="3.5" fill="#f43f5e" class="live-dot"/>
    <text x="40" y="33" class="hdr">CONTRIBUTION PULSE · LAST 30 DAYS</text>
    <text x="964" y="33" text-anchor="end" class="stat">
      YEARLY <tspan class="stat-num">{total}</tspan>  ·  TODAY <tspan class="stat-hi">+{today_val}</tspan>  ·  PEAK <tspan class="stat-hi">{peak_val}</tspan> ({peak_date})
    </text>
    <line x1="24" y1="48" x2="976" y2="48" stroke="#18181b" stroke-width="1"/>

    <!-- Grid & Axes -->
    {"".join(grid_lines)}
    {"".join(x_labels)}

    <!-- Area Fill & Main Curve -->
    <path d="{area_path}" fill="url(#area-grad)"/>
    <path d="{line_path}" fill="none" stroke="url(#line-grad)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="{line_path}" fill="none" stroke="url(#energy-grad)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" class="energy-wave"/>

    <!-- Traveling Comet Orb along Real Contribution Curve -->
    <circle r="8" fill="url(#comet-glow)">
      <animateMotion dur="4.5s" repeatCount="indefinite">
        <mpath href="#pulse-curve-path"/>
      </animateMotion>
    </circle>
    <circle r="2.6" fill="#ffffff">
      <animateMotion dur="4.5s" repeatCount="indefinite">
        <mpath href="#pulse-curve-path"/>
      </animateMotion>
    </circle>

    <!-- Active Day Nodes & Counts -->
    {"".join(nodes_svg)}
  </g>
  <rect x="0.5" y="0.5" width="999" height="247" rx="11.5" fill="none" stroke="#27272a" stroke-width="1"/>
</svg>
"""
    os.makedirs(os.path.dirname(PULSE_SVG_PATH), exist_ok=True)
    with open(PULSE_SVG_PATH, "w", encoding="utf-8") as f:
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

    # Top 6 languages
    sorted_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)[:6]
    total_bytes = sum(sz for _, sz in sorted_langs) or 1

    # Compute activity grade ring (progress 0..1)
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

    # Stacked language bar segments (width 428px at x=536..964)
    bar_x = 536.0
    bar_w = 428.0
    bar_segments = []
    cur_x = bar_x
    for lname, sz in sorted_langs:
        seg_w = round(bar_w * (sz / total_bytes), 2)
        col = lang_colors.get(lname, "#fb7185")
        bar_segments.append(
            f'<rect x="{cur_x:.2f}" y="76" width="{seg_w:.2f}" height="10" fill="{col}"/>'
        )
        cur_x += seg_w

    # Two-column language list with animated mini bars
    lang_rows = []
    for idx, (lname, sz) in enumerate(sorted_langs):
        pct = sz * 100.0 / total_bytes
        col = lang_colors.get(lname, "#fb7185")
        col_idx = idx % 2
        row_idx = idx // 2
        lx = 536 + col_idx * 222
        ly = 116 + row_idx * 36
        mini_w = max(8.0, round(180.0 * (pct / 100.0), 1))
        delay = f"{idx * 0.25:.2f}s"
        lang_rows.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4" fill="{col}" class="dot-pulse" style="animation-delay:{delay}"/>'
            f'<text x="{lx + 16}" y="{ly}" class="lang-name">{lname}</text>'
            f'<text x="{lx + 190}" y="{ly}" text-anchor="end" class="lang-pct">{pct:.1f}%</text>'
            f'<rect x="{lx + 16}" y="{ly + 7}" width="174" height="3" rx="1.5" fill="#18181b"/>'
            f'<rect x="{lx + 16}" y="{ly + 7}" width="{mini_w}" height="3" rx="1.5" fill="{col}" fill-opacity="0.85"/>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 226" width="100%" height="100%">
  <defs>
    <linearGradient id="tel-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090b"/>
      <stop offset="100%" stop-color="#050508"/>
    </linearGradient>
    <linearGradient id="ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fda4af"/>
      <stop offset="50%" stop-color="#f43f5e"/>
      <stop offset="100%" stop-color="#a855f7"/>
    </linearGradient>
    <linearGradient id="bar-sheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="lang-bar-clip">
      <rect x="536" y="76" width="428" height="10" rx="5"/>
    </clipPath>
    <style>
      .sec-hdr {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 11px;
        letter-spacing: 2px;
        fill: #fb7185;
        font-weight: 600;
      }}
      .m-label {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        font-size: 12.5px;
        fill: #a1a1aa;
      }}
      .m-val {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 13px;
        fill: #fafafa;
        font-weight: 700;
      }}
      .grade-txt {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        font-size: 26px;
        fill: #fafafa;
        font-weight: 700;
      }}
      .grade-sub {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 8.5px;
        letter-spacing: 1.5px;
        fill: #fda4af;
      }}
      .lang-name {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        font-size: 12px;
        fill: #e4e4e7;
        font-weight: 500;
      }}
      .lang-pct {{
        font-family: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
        font-size: 11px;
        fill: #a1a1aa;
      }}
      .ring-orbit {{
        transform-origin: 416px 128px;
        animation: ringSpin 18s linear infinite;
      }}
      .ring-glow {{
        transform-origin: 416px 128px;
        animation: ringPulse 3.4s ease-in-out infinite;
      }}
      @keyframes ringSpin {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
      }}
      @keyframes ringPulse {{
        0%, 100% {{ opacity: 0.95; }}
        50% {{ opacity: 0.45; }}
      }}
      .bar-glint {{
        animation: glintSlide 4.2s ease-in-out infinite;
      }}
      @keyframes glintSlide {{
        0% {{ transform: translateX(-120px); }}
        100% {{ transform: translateX(520px); }}
      }}
      .dot-pulse {{
        animation: dotBreath 3s ease-in-out infinite;
      }}
      @keyframes dotBreath {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.4; }}
      }}
      .live-dot {{
        animation: dotBreath 1.8s ease-in-out infinite;
      }}
    </style>
  </defs>

  <!-- Left Card: GitHub Live Telemetry -->
  <rect x="0.5" y="0.5" width="490" height="225" rx="12" fill="url(#tel-bg)" stroke="#27272a" stroke-width="1"/>
  <circle cx="24" cy="30" r="3.2" fill="#f43f5e" class="live-dot"/>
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

  <!-- Animated Celestial Activity Ring -->
  <g class="ring-orbit">
    <circle cx="416" cy="128" r="56" fill="none" stroke="#a855f7" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="2 7"/>
    <circle cx="416" cy="72" r="2.6" fill="#fda4af"/>
    <circle cx="472" cy="128" r="2.2" fill="#67e8f9"/>
    <circle cx="360" cy="128" r="2.0" fill="#d8b4fe"/>
  </g>
  <circle cx="416" cy="128" r="52" fill="none" stroke="#fb7185" stroke-opacity="0.35" stroke-width="1.2" stroke-dasharray="3 6" class="ring-orbit"/>
  <circle cx="416" cy="128" r="42" fill="none" stroke="#27272a" stroke-width="6"/>
  <circle cx="416" cy="128" r="42" fill="none" stroke="#f43f5e" stroke-opacity="0.28" stroke-width="10" stroke-linecap="round"
          stroke-dasharray="{dash_filled} {dash_gap}" transform="rotate(-90 416 128)" class="ring-glow"/>
  <circle cx="416" cy="128" r="42" fill="none" stroke="#fb7185" stroke-width="5.5" stroke-linecap="round"
          stroke-dasharray="{dash_filled} {dash_gap}" transform="rotate(-90 416 128)"/>
  <path d="M 456 82 L 457 87 L 462 88 L 457 89 L 456 94 L 455 89 L 450 88 L 455 87 Z" fill="#ffffff" class="live-dot"/>
  <text x="416" y="133" text-anchor="middle" class="grade-txt">{grade}</text>
  <text x="416" y="150" text-anchor="middle" class="grade-sub">LIVE · ♏</text>

  <!-- Right Card: Language Matrix -->
  <rect x="509.5" y="0.5" width="490" height="225" rx="12" fill="url(#tel-bg)" stroke="#27272a" stroke-width="1"/>
  <circle cx="536" cy="30" r="3.2" fill="#a855f7" class="live-dot"/>
  <text x="548" y="34" class="sec-hdr">MOST USED LANGUAGES</text>
  <line x1="528" y1="48" x2="978" y2="48" stroke="#18181b" stroke-width="1"/>

  <!-- Animated Shimmer Language Bar -->
  <g clip-path="url(#lang-bar-clip)">
    {"".join(bar_segments)}
    <rect x="536" y="76" width="90" height="10" fill="url(#bar-sheen)" class="bar-glint"/>
  </g>

  <!-- Per-Language Rows -->
  {"".join(lang_rows)}
</svg>
"""
    os.makedirs(os.path.dirname(TELEMETRY_SVG_PATH), exist_ok=True)
    with open(TELEMETRY_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


OSS_SVG_PATH = "assets/oss-contributions.svg"


def generate_oss_contributions_svg():
    """Count merged PRs authored by USERNAME in repos owned by someone else."""
    counts = {}
    total_merged = 0
    try:
        for page in (1, 2, 3):
            data = github_get(
                f"search/issues?q=is:pr+is:merged+author:{USERNAME}+-user:{USERNAME}"
                f"&per_page=100&page={page}"
            )
            items = data.get("items", [])
            total_merged = data.get("total_count", total_merged)
            for it in items:
                repo = it["repository_url"].split("/repos/")[-1]
                counts[repo] = counts.get(repo, 0) + 1
            if len(items) < 100:
                break
    except Exception:
        return
    if not counts:
        return

    top = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
    repos_n = len(counts)
    max_v = top[0][1]

    stars = {}
    for name, _ in top:
        try:
            stars[name] = github_get(f"repos/{name}").get("stargazers_count", 0)
        except Exception:
            stars[name] = 0

    def fmt_stars(n):
        return f"{n / 1000:.1f}k" if n >= 1000 else str(n)

    rows = []
    for i, (name, c) in enumerate(top):
        y = 96 + i * 26
        bar_w = max(14.0, round(300.0 * c / max_v, 1))
        delay = f"{i * 0.18:.2f}s"
        short = name if len(name) <= 38 else name[:37] + "…"
        rows.append(
            f'<text x="28" y="{y}" class="repo">{short}</text>'
            f'<text x="330" y="{y}" class="star">★ {fmt_stars(stars.get(name, 0))}</text>'
            f'<rect x="400" y="{y - 9}" width="300" height="8" rx="4" fill="#18181b"/>'
            f'<rect x="400" y="{y - 9}" width="{bar_w}" height="8" rx="4" fill="url(#oss-bar)" '
            f'class="grow" style="animation-delay:{delay}"/>'
            f'<text x="716" y="{y}" class="num">{c}</text>'
        )

    height = 96 + len(top) * 26 + 8
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}" width="1000" height="{height}">
  <defs>
    <linearGradient id="oss-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090b"/><stop offset="100%" stop-color="#050508"/>
    </linearGradient>
    <linearGradient id="oss-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#a855f7"/><stop offset="55%" stop-color="#f43f5e"/><stop offset="100%" stop-color="#fda4af"/>
    </linearGradient>
    <radialGradient id="oss-neb" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.22"/><stop offset="55%" stop-color="#a855f7" stop-opacity="0.08"/><stop offset="100%" stop-color="#050508" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="oss-core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff"/><stop offset="35%" stop-color="#fda4af" stop-opacity="0.8"/><stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/>
    </radialGradient>
    <style>
      .hdr {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 11px; letter-spacing: 2px; fill: #fb7185; font-weight: 600; }}
      .sum {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 11px; fill: #a1a1aa; }}
      .repo {{ font-family: 'Inter',-apple-system,sans-serif; font-size: 13px; fill: #e4e4e7; font-weight: 500; }}
      .star {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 11px; fill: #fbbf24; }}
      .num {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 13px; fill: #fda4af; font-weight: 700; }}
      .c-sub {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 9px; letter-spacing: 1.5px; fill: #fda4af; }}
      .grow {{ transform-box: fill-box; transform-origin: left center; animation: grow 1.4s cubic-bezier(.2,.8,.2,1) both; }}
      @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
      .live {{ animation: blink 1.8s ease-in-out infinite; }}
      @keyframes blink {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: .25; }} }}
      .spin1 {{ animation: sp1 26s linear infinite; }}
      .spin2 {{ animation: sp2 36s linear infinite; }}
      @keyframes sp1 {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
      @keyframes sp2 {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
      .cflow {{ stroke-dasharray: 32 260; stroke-dashoffset: 292; animation: cf 4.6s ease-in-out infinite; }}
      @keyframes cf {{ 0% {{ stroke-dashoffset: 292; opacity: 0; }} 15% {{ opacity: 1; }} 85% {{ opacity: .9; }} 100% {{ stroke-dashoffset: -32; opacity: 0; }} }}
      .tw1 {{ animation: blink 2.6s ease-in-out infinite; }}
      .tw2 {{ animation: blink 3.4s ease-in-out 1s infinite; }}
    </style>
  </defs>
  <rect x="0.5" y="0.5" width="999" height="{height - 1}" rx="12" fill="url(#oss-bg)" stroke="#27272a"/>
  <circle cx="28" cy="31" r="3.2" fill="#f43f5e" class="live"/>
  <text x="40" y="35" class="hdr">OPEN SOURCE CONTRIBUTIONS · MERGED PULL REQUESTS</text>
  <text x="972" y="35" text-anchor="end" class="sum"><tspan class="sum">TOTAL MERGED </tspan><tspan fill="#fafafa" font-weight="700">{total_merged}</tspan><tspan class="sum">  ·  PROJECTS </tspan><tspan fill="#fafafa" font-weight="700">{repos_n}</tspan></text>
  <line x1="24" y1="50" x2="976" y2="50" stroke="#18181b"/>
  <text x="28" y="72" class="sum">PROJECT</text>
  <text x="330" y="72" class="sum">STARS</text>
  <text x="400" y="72" class="sum">MERGED PRs</text>
  {"".join(rows)}

  <!-- Right-side Animated Celestial Astrolabe & Scorpius Star Cluster -->
  <g transform="translate(868, {int(height * 0.57)})">
    <circle r="68" fill="url(#oss-neb)"/>
    <circle r="58" fill="none" stroke="#a855f7" stroke-opacity="0.24" stroke-width="1" stroke-dasharray="3 6" class="spin1"/>
    <circle r="40" fill="none" stroke="#f43f5e" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="2 5" class="spin2"/>
    <path d="M -46 -26 L -20 -16 L -4 -4 L 12 22 L 34 28 L 46 8 L 34 -8" fill="none" stroke="#fda4af" stroke-opacity="0.65" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M -46 -26 L -20 -16 L -4 -4 L 12 22 L 34 28 L 46 8 L 34 -8" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="cflow"/>
    <circle cx="-46" cy="-26" r="2.6" fill="#ffffff" class="tw1"/>
    <circle cx="-20" cy="-16" r="2.3" fill="#d8b4fe" class="tw2"/>
    <circle cx="12" cy="22" r="2.5" fill="#fda4af" class="tw1"/>
    <circle cx="34" cy="28" r="2.6" fill="#ffffff" class="tw2"/>
    <circle cx="46" cy="8" r="2.4" fill="#fb7185" class="tw1"/>
    <circle cx="34" cy="-8" r="2.8" fill="#ffffff" class="tw2"/>
    <circle cx="-4" cy="-4" r="14" fill="url(#oss-core)" class="tw1"/>
    <path d="M -4 -15 L -2.6 -5.4 L 7 -4 L -2.6 -2.6 L -4 7 L -5.4 -2.6 L -15 -4 L -5.4 -5.4 Z" fill="#ffffff" fill-opacity="0.92"/>
    <circle cx="-4" cy="-4" r="3.2" fill="#ffffff"/>
    <text x="0" y="54" text-anchor="middle" class="c-sub">OSS CONSTELLATION · ♏</text>
  </g>
</svg>
"""
    os.makedirs(os.path.dirname(OSS_SVG_PATH), exist_ok=True)
    with open(OSS_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    return total_merged, repos_n


HERO_SVG_PATH = "assets/hero-stats.svg"


def generate_hero_stats_svg(oss):
    if not oss:
        return
    total_merged, repos_n = oss
    try:
        user = github_get(f"users/{USERNAME}")
        repos = github_get(f"users/{USERNAME}/repos?per_page=100")
        stars = sum(r.get("stargazers_count", 0) for r in repos)
        public_repos = user.get("public_repos", len(repos))
    except Exception:
        return

    cards = [
        (total_merged, "MERGED PRs", "in other people's projects", "#f43f5e", "#fda4af"),
        (repos_n, "OSS PROJECTS", "contributed to", "#a855f7", "#d8b4fe"),
        (public_repos, "REPOSITORIES", "built &amp; shipped", "#06b6d4", "#67e8f9"),
        (stars, "STARS", "across all your repos", "#f59e0b", "#fcd34d"),
    ]
    parts = []
    for i, (val, label, sub, c1, c2) in enumerate(cards):
        x = 8 + i * 248
        delay = f"{i * 0.35:.2f}s"
        parts.append(f"""
  <g transform="translate({x},8)">
    <rect width="236" height="132" rx="14" fill="url(#card-bg)" stroke="{c1}" stroke-opacity="0.45" class="pulse" style="animation-delay:{delay}"/>
    <rect x="1" y="1" width="234" height="130" rx="13" fill="none" stroke="url(#g{i})" stroke-opacity="0.55"/>
    <g opacity="0.6">
      <line x1="18" y1="22" x2="42" y2="16" stroke="{c2}" stroke-opacity="0.45" stroke-width="0.9"/>
      <line x1="42" y1="16" x2="54" y2="30" stroke="{c1}" stroke-opacity="0.4" stroke-width="0.9"/>
      <circle cx="18" cy="22" r="1.8" fill="{c2}" class="tw"/>
      <circle cx="42" cy="16" r="1.5" fill="#ffffff" class="tw" style="animation-delay:0.7s"/>
      <circle cx="54" cy="30" r="1.6" fill="{c1}" class="tw" style="animation-delay:1.3s"/>
      <path d="M 212 14 L 213 20 L 219 21 L 213 22 L 212 28 L 211 22 L 205 21 L 211 20 Z" fill="{c2}" class="tw" style="animation-delay:{delay}"/>
      <circle cx="196" cy="112" r="1.4" fill="{c2}" class="tw" style="animation-delay:0.9s"/>
      <circle cx="216" cy="102" r="1.8" fill="#ffffff" class="tw" style="animation-delay:1.5s"/>
      <line x1="196" y1="112" x2="216" y2="102" stroke="{c1}" stroke-opacity="0.35" stroke-width="0.8"/>
    </g>
    <text x="118" y="68" text-anchor="middle" class="big" fill="url(#g{i})" filter="url(#glow{i})">{val}</text>
    <text x="118" y="96" text-anchor="middle" class="lbl" fill="{c2}">{label}</text>
    <text x="118" y="114" text-anchor="middle" class="sub">{sub}</text>
    <rect x="-80" y="0" width="60" height="132" fill="url(#sheen)" class="sweep" style="animation-delay:{delay}" clip-path="url(#clip{i})"/>
    <clipPath id="clip{i}"><rect width="236" height="132" rx="14"/></clipPath>
  </g>""")

    defs = "".join(
        f'<linearGradient id="g{i}" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="{c2}"/><stop offset="100%" stop-color="{c1}"/></linearGradient>'
        f'<filter id="glow{i}" x="-30%" y="-40%" width="160%" height="180%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        for i, (_, _, _, c1, c2) in enumerate(cards)
    )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 148" width="100%" height="100%">
  <defs>
    {defs}
    <linearGradient id="card-bg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0d0d12"/><stop offset="100%" stop-color="#050508"/></linearGradient>
    <linearGradient id="sheen" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#fff" stop-opacity="0"/><stop offset="50%" stop-color="#fff" stop-opacity="0.12"/><stop offset="100%" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <style>
      .big {{ font-family: 'Inter',-apple-system,'SF Pro Display',sans-serif; font-size: 50px; font-weight: 800; letter-spacing: -1px; }}
      .lbl {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 12px; letter-spacing: 3px; font-weight: 700; }}
      .sub {{ font-family: 'JetBrains Mono','SF Mono',Menlo,monospace; font-size: 10px; fill: #71717a; letter-spacing: 1px; }}
      .pulse {{ animation: pulse 3.2s ease-in-out infinite; }}
      @keyframes pulse {{ 0%,100% {{ stroke-opacity: .25; }} 50% {{ stroke-opacity: .9; }} }}
      .tw {{ animation: tw 2.8s ease-in-out infinite; }}
      @keyframes tw {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: .2; }} }}
      .sweep {{ animation: sweep 4.5s ease-in-out infinite; }}
      @keyframes sweep {{ 0% {{ transform: translateX(0); }} 55%,100% {{ transform: translateX(360px); }} }}
    </style>
  </defs>
  {"".join(parts)}
</svg>
"""
    with open(HERO_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


FEATURED = ["KubeVigil", "Sentio-AI", "Argus", "hunter-skill"]
LANG_COLORS = {
    "Go": "#00ADD8", "Python": "#3572A5", "TypeScript": "#3178c6", "Vue": "#41b883",
    "PHP": "#4F5D95", "JavaScript": "#f1e05a", "HTML": "#e34c26", "C": "#9ca3af",
    "Rust": "#dea584", "Shell": "#89e051",
}


def _wrap_text(text, max_units=56, max_lines=2):
    """Greedy wrap where CJK characters count as 2 width units."""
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
    """Return unique animated cosmic constellation SVG markup for the right side of each project card (x=315..428, y=20..146)."""
    if name == "KubeVigil":
        # Hexagonal eBPF Kernel Shield Constellation
        return f"""
  <g transform="translate(366, 84)">
    <circle r="54" fill="url(#neb)"/>
    <circle r="44" fill="none" stroke="{col}" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="3 5" class="spin-cw"/>
    <circle r="30" fill="none" stroke="#f43f5e" stroke-opacity="0.25" stroke-width="1" stroke-dasharray="2 4" class="spin-ccw"/>
    <polygon points="0,-34 29,-17 29,17 0,34 -29,17 -29,-17" fill="none" stroke="{col}" stroke-opacity="0.65" stroke-width="1.2"/>
    <polygon points="0,-34 29,-17 29,17 0,34 -29,17 -29,-17" fill="none" stroke="#ffffff" stroke-width="1.8" class="const-flow"/>
    <line x1="0" y1="-34" x2="0" y2="34" stroke="{col}" stroke-opacity="0.22" stroke-dasharray="2 3"/>
    <line x1="-29" y1="-17" x2="29" y2="17" stroke="{col}" stroke-opacity="0.22" stroke-dasharray="2 3"/>
    <circle cx="0" cy="-34" r="2.6" fill="#ffffff" class="tw1"/>
    <circle cx="29" cy="-17" r="2.2" fill="#67e8f9" class="tw2"/>
    <circle cx="29" cy="17" r="2.6" fill="#fda4af" class="tw3"/>
    <circle cx="0" cy="34" r="2.2" fill="#ffffff" class="tw1"/>
    <circle cx="-29" cy="17" r="2.5" fill="#67e8f9" class="tw2"/>
    <circle cx="-29" cy="-17" r="2.2" fill="#fda4af" class="tw3"/>
    <circle r="13" fill="url(#core)" class="core-pulse"/>
    <path d="M 0 -10 L 1.2 -1.2 L 10 0 L 1.2 1.2 L 0 10 L -1.2 1.2 L -10 0 L -1.2 -1.2 Z" fill="#ffffff" fill-opacity="0.9"/>
    <circle r="3" fill="#ffffff"/>
  </g>"""
    if name == "Sentio-AI":
        # Multimodal Neural Iris & Voice Wave Constellation
        return f"""
  <g transform="translate(366, 84)">
    <circle r="54" fill="url(#neb)"/>
    <circle r="46" fill="none" stroke="{col}" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="4 6" class="spin-cw"/>
    <ellipse rx="42" ry="18" fill="none" stroke="{col}" stroke-opacity="0.5" stroke-width="1.2" transform="rotate(-18)"/>
    <ellipse rx="42" ry="18" fill="none" stroke="#f43f5e" stroke-opacity="0.4" stroke-width="1.1" transform="rotate(18)"/>
    <path d="M -38 0 Q -18 -26 0 -16 T 38 0 Q 18 26 0 16 T -38 0" fill="none" stroke="#ffffff" stroke-width="1.6" class="const-flow"/>
    <circle cx="-38" cy="0" r="2.6" fill="#a7f3d0" class="tw1"/>
    <circle cx="38" cy="0" r="2.6" fill="#fda4af" class="tw2"/>
    <circle cx="0" cy="-22" r="2.3" fill="#ffffff" class="tw3"/>
    <circle cx="0" cy="22" r="2.3" fill="#67e8f9" class="tw1"/>
    <circle cx="-22" cy="-14" r="2" fill="#ffffff" class="tw2"/>
    <circle cx="22" cy="14" r="2" fill="#a7f3d0" class="tw3"/>
    <circle r="14" fill="url(#core)" class="core-pulse"/>
    <path d="M 0 -11 L 1.3 -1.3 L 11 0 L 1.3 1.3 L 0 11 L -1.3 1.3 L -11 0 L -1.3 -1.3 Z" fill="#ffffff" fill-opacity="0.92"/>
    <circle r="3.2" fill="#ffffff"/>
  </g>"""
    if name == "Argus":
        # All-Seeing Orbital Constellation & Crosshair
        return f"""
  <g transform="translate(366, 84)">
    <circle r="54" fill="url(#neb)"/>
    <circle r="45" fill="none" stroke="{col}" stroke-opacity="0.26" stroke-width="1" stroke-dasharray="2 5" class="spin-cw"/>
    <circle r="28" fill="none" stroke="#a855f7" stroke-opacity="0.35" stroke-width="1" stroke-dasharray="5 5" class="spin-ccw"/>
    <path d="M -36 -18 L 0 -32 L 36 -10 L 20 30 L -24 26 Z" fill="none" stroke="{col}" stroke-opacity="0.6" stroke-width="1.2"/>
    <path d="M -36 -18 L 0 -32 L 36 -10 L 20 30 L -24 26 Z" fill="none" stroke="#ffffff" stroke-width="1.7" class="const-flow"/>
    <circle cx="-36" cy="-18" r="2.4" fill="#67e8f9" class="tw1"/>
    <circle cx="0" cy="-32" r="2.8" fill="#ffffff" class="tw2"/>
    <circle cx="36" cy="-10" r="2.5" fill="#d8b4fe" class="tw3"/>
    <circle cx="20" cy="30" r="2.3" fill="#fda4af" class="tw1"/>
    <circle cx="-24" cy="26" r="2.5" fill="#ffffff" class="tw2"/>
    <circle r="13" fill="url(#core)" class="core-pulse"/>
    <path d="M 0 -10 L 1.2 -1.2 L 10 0 L 1.2 1.2 L 0 10 L -1.2 1.2 L -10 0 L -1.2 -1.2 Z" fill="#ffffff" fill-opacity="0.9"/>
    <circle r="3" fill="#ffffff"/>
  </g>"""
    # hunter-skill: Mini Scorpio Tail & Target Reticle Constellation
    return f"""
  <g transform="translate(366, 84)">
    <circle r="54" fill="url(#neb)"/>
    <circle r="44" fill="none" stroke="#f43f5e" stroke-opacity="0.24" stroke-width="1" stroke-dasharray="3 5" class="spin-cw"/>
    <circle r="26" fill="none" stroke="{col}" stroke-opacity="0.32" stroke-width="1" stroke-dasharray="2 4" class="spin-ccw"/>
    <path d="M -36 -24 L -14 -14 L 0 -4 L 10 18 L 28 24 L 38 6 L 26 -6" fill="none" stroke="#fda4af" stroke-opacity="0.72" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M -36 -24 L -14 -14 L 0 -4 L 10 18 L 28 24 L 38 6 L 26 -6" fill="none" stroke="#ffffff" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" class="const-flow"/>
    <circle cx="-36" cy="-24" r="2.5" fill="#ffffff" class="tw1"/>
    <circle cx="-14" cy="-14" r="2.2" fill="#d8b4fe" class="tw2"/>
    <circle cx="10" cy="18" r="2.4" fill="#fda4af" class="tw3"/>
    <circle cx="28" cy="24" r="2.5" fill="#ffffff" class="tw1"/>
    <circle cx="38" cy="6" r="2.3" fill="#fb7185" class="tw2"/>
    <circle cx="26" cy="-6" r="2.8" fill="#ffffff" class="tw3"/>
    <circle cx="0" cy="-4" r="13" fill="url(#core)" class="core-pulse"/>
    <path d="M 0 -14 L 1.2 -5.2 L 10 -4 L 1.2 -2.8 L 0 6 L -1.2 -2.8 L -10 -4 L -1.2 -5.2 Z" fill="#ffffff" fill-opacity="0.9"/>
    <circle cx="0" cy="-4" r="3.2" fill="#ffffff"/>
  </g>"""


def generate_project_cards():
    import html as _h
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
    <linearGradient id="sheen" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#fff" stop-opacity="0"/><stop offset="50%" stop-color="#fff" stop-opacity="0.08"/><stop offset="100%" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <radialGradient id="neb" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="{col}" stop-opacity="0.22"/><stop offset="60%" stop-color="#f43f5e" stop-opacity="0.06"/><stop offset="100%" stop-color="#050508" stop-opacity="0"/></radialGradient>
    <radialGradient id="core" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#ffffff" stop-opacity="1"/><stop offset="35%" stop-color="{col}" stop-opacity="0.7"/><stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/></radialGradient>
    <clipPath id="c"><rect width="440" height="160" rx="14"/></clipPath>
    <style>
      .n {{ font-family:'Inter',-apple-system,sans-serif; font-size:18px; font-weight:700; fill:#fafafa; }}
      .d {{ font-family:'Inter',-apple-system,'PingFang SC','Microsoft YaHei',sans-serif; font-size:12.5px; fill:#a1a1aa; }}
      .m {{ font-family:'JetBrains Mono','SF Mono',Menlo,monospace; font-size:11px; fill:#d4d4d8; }}
      .b {{ animation: p 3.4s ease-in-out infinite; }}
      @keyframes p {{ 0%,100% {{ stroke-opacity:.32; }} 50% {{ stroke-opacity:.95; }} }}
      .s {{ animation: sw 5.5s ease-in-out infinite; }}
      @keyframes sw {{ 0% {{ transform:translateX(-80px); }} 60%,100% {{ transform:translateX(520px); }} }}
      .dot {{ animation: dp 2.6s ease-in-out infinite; }}
      @keyframes dp {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.35; }} }}
      .spin-cw {{ animation: scw 22s linear infinite; }}
      .spin-ccw {{ animation: sccw 30s linear infinite; }}
      @keyframes scw {{ from {{ transform:rotate(0deg); }} to {{ transform:rotate(360deg); }} }}
      @keyframes sccw {{ from {{ transform:rotate(360deg); }} to {{ transform:rotate(0deg); }} }}
      .const-flow {{ stroke-dasharray: 28 220; stroke-dashoffset: 248; animation: cflow 4.2s ease-in-out infinite; }}
      @keyframes cflow {{ 0% {{ stroke-dashoffset: 248; opacity: 0; }} 15% {{ opacity: 0.95; }} 85% {{ opacity: 0.9; }} 100% {{ stroke-dashoffset: -28; opacity: 0; }} }}
      .core-pulse {{ animation: cp 3.2s ease-in-out infinite; }}
      @keyframes cp {{ 0%,100% {{ opacity: 0.95; }} 50% {{ opacity: 0.4; }} }}
      .tw1 {{ animation: tw 2.6s ease-in-out infinite; }}
      .tw2 {{ animation: tw 3.4s ease-in-out 0.9s infinite; }}
      .tw3 {{ animation: tw 3.0s ease-in-out 1.7s infinite; }}
      @keyframes tw {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.28; }} }}
    </style>
  </defs>
  <g clip-path="url(#c)">
    <rect width="440" height="160" fill="url(#bg)"/>
    <rect width="440" height="3.5" fill="url(#bar)"/>
    <rect x="0" y="0" width="70" height="160" fill="url(#sheen)" class="s"/>
    {constellation}
  </g>
  <rect x="0.75" y="0.75" width="438.5" height="158.5" rx="13.5" fill="none" stroke="{col}" stroke-width="1.4" class="b"/>
  <text x="22" y="40" class="n">{_h.escape(name)}</text>
  {desc_svg}
  <circle cx="28" cy="138" r="4.8" fill="{col}" class="dot"/>
  <text x="40" y="142" class="m">{_h.escape(lang)}</text>
  <text x="132" y="142" class="m" fill="#fbbf24" style="fill:#fbbf24">★ {stars}</text>
  <text x="190" y="142" class="m">⑂ {forks}</text>
</svg>
"""
        with open(f"assets/card-{name}.svg", "w", encoding="utf-8") as f:
            f.write(svg)


CONTRIB_3D_SVG_PATH = "assets/contrib-3d-constellation.svg"


def generate_3d_constellation_svg():
    """Custom dark-neon 3D isometric contribution terrain with glowing constellation lines connecting peak pillars."""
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

    # Isometric projection params: 52 weeks (col) x 7 days (row)
    # Fits cleanly inside x=[45..955], y=[115..385] of 1000x410 canvas
    dx_w, dy_w = 14.0, 4.35
    dx_d, dy_d = -13.5, 6.2
    origin_x, origin_y = 148.0, 128.0
    tw, th = 6.4, 3.0  # half-tile isometric diamond radii

    def iso(w_idx, d_idx, h=0.0):
        x = origin_x + w_idx * dx_w + d_idx * dx_d
        y = origin_y + w_idx * dy_w + d_idx * dy_d - h
        return round(x, 1), round(y, 1)

    def pillar_colors(c):
        if c <= 0:
            return ("#12121a", "#0b0b10", "#08080c")
        if c <= 4:
            return ("#8b5cf6", "#5b21b6", "#3b0764")
        if c <= 15:
            return ("#f43f5e", "#be123c", "#881337")
        if c <= 40:
            return ("#fb7185", "#e11d48", "#9f1239")
        return ("#ffe4e6", "#fb7185", "#be123c")

    # Render back-to-front (w=0..51, d=0..6) for accurate painter's algorithm occlusion
    pillars_svg = []
    peak_points = []
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            di = day["weekday"]
            c = day["contributionCount"]
            # Log-scaled height so medium days are clearly visible while peaks soar dramatically
            if c <= 0:
                h = 2.0
            else:
                import math
                h = 7.0 + (math.log1p(c) / math.log1p(max_c)) * 86.0

            top_c, left_c, right_c = pillar_colors(c)
            cx, cy = iso(wi, di, h)
            bx, by = iso(wi, di, 0.0)

            # Top diamond
            p_n = (cx, round(cy - th, 1))
            p_e = (round(cx + tw, 1), cy)
            p_s = (cx, round(cy + th, 1))
            p_w = (round(cx - tw, 1), cy)

            # Bottom diamond corners for sides
            b_e = (round(bx + tw, 1), by)
            b_s = (bx, round(by + th, 1))
            b_w = (round(bx - tw, 1), by)

            if c <= 0:
                pillars_svg.append(
                    f'<polygon points="{p_n[0]},{p_n[1]} {p_e[0]},{p_e[1]} {p_s[0]},{p_s[1]} {p_w[0]},{p_w[1]}" '
                    f'fill="{top_c}" stroke="#1c1c28" stroke-width="0.45"/>'
                )
            else:
                pillars_svg.append(
                    f'<polygon points="{p_w[0]},{p_w[1]} {p_s[0]},{p_s[1]} {b_s[0]},{b_s[1]} {b_w[0]},{b_w[1]}" fill="{left_c}"/>'
                    f'<polygon points="{p_s[0]},{p_s[1]} {p_e[0]},{p_e[1]} {b_e[0]},{b_e[1]} {b_s[0]},{b_s[1]}" fill="{right_c}"/>'
                    f'<polygon points="{p_n[0]},{p_n[1]} {p_e[0]},{p_e[1]} {p_s[0]},{p_s[1]} {p_w[0]},{p_w[1]}" fill="{top_c}"/>'
                )
                if c >= max(5, int(max_c * 0.08)):
                    peak_points.append((wi, di, cx, cy, c))

    # Select up to 9 spaced-out peak stars across the year to form a real 3D Constellation Ridge
    peak_points.sort(key=lambda t: t[0])
    const_stars = []
    for pt in peak_points:
        if not const_stars or (pt[0] - const_stars[-1][0] >= 3):
            const_stars.append(pt)
        elif pt[4] > const_stars[-1][4]:
            const_stars[-1] = pt
    if len(const_stars) > 9:
        const_stars = sorted(
            sorted(const_stars, key=lambda t: t[4], reverse=True)[:9],
            key=lambda t: t[0],
        )

    const_path_svg = ""
    const_nodes_svg = []
    if len(const_stars) >= 2:
        d_str = " L ".join(f"{pt[2]} {round(pt[3] - 4, 1)}" for pt in const_stars)
        d_str = "M " + d_str
        const_path_svg = (
            f'<path d="{d_str}" fill="none" stroke="#fb7185" stroke-opacity="0.85" stroke-width="2.0" stroke-dasharray="4 4"/>'
            f'<path d="{d_str}" fill="none" stroke="#ffffff" stroke-width="3.0" stroke-linecap="round" class="ridge-flow"/>'
        )
    for idx, (_wi, _di, sx, sy, sc) in enumerate(const_stars):
        star_y = round(sy - 4, 1)
        is_max = sc == peak_val
        delay = f"{idx * 0.35:.2f}s"
        if is_max:
            const_nodes_svg.append(
                f'<line x1="{sx}" y1="92" x2="{sx}" y2="{star_y}" stroke="url(#beam-down)" stroke-width="1.5" stroke-dasharray="3 4"/>'
                f'<circle cx="{sx}" cy="{star_y}" r="18" fill="url(#c3d-core)" class="tw"/>'
                f'<path d="M {sx} {star_y - 14} L {sx + 1.6} {star_y - 1.6} L {sx + 14} {star_y} L {sx + 1.6} {star_y + 1.6} L {sx} {star_y + 14} L {sx - 1.6} {star_y + 1.6} L {sx - 14} {star_y} L {sx - 1.6} {star_y - 1.6} Z" fill="#ffffff"/>'
                f'<text x="{sx}" y="{star_y - 18}" text-anchor="middle" class="pk-lbl">★ {sc} ({peak_date})</text>'
            )
        else:
            const_nodes_svg.append(
                f'<circle cx="{sx}" cy="{star_y}" r="9" fill="url(#c3d-core)" class="tw" style="animation-delay:{delay}"/>'
                f'<circle cx="{sx}" cy="{star_y}" r="3.0" fill="#ffffff"/>'
            )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 440" width="1000" height="440">
  <defs>
    <linearGradient id="c3d-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090d"/><stop offset="55%" stop-color="#0d0611"/><stop offset="100%" stop-color="#040407"/>
    </linearGradient>
    <radialGradient id="c3d-neb1" cx="68%" cy="34%" r="52%">
      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.26"/><stop offset="50%" stop-color="#9f1239" stop-opacity="0.09"/><stop offset="100%" stop-color="#040407" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="c3d-neb2" cx="28%" cy="28%" r="44%">
      <stop offset="0%" stop-color="#a855f7" stop-opacity="0.18"/><stop offset="100%" stop-color="#040407" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="c3d-core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="1"/><stop offset="32%" stop-color="#fda4af" stop-opacity="0.9"/><stop offset="65%" stop-color="#f43f5e" stop-opacity="0.35"/><stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/>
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
    <path id="sky-scorpius-path" d="M 412 88 L 434 118 L 494 120 L 542 126 L 584 148 L 626 178 L 678 196 L 736 196 L 788 176 L 818 142 L 798 112 L 774 106"/>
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
      .tw {{ animation: tw 2.6s ease-in-out infinite; }}
      @keyframes tw {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.28; }} }}
      .spin1 {{ animation: sp1 24s linear infinite; transform-origin: 542px 126px; }}
      .spin2 {{ animation: sp2 36s linear infinite; transform-origin: 542px 126px; }}
      @keyframes sp1 {{ from {{ transform:rotate(0deg); }} to {{ transform:rotate(360deg); }} }}
      @keyframes sp2 {{ from {{ transform:rotate(360deg); }} to {{ transform:rotate(0deg); }} }}
      .sky-flow {{ stroke-dasharray: 64 560; stroke-dashoffset: 624; animation: sf 4.2s ease-in-out infinite; }}
      @keyframes sf {{ 0% {{ stroke-dashoffset:624; opacity:0; }} 12% {{ opacity:1; }} 85% {{ opacity:1; }} 100% {{ stroke-dashoffset:-64; opacity:0; }} }}
      .ridge-flow {{ stroke-dasharray: 54 600; stroke-dashoffset: 654; animation: rf 5s ease-in-out infinite; }}
      @keyframes rf {{ 0% {{ stroke-dashoffset:654; opacity:0; }} 12% {{ opacity:1; }} 86% {{ opacity:.95; }} 100% {{ stroke-dashoffset:-54; opacity:0; }} }}
    </style>
  </defs>

  <g clip-path="url(#c3d-clip)">
    <rect width="1000" height="440" fill="url(#c3d-bg)"/>
    <rect width="1000" height="440" fill="url(#c3d-neb1)"/>
    <rect width="1000" height="440" fill="url(#c3d-neb2)"/>

    <!-- Planetarium Celestial Dome Arcs, Companion Constellations (Libra & Sagittarius) & Meteor Shower -->
    <g>
      <ellipse cx="500" cy="460" rx="520" ry="370" fill="none" stroke="#a855f7" stroke-opacity="0.14" stroke-width="1" stroke-dasharray="4 8"/>
      <ellipse cx="500" cy="460" rx="380" ry="285" fill="none" stroke="#f43f5e" stroke-opacity="0.14" stroke-width="1" stroke-dasharray="3 7"/>
      <line x1="542" y1="48" x2="542" y2="412" stroke="#27272a" stroke-opacity="0.45" stroke-width="0.8" stroke-dasharray="2 6"/>

      <!-- Left Companion Constellation: LIBRA (天秤座) -->
      <g opacity="0.78">
        <path d="M 104 132 L 154 88 L 218 112 L 182 162 Z" fill="none" stroke="#a855f7" stroke-opacity="0.7" stroke-width="1.4"/>
        <line x1="182" y1="162" x2="210" y2="202" stroke="#a855f7" stroke-opacity="0.55" stroke-width="1.2"/>
        <line x1="104" y1="132" x2="86" y2="178" stroke="#a855f7" stroke-opacity="0.55" stroke-width="1.2"/>
        <circle cx="104" cy="132" r="2.8" fill="#d8b4fe" class="tw"/>
        <circle cx="154" cy="88" r="3.4" fill="#ffffff" class="tw" style="animation-delay:0.6s"/>
        <circle cx="218" cy="112" r="2.8" fill="#c4b5fd" class="tw" style="animation-delay:1.2s"/>
        <circle cx="182" cy="162" r="2.6" fill="#ffffff" class="tw" style="animation-delay:0.4s"/>
        <circle cx="210" cy="202" r="2.2" fill="#d8b4fe" class="tw" style="animation-delay:1.5s"/>
        <circle cx="86" cy="178" r="2.2" fill="#d8b4fe" class="tw" style="animation-delay:0.9s"/>
        <text x="154" y="76" text-anchor="middle" class="sky-sub">LIBRA · ♎</text>
      </g>

      <!-- Right Companion Constellation: SAGITTARIUS (射手座) -->
      <g opacity="0.78">
        <path d="M 862 124 L 896 96 L 938 112 L 948 154 L 892 162 Z" fill="none" stroke="#06b6d4" stroke-opacity="0.7" stroke-width="1.4"/>
        <line x1="896" y1="96" x2="914" y2="74" stroke="#67e8f9" stroke-opacity="0.6" stroke-width="1.2"/>
        <circle cx="862" cy="124" r="2.6" fill="#67e8f9" class="tw" style="animation-delay:0.5s"/>
        <circle cx="896" cy="96" r="3.2" fill="#ffffff" class="tw" style="animation-delay:1.1s"/>
        <circle cx="938" cy="112" r="2.7" fill="#67e8f9" class="tw" style="animation-delay:0.2s"/>
        <circle cx="948" cy="154" r="2.6" fill="#ffffff" class="tw" style="animation-delay:0.8s"/>
        <circle cx="892" cy="162" r="2.7" fill="#67e8f9" class="tw" style="animation-delay:1.4s"/>
        <circle cx="914" cy="74" r="2.4" fill="#ffffff" class="tw"/>
        <text x="914" y="65" text-anchor="middle" class="sky-sub">SAGITTARIUS · ♐</text>
      </g>

      <!-- Animated Meteor Shower across the 3D Sky -->
      <line x1="360" y1="56" x2="290" y2="92" stroke="#fda4af" stroke-width="1.8" stroke-linecap="round" opacity="0">
        <animate attributeName="opacity" values="0;0;0.95;0;0" keyTimes="0;0.45;0.52;0.64;1" dur="6s" repeatCount="indefinite"/>
        <animateTransform attributeName="transform" type="translate" values="0 0;0 0;-110 58;-110 58" keyTimes="0;0.45;0.64;1" dur="6s" repeatCount="indefinite"/>
      </line>
      <line x1="940" y1="60" x2="880" y2="90" stroke="#67e8f9" stroke-width="1.6" stroke-linecap="round" opacity="0">
        <animate attributeName="opacity" values="0;0;0.9;0;0" keyTimes="0;0.18;0.25;0.38;1" dur="7.5s" repeatCount="indefinite"/>
        <animateTransform attributeName="transform" type="translate" values="0 0;0 0;-120 60;-120 60" keyTimes="0;0.18;0.38;1" dur="7.5s" repeatCount="indefinite"/>
      </line>

      <!-- Deep-Space Multi-Tint Starfield -->
      <circle cx="52" cy="84" r="1.3" fill="#e4e4e7" class="tw"/>
      <circle cx="288" cy="78" r="1.4" fill="#c4b5fd" class="tw" style="animation-delay:0.8s"/>
      <circle cx="348" cy="144" r="1.2" fill="#fda4af" class="tw" style="animation-delay:1.4s"/>
      <circle cx="642" cy="82" r="1.4" fill="#67e8f9" class="tw" style="animation-delay:0.4s"/>
      <circle cx="712" cy="96" r="1.2" fill="#ffffff" class="tw" style="animation-delay:1.1s"/>
      <circle cx="842" cy="78" r="1.3" fill="#fda4af" class="tw" style="animation-delay:0.5s"/>
      <circle cx="964" cy="216" r="1.3" fill="#67e8f9" class="tw" style="animation-delay:1.2s"/>
      <circle cx="64" cy="276" r="1.3" fill="#c4b5fd" class="tw" style="animation-delay:0.7s"/>
      <circle cx="110" cy="364" r="1.2" fill="#fda4af" class="tw" style="animation-delay:1.7s"/>
      <circle cx="284" cy="392" r="1.1" fill="#c4b5fd" class="tw" style="animation-delay:0.6s"/>
    </g>

    <!-- Header -->
    <circle cx="28" cy="30" r="3.6" fill="#f43f5e" class="tw"/>
    <text x="40" y="34" class="hdr">3D SCORPIUS CONSTELLATION TERRAIN · 52 WEEKS</text>
    <text x="972" y="34" text-anchor="end" class="stat">
      TOTAL <tspan class="s-hi">{total}</tspan>  ·  ACTIVE DAYS <tspan class="s-hi">{active_days}</tspan>  ·  PEAK <tspan class="s-pk">{peak_val}</tspan> ({peak_date})
    </text>
    <line x1="24" y1="48" x2="976" y2="48" stroke="#18181b"/>

    <!-- LARGE LUMINOUS SCORPIUS CONSTELLATION ARCHING ACROSS THE SKY -->
    <g>
      <!-- Dual Rotating Celestial Orbits around Antares (542, 126) -->
      <circle cx="542" cy="126" r="46" fill="none" stroke="#f43f5e" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="4 6" class="spin1"/>
      <circle cx="542" cy="126" r="68" fill="none" stroke="#a855f7" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="3 8" class="spin2"/>

      <!-- Claws (β Graffias -> δ Dschubba -> π Sco) -->
      <path d="M 412 88 L 434 118 L 452 152" fill="none" stroke="url(#sky-line)" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round"/>
      <line x1="412" y1="88" x2="494" y2="120" stroke="#c4b5fd" stroke-opacity="0.35" stroke-width="1.1" stroke-dasharray="3 4"/>

      <!-- Main Glowing Scorpius Spine & Curved Tail -->
      <path d="M 412 88 L 434 118 L 494 120 L 542 126 L 584 148 L 626 178 L 678 196 L 736 196 L 788 176 L 818 142 L 798 112 L 774 106"
            fill="none" stroke="url(#sky-line)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>

      <!-- High-Brightness Flowing Starlight Beam along Scorpius -->
      <path d="M 412 88 L 434 118 L 494 120 L 542 126 L 584 148 L 626 178 L 678 196 L 736 196 L 788 176 L 818 142 L 798 112 L 774 106"
            fill="none" stroke="#ffffff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" class="sky-flow"/>

      <!-- Traveling Luminous Comet Orb -->
      <circle r="9" fill="url(#c3d-core)">
        <animateMotion dur="4.2s" repeatCount="indefinite">
          <mpath href="#sky-scorpius-path"/>
        </animateMotion>
      </circle>
      <circle r="3" fill="#ffffff">
        <animateMotion dur="4.2s" repeatCount="indefinite">
          <mpath href="#sky-scorpius-path"/>
        </animateMotion>
      </circle>

      <!-- All Scorpius Major Stars -->
      <circle cx="412" cy="88" r="3.6" fill="#ffffff" class="tw"/>
      <circle cx="434" cy="118" r="4.0" fill="#fecdd3" class="tw" style="animation-delay:0.5s"/>
      <circle cx="452" cy="152" r="3.0" fill="#e4e4e7" class="tw" style="animation-delay:1.1s"/>
      <circle cx="494" cy="120" r="3.0" fill="#e4e4e7" class="tw" style="animation-delay:0.8s"/>

      <!-- ANTARES (α Scorpii) Giant Glowing Star -->
      <circle cx="542" cy="126" r="28" fill="url(#c3d-core)" class="tw"/>
      <path d="M 542 104 L 544.2 123.8 L 564 126 L 544.2 128.2 L 542 148 L 539.8 128.2 L 520 126 L 539.8 123.8 Z" fill="#ffffff"/>
      <circle cx="542" cy="126" r="5" fill="#ffffff"/>

      <!-- Tail Stars -->
      <circle cx="584" cy="148" r="3.0" fill="#fda4af" class="tw" style="animation-delay:0.6s"/>
      <circle cx="626" cy="178" r="3.6" fill="#fecdd3" class="tw" style="animation-delay:1.2s"/>
      <circle cx="678" cy="196" r="3.2" fill="#fda4af" class="tw" style="animation-delay:0.3s"/>
      <circle cx="736" cy="196" r="3.4" fill="#ffffff" class="tw" style="animation-delay:0.9s"/>
      <circle cx="788" cy="176" r="3.8" fill="#fecdd3" class="tw" style="animation-delay:1.5s"/>
      <circle cx="818" cy="142" r="3.2" fill="#fda4af" class="tw" style="animation-delay:0.4s"/>
      <circle cx="798" cy="112" r="3.0" fill="#e4e4e7" class="tw" style="animation-delay:1.0s"/>

      <!-- SHAULA (λ) & LESATH (υ) Twin Stinger -->
      <circle cx="774" cy="106" r="14" fill="url(#c3d-core)" class="tw" style="animation-delay:0.7s"/>
      <path d="M 774 96 L 775.4 104.6 L 784 106 L 775.4 107.4 L 774 116 L 772.6 107.4 L 764 106 L 772.6 104.6 Z" fill="#ffffff"/>
      <circle cx="774" cy="106" r="3.8" fill="#ffffff"/>
      <circle cx="762" cy="112" r="2.5" fill="#fecdd3" class="tw"/>

      <!-- Celestial Labels -->
      <text x="562" y="102" class="sky-lbl">ANTARES · α SCORPII</text>
      <text x="794" y="96" class="sky-sub">SHAULA · λ</text>
      <text x="412" y="74" class="sky-sub">GRAFFIAS · β</text>
    </g>

    <!-- 3D Isometric Crystal Contribution Pillars (shifted slightly lower for sky headroom) -->
    <g transform="translate(0, 28)">
      {"".join(pillars_svg)}
      {const_path_svg}
      {"".join(const_nodes_svg)}
    </g>

    <!-- Bottom Legend -->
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


def generate_terminal_writing_svg(blog_items):
    """Unified 1000x286 dark-neon dual card: Neofetch Terminal (left) + Latest Writing (right)."""
    import html as _h
    try:
        user = github_get(f"users/{USERNAME}")
        repos = github_get(f"users/{USERNAME}/repos?per_page=100")
        repo_count = user.get("public_repos", len(repos))
        star_count = sum(r.get("stargazers_count", 0) for r in repos)
    except Exception:
        repo_count, star_count = 77, 198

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
      .blink {{ animation: tb 1s step-end infinite; }}
      @keyframes tb {{ 0%,50% {{ opacity:1; }} 51%,100% {{ opacity:0; }} }}
      .dot {{ animation: dp 2.2s ease-in-out infinite; }}
      @keyframes dp {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.25; }} }}
    </style>
  </defs>

  <!-- Left: Neofetch Terminal -->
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

  <!-- Right: Latest Writing (RSS) with Subtle Cosmic Constellation Backdrop -->
  <rect x="509.5" y="0.5" width="490" height="285" rx="14" fill="url(#tw-bg)" stroke="#27272a"/>
  <g opacity="0.55">
    <path d="M 886 68 L 916 96 L 948 86 L 966 122 L 942 158 L 968 192 L 938 228" fill="none" stroke="#fb7185" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="3 4"/>
    <circle cx="886" cy="68" r="2" fill="#d8b4fe" class="dot"/>
    <circle cx="916" cy="96" r="2.6" fill="#ffffff" class="dot" style="animation-delay:0.6s"/>
    <circle cx="948" cy="86" r="2" fill="#fda4af" class="dot" style="animation-delay:1.1s"/>
    <circle cx="966" cy="122" r="2.4" fill="#67e8f9" class="dot" style="animation-delay:0.3s"/>
    <circle cx="942" cy="158" r="2.2" fill="#ffffff" class="dot" style="animation-delay:0.9s"/>
    <circle cx="968" cy="192" r="2.4" fill="#fda4af" class="dot" style="animation-delay:1.4s"/>
    <path d="M 938 218 L 939.2 226.8 L 948 228 L 939.2 229.2 L 938 238 L 936.8 229.2 L 928 228 L 936.8 226.8 Z" fill="#ffffff" class="dot"/>
  </g>
  <circle cx="536" cy="30" r="3.2" fill="#f43f5e" class="dot"/>
  <text x="548" y="34" class="hdr">LATEST WRITING · SHU560.CN · ♏</text>
  <line x1="530" y1="48" x2="978" y2="48" stroke="#18181b"/>
  {"".join(post_rows)}
  <text x="536" y="266" class="sub">AUTO-SYNCED EVERY 6H VIA RSS · CLICK CARD TO READ ↗</text>
</svg>
"""
    with open("assets/terminal-writing.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def generate_activity_now_svg(events_data):
    """Unified 1000x226 dark-neon dual card: Recent Activity (left) + Now & Philosophy (right)."""
    import html as _h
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
        ("03", "打造低延迟、极简审美的 多模态交互产品"),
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
      .dot {{ animation: dp 2.2s ease-in-out infinite; }}
      @keyframes dp {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.25; }} }}
    </style>
  </defs>

  <!-- Left: Recent Activity -->
  <rect x="0.5" y="0.5" width="490" height="225" rx="14" fill="url(#an-bg)" stroke="#27272a"/>
  <circle cx="24" cy="30" r="3.2" fill="#06b6d4" class="dot"/>
  <text x="36" y="34" class="hdr">RECENT ACTIVITY</text>
  <g opacity="0.7">
    <line x1="424" y1="24" x2="444" y2="32" stroke="#06b6d4" stroke-opacity="0.45" stroke-width="1"/>
    <line x1="444" y1="32" x2="462" y2="22" stroke="#fb7185" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="424" cy="24" r="1.8" fill="#67e8f9" class="dot"/>
    <circle cx="444" cy="32" r="2.2" fill="#ffffff" class="dot" style="animation-delay:0.5s"/>
    <circle cx="462" cy="22" r="1.8" fill="#fda4af" class="dot" style="animation-delay:1s"/>
  </g>
  <line x1="20" y1="48" x2="470" y2="48" stroke="#18181b"/>
  {"".join(act_rows)}

  <!-- Right: Now & Philosophy -->
  <rect x="509.5" y="0.5" width="490" height="225" rx="14" fill="url(#an-bg)" stroke="#27272a"/>
  <circle cx="536" cy="30" r="3.2" fill="#a855f7" class="dot" style="animation-delay:0.6s"/>
  <text x="548" y="34" class="hdr">NOW &amp; PHILOSOPHY</text>
  <g opacity="0.75">
    <path d="M 962 18 L 963.2 24.8 L 970 26 L 963.2 27.2 L 962 34 L 960.8 27.2 L 954 26 L 960.8 24.8 Z" fill="#d8b4fe" class="dot"/>
    <circle cx="942" cy="30" r="1.8" fill="#fda4af" class="dot" style="animation-delay:0.8s"/>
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

    update_terminal_svg()
    generate_contribution_pulse_svg()
    generate_github_telemetry_svg()
    generate_hero_stats_svg(generate_oss_contributions_svg())
    generate_project_cards()
    generate_terminal_writing_svg(blog_items)
    generate_activity_now_svg(events_data)
    generate_3d_constellation_svg()

if __name__ == "__main__":
    main()
