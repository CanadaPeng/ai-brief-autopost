"""Give each card a public URL so Instagram can download it.

Why: Instagram's publishing API only accepts an image URL (no file upload).
This repository is private, so its files are not reachable from outside.
Two supported setups (see README "이미지 호스팅"):

A) Make this repository public  -> cards are served from
   raw.githubusercontent.com/<this repo>/<branch>/drafts/<id>/<n>.jpg
   No extra settings needed. Secrets stay secret even in a public repo.

B) Keep this repo private and add a small PUBLIC image-only repository
   -> set variable IMAGE_REPO=<owner>/<name> and secret IMAGE_REPO_TOKEN
   (fine-grained token with Contents: read & write on that repo only).
"""
import base64
import os
import time

import requests

from .config import USER_AGENT


def _raw_url(repo, branch, path):
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"


def _push_to_image_repo(repo, token, path, dest):
    api = f"https://api.github.com/repos/{repo}"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    info = requests.get(api, headers=headers, timeout=30)
    if not info.ok:
        raise RuntimeError(f"cannot open IMAGE_REPO: HTTP {info.status_code}")
    branch = info.json().get("default_branch", "main")
    body = {"message": f"card {dest}", "content": base64.b64encode(path.read_bytes()).decode()}
    existing = requests.get(f"{api}/contents/{dest}", headers=headers, timeout=30)
    if existing.ok:
        body["sha"] = existing.json()["sha"]
    r = requests.put(f"{api}/contents/{dest}", headers=headers, json=body, timeout=60)
    if not r.ok:
        raise RuntimeError(f"image repo upload failed: HTTP {r.status_code}")
    return _raw_url(repo, branch, dest)


def _reachable(url, tries=6):
    for _ in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
            if r.ok and r.headers.get("Content-Type", "").startswith("image/"):
                return True
        except requests.RequestException:
            pass
        time.sleep(5)
    return False


def public_url(draft_id, path):
    image_repo = os.getenv("IMAGE_REPO", "").strip()
    if image_repo:
        token = os.environ["IMAGE_REPO_TOKEN"].strip()
        url = _push_to_image_repo(image_repo, token, path, f"cards/{draft_id}/{path.name}")
    else:
        repo = os.environ["GITHUB_REPOSITORY"]
        branch = os.getenv("DEFAULT_BRANCH", "main")
        url = _raw_url(repo, branch, f"drafts/{draft_id}/{path.name}")
    if not _reachable(url):
        raise RuntimeError(
            f"{path.name} is not publicly reachable. Make the repo public or set IMAGE_REPO "
            "(see README: 이미지 호스팅)."
        )
    print(f"[hosting] {path.name} -> {url}")
    return url
