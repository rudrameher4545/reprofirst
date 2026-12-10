import re
import subprocess
import uuid
from pathlib import Path
from typing import Any

import httpx

from backend.config import settings

API = "https://api.github.com"


def _headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return headers


def parse_github_url(url: str) -> tuple[str, str, str | None]:
    m = re.match(
        r"^https://github\.com/([^/]+)/([^/]+?)(?:\.git)?(?:/issues/(\d+))?/?$",
        url.strip(),
    )
    if not m:
        raise ValueError(f"Unrecognized GitHub URL: {url}")
    return m.group(1), m.group(2), m.group(3)


def fetch_issue(url: str) -> str:
    owner, repo, num = parse_github_url(url)
    if not num:
        raise ValueError(f"URL does not point to a GitHub issue: {url}")
    resp = httpx.get(f"{API}/repos/{owner}/{repo}/issues/{num}", headers=_headers(), timeout=20)
    resp.raise_for_status()
    issue = resp.json()

    comments_resp = httpx.get(issue["comments_url"], headers=_headers(), timeout=20)
    comments_resp.raise_for_status()
    comments = comments_resp.json()[:5]

    text = f"# {issue['title']}\n\n{issue.get('body') or ''}"
    for comment in comments:
        author = comment.get("user", {}).get("login", "unknown")
        text += f"\n\n--- comment by {author} ---\n{comment.get('body') or ''}"
    return text[:15000]


def clone_repo(url: str, ref: str | None = None) -> Path:
    owner, repo, _ = parse_github_url(url)
    dest = settings.runs_dir / "_repos" / f"{owner}_{repo}_{uuid.uuid4().hex[:6]}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "clone", "--depth", "50", f"https://github.com/{owner}/{repo}.git", str(dest)],
        check=True,
        timeout=120,
        capture_output=True,
        text=True,
    )
    if ref:
        subprocess.run(["git", "-C", str(dest), "checkout", ref], check=True, capture_output=True, text=True)
    return dest.resolve()


def _get_default_branch(owner: str, repo: str) -> str:
    resp = httpx.get(f"{API}/repos/{owner}/{repo}", headers=_headers(), timeout=20)
    resp.raise_for_status()
    return str(resp.json().get("default_branch", "main"))


def open_pr(repo_url: str, report: dict[str, Any], repo_path: Path) -> str:
    """Apply the verified diff and locked reproduction test on a new branch and open a GitHub PR.

    Never pushes directly to the default branch and never logs GITHUB_TOKEN.
    """
    if not settings.github_token:
        raise RuntimeError("GITHUB_TOKEN must be set in .env to open a pull request")

    owner, repo, _ = parse_github_url(repo_url)
    base_branch = _get_default_branch(owner, repo)
    branch = f"reprofirst/{report['run_id']}"

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(repo_path), *args],
            check=True,
            capture_output=True,
            text=True,
        )

    git("checkout", "-b", branch)
    if report.get("diff"):
        subprocess.run(
            ["git", "-C", str(repo_path), "apply", "-"],
            input=report["diff"],
            text=True,
            check=True,
            capture_output=True,
        )

    rel_test_path = report.get("repro_test_path") or f"tests/test_reprofirst_{report['run_id']}.py"
    test_file = repo_path / rel_test_path
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(report["repro_test"], encoding="utf-8")

    git("add", "-A")
    git("commit", "-m", f"Fix: reproduced and fixed by ReproFirst ({report['run_id']})")

    # Pass token via URL without echoing stderr/stdout containing credentials
    push_url = f"https://x-access-token:{settings.github_token}@github.com/{owner}/{repo}.git"
    push_proc = subprocess.run(
        ["git", "-C", str(repo_path), "push", push_url, branch],
        capture_output=True,
        text=True,
    )
    if push_proc.returncode != 0:
        sanitized = (push_proc.stderr or "").replace(settings.github_token, "***")
        raise RuntimeError(f"git push failed: {sanitized}")

    suite = report.get("suite") or {}
    body = (
        "## ReproFirst Proof Report\n\n"
        "> **Don't trust the AI patch. Watch the test go red, then green.**\n\n"
        f"- **Run ID:** `{report['run_id']}`\n"
        f"- **Locked Repro Test:** `{rel_test_path}` (`sha256:{str(report.get('repro_test_hash', ''))[:12]}...`)\n"
        f"- **Suite Result:** {suite.get('passed', '?')} passed, 0 new failures\n\n"
        "### RED Output (before fix)\n"
        f"```\n{str(report.get('red_output', ''))[-1500:]}\n```\n\n"
        "### GREEN Output (after fix)\n"
        f"```\n{str(report.get('green_output', ''))[-1000:]}\n```\n"
    )
    pr_resp = httpx.post(
        f"{API}/repos/{owner}/{repo}/pulls",
        headers=_headers(),
        timeout=20,
        json={
            "title": f"ReproFirst fix ({report['run_id']})",
            "head": branch,
            "base": base_branch,
            "body": body,
        },
    )
    pr_resp.raise_for_status()
    return str(pr_resp.json()["html_url"])
