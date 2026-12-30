"""Refresh index.html from the local Projects folder and GitHub.

For each project row: last date, last commit and logged-action count.
Public repos registered in ../project.json that have no row get one.

Only counts leave logger.json, never its text, and private repos are skipped.
Shows what would change; add --write to save. Needs Python 3.10+ and the gh CLI.
"""
import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

OWNER = "christopherwhull"
SITE = Path(__file__).resolve().parent.parent
# New rows go under "Other projects" unless the repo is listed here.
NOT_CODE = (".md", ".html", ".txt", ".png", ".jpg", ".svg", ".mp4", ".vsdx", ".vssx", ".drawio", ".pdf")
NETWORKING = {"iptv-skill", "nmap-troubleshooting"}
ROW = re.compile(r"    <tr>\n      <td>([\w.-]+)<br>.*?\n    </tr>", re.S)
TAIL = re.compile(r'      <td class="date">[^<]*</td><td>(?:(?!</td>).)*</td>\n      <td class="date">\d+</td>\n    </tr>$', re.S)


def gh(path, optional=False):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        if optional and "HTTP 404" in r.stderr:
            return None
        sys.exit(f"gh api {path} failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def utc(stamp):
    return f"{stamp[:10]} {stamp[11:16]} UTC"


def is_code(f):
    """True for script and config files: not docs, images, drawings or submodule links."""
    path = f["filename"]
    return not (path.startswith("docs/") or path.split("/")[-1] == "project.json" or path.lower().endswith(NOT_CODE)
                or "Subproject commit" in f.get("patch", ""))


def last_commit(name, code_only):
    commits = gh(f"repos/{OWNER}/{name}/commits?per_page=100")
    if code_only:
        for c in commits:
            files = gh(f"repos/{OWNER}/{name}/commits/{c['sha']}").get("files", [])
            if any(is_code(f) for f in files):
                return c
    return commits[0]


def first_commit(name):
    page, last = 1, None
    while commits := gh(f"repos/{OWNER}/{name}/commits?per_page=100&page={page}"):
        last, page = commits[-1], page + 1
    return last


def commit_link(name, c):
    sha, subject = c["sha"][:7], c["commit"]["message"].split("\n")[0]
    return (f'<a href="https://github.com/{OWNER}/{name}/commit/{sha}"><code>{sha}</code></a> '
            f"{html.escape(subject, quote=False)}")


def tail(repo, commit, count):
    return (f'      <td class="date">{utc(repo["pushed_at"])}</td><td>{commit_link(repo["name"], commit)}</td>\n'
            f'      <td class="date">{count}</td>\n    </tr>')


def new_row(repo, commit, count):
    name = repo["name"]
    pages = gh(f"repos/{OWNER}/{name}/pages", optional=True) if repo["has_pages"] else None
    url, text = (pages["html_url"], f"{name} site") if pages else (f"https://github.com/{OWNER}/{name}#readme", f"{name} README")
    return (f'    <tr>\n      <td>{name}<br><span class="tag">Public</span></td>\n'
            f'      <td class="docs"><a href="{url}">{text}</a></td>\n'
            f'      <td><a href="https://github.com/{OWNER}/{name}">github.com/<wbr>{OWNER}/<wbr>{name}</a></td>\n'
            f'      <td class="date">{utc(repo["created_at"])}</td><td>{commit_link(name, first_commit(name))}</td>\n'
            + tail(repo, commit, count))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--projects", type=Path, default=SITE.parent, help="folder holding project.json and logger.json")
    ap.add_argument("--write", action="store_true", help="save index.html")
    args = ap.parse_args()

    log = json.loads((args.projects / "logger.json").read_text(encoding="utf-8-sig"))["log"]
    entries = [f"{e.get('action', '')} {e.get('detail', '')}".lower() for e in log]
    registered = set()
    for p in json.loads((args.projects / "project.json").read_text(encoding="utf-8-sig"))["projects"]:
        registered |= {p["name"], (p.get("github_url") or "").rstrip("/").split("/")[-1]}
    repos = {r["name"]: r for r in gh(f"users/{OWNER}/repos?per_page=100") if not r["private"]}

    index = SITE / "index.html"
    raw = index.read_bytes().decode("utf-8")
    page = raw.replace("\r\n", "\n")
    split = page.index("<h2>Other projects</h2>")
    # Only the two project tables are refreshed; any later section is kept as is.
    end = page.find("<h2", split + 1)
    end = len(page) if end < 0 else end
    seen, changed = set(), []

    def refresh(m, code_only):
        name = m[1]
        seen.add(name)
        if name not in repos:
            print(f"WARNING {name}: no public repo found, row left alone")
            return m[0]
        new, n = TAIL.subn(lambda _: tail(repos[name], last_commit(name, code_only), count(name)), m[0])
        if n != 1:
            sys.exit(f"{name}: row layout not recognised")
        if new != m[0]:
            changed.append(name)
        return new

    def count(name):
        return sum(name.lower() in e for e in entries)

    parts = [ROW.sub(lambda m: refresh(m, True), page[:split]), ROW.sub(lambda m: refresh(m, False), page[split:end])]
    added = []
    for name, repo in sorted(repos.items()):
        if name in seen or name == SITE.name or name == f"{OWNER}.github.io":
            continue
        if name not in registered:
            print(f"NOTE {name}: public but not in project.json, no row added")
            continue
        i = 0 if name in NETWORKING else 1
        row = new_row(repo, last_commit(name, i == 0), count(name))
        parts[i] = re.sub(r"\s*</tbody>", lambda _: "\n" + row + "\n  </tbody>", parts[i], count=1)
        added.append(name)

    out = "".join(parts) + page[end:]
    print("Changed:", ", ".join(changed) or "none")
    print("Added:", ", ".join(added) or "none")
    if args.write and out != page:
        index.write_bytes((out.replace("\n", "\r\n") if "\r\n" in raw else out).encode("utf-8"))
        print("Saved index.html")


if __name__ == "__main__":
    main()
