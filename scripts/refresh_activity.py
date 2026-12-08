"""Refresh the recent activity block in README.md from public engineering repositories.

Uses only the Python standard library and the GitHub REST API. Reads GITHUB_TOKEN
from the environment when present and leaves README.md untouched on API errors or
empty results so scheduled runs never blank the profile page.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

START_MARKER = "<!-- ACTIVITY:START -->"
END_MARKER = "<!-- ACTIVITY:END -->"

# Skip profile repo, small utility bots, and unrelated storefront/alert repos so
# the feed highlights active public engineering work.
SKIP_NAME_SUBSTRINGS = ("-bot", "sms", "collection")
SKIP_DESC_SUBSTRINGS = ("ntfy", "phone drops", "sms drop")
BOT_LOGIN_SUFFIXES = ("[bot]",)
BOT_EXACT_LOGINS = frozenset({"github-actions[bot]", "dependabot[bot]", "renovate[bot]"})
SKIP_SUBJECT_PREFIXES = (
    "refresh recent activity",
    "merge pull request",
    "merge branch",
)


def _api_get(url: str, token: str | None, timeout: float = 15.0) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "kaleem-max-profile-activity/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extra_excluded_names() -> set[str]:
    raw = os.environ.get("ACTIVITY_EXCLUDE_REPOS", "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def _is_eligible_repo(repo: dict[str, Any], owner: str, extra_excluded: set[str]) -> bool:
    name = str(repo.get("name", "")).strip()
    low_name = name.lower()
    if not name or low_name == owner.lower() or low_name in extra_excluded:
        return False
    if repo.get("private") or repo.get("fork") or repo.get("archived") or repo.get("disabled"):
        return False
    if any(part in low_name for part in SKIP_NAME_SUBSTRINGS):
        return False
    desc = str(repo.get("description") or "").lower()
    if any(part in desc for part in SKIP_DESC_SUBSTRINGS):
        return False
    return True


def _is_bot_commit(commit: dict[str, Any], subject: str) -> bool:
    low_subj = subject.lower()
    if any(low_subj.startswith(prefix) for prefix in SKIP_SUBJECT_PREFIXES):
        return True

    author_obj = commit.get("author") or {}
    committer_obj = commit.get("committer") or {}
    git_author = (commit.get("commit") or {}).get("author") or {}

    logins = [
        str(author_obj.get("login") or "").lower(),
        str(committer_obj.get("login") or "").lower(),
    ]
    names = [str(git_author.get("name") or "").lower()]

    if author_obj.get("type") == "Bot" or committer_obj.get("type") == "Bot":
        return True
    for login in logins:
        if login in BOT_EXACT_LOGINS or any(login.endswith(suf) for suf in BOT_LOGIN_SUFFIXES):
            return True
    for name in names:
        if "[bot]" in name or name in {"github-actions", "dependabot"}:
            return True
    return False


def _format_short_date(iso_ts: str) -> tuple[dt.datetime, str]:
    parsed = dt.datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    utc_dt = parsed.astimezone(dt.timezone.utc)
    return utc_dt, f"{utc_dt.strftime('%b')} {utc_dt.day}"


def _clean_subject(message: str, max_len: int = 88) -> str:
    first_line = message.splitlines()[0].strip() if message else ""
    first_line = re.sub(r"\s+", " ", first_line)
    # Strip markdown link/control characters that could break bullet rendering.
    first_line = first_line.replace("[", "(").replace("]", ")")
    if len(first_line) > max_len:
        first_line = first_line[: max_len - 3].rstrip() + "..."
    return first_line


def fetch_recent_activity(
    owner: str,
    *,
    limit: int = 5,
    api_base: str = "https://api.github.com",
    token: str | None = None,
) -> list[str]:
    """Fetch up to `limit` recent non-bot commits/releases across eligible public repos."""
    extra_excluded = _extra_excluded_names()
    repos_url = f"{api_base.rstrip('/')}/users/{owner}/repos?type=owner&sort=pushed&per_page=30"
    repos = _api_get(repos_url, token)
    if not isinstance(repos, list):
        return []

    items: list[tuple[dt.datetime, str]] = []
    seen_urls: set[str] = set()

    for repo in repos:
        if not isinstance(repo, dict) or not _is_eligible_repo(repo, owner, extra_excluded):
            continue
        repo_name = str(repo["name"])

        # Collect published non-draft releases if any exist.
        rel_url = f"{api_base.rstrip('/')}/repos/{owner}/{repo_name}/releases?per_page=5"
        try:
            releases = _api_get(rel_url, token)
        except urllib.error.URLError:
            releases = []
        if isinstance(releases, list):
            for rel in releases:
                if not isinstance(rel, dict) or rel.get("draft"):
                    continue
                pub_at = rel.get("published_at") or rel.get("created_at")
                html_url = rel.get("html_url")
                tag_name = str(rel.get("tag_name") or "").strip()
                if not pub_at or not html_url or not tag_name or html_url in seen_urls:
                    continue
                when, label = _format_short_date(str(pub_at))
                seen_urls.add(str(html_url))
                items.append((when, f"- [{repo_name}]({html_url}): release {tag_name} ({label})"))

        # Collect recent commits on the default branch.
        commits_url = f"{api_base.rstrip('/')}/repos/{owner}/{repo_name}/commits?per_page=10"
        commits = _api_get(commits_url, token)
        if not isinstance(commits, list):
            continue
        for entry in commits:
            if not isinstance(entry, dict):
                continue
            sha = str(entry.get("sha") or "").strip()
            commit_obj = entry.get("commit") or {}
            subject = _clean_subject(str(commit_obj.get("message") or ""))
            if not sha or not subject or _is_bot_commit(entry, subject):
                continue
            date_str = (commit_obj.get("author") or {}).get("date") or (
                commit_obj.get("committer") or {}
            ).get("date")
            if not date_str:
                continue
            when, label = _format_short_date(str(date_str))
            commit_url = f"https://github.com/{owner}/{repo_name}/commit/{sha[:7]}"
            if commit_url in seen_urls:
                continue
            seen_urls.add(commit_url)
            items.append((when, f"- [{repo_name}]({commit_url}): {subject} ({label})"))

    items.sort(key=lambda pair: pair[0], reverse=True)
    return [line for _, line in items[:limit]]


def replace_activity_block(readme_text: str, lines: list[str]) -> str:
    """Replace only the text between START_MARKER and END_MARKER."""
    pattern = re.compile(
        rf"({re.escape(START_MARKER)})(.*?)({re.escape(END_MARKER)})",
        flags=re.DOTALL,
    )
    if not pattern.search(readme_text):
        raise ValueError("Activity markers not found in README.md.")
    body = "\n".join(lines)
    replacement = f"\\1\n{body}\n\\3"
    return pattern.sub(replacement, readme_text, count=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh recent activity lines in README.md.")
    parser.add_argument("--owner", default="kaleem-max", help="GitHub username to inspect.")
    parser.add_argument("--readme", default="README.md", help="Path to README.md.")
    parser.add_argument("--limit", type=int, default=5, help="Maximum activity bullets.")
    parser.add_argument(
        "--api-base",
        default="https://api.github.com",
        help="GitHub REST API base URL (overridable for testing).",
    )
    args = parser.parse_args(argv)

    readme_path = Path(args.readme)
    original = readme_path.read_text(encoding="utf-8")
    token = os.environ.get("GITHUB_TOKEN") or None

    try:
        lines = fetch_recent_activity(
            args.owner,
            limit=args.limit,
            api_base=args.api_base,
            token=token,
        )
    except Exception as exc:
        print(f"Activity refresh skipped due to API error: {exc}", file=sys.stderr)
        return 0

    if not lines:
        print("Activity refresh returned 0 items; keeping existing README block.", file=sys.stderr)
        return 0

    updated = replace_activity_block(original, lines)
    if updated != original:
        readme_path.write_text(updated, encoding="utf-8")
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
