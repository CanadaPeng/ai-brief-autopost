"""Give each card a temporary public URL so Instagram can download it.

Why: Instagram's publishing API only accepts an image URL, not a file upload,
and this repository is private (its files are not publicly reachable).
Instagram copies the image when we create the post, so the URL only has to
live for a few minutes. We use a free temporary host whose files are deleted
automatically after 1 hour. The images end up public on Instagram anyway.
"""
import requests

from .config import USER_AGENT


def _litterbox(path):
    with open(path, "rb") as f:
        r = requests.post(
            "https://litterbox.catbox.moe/resources/internals/api.php",
            data={"reqtype": "fileupload", "time": "1h"},
            files={"fileToUpload": (path.name, f, "image/jpeg")},
            headers={"User-Agent": USER_AGENT},
            timeout=60,
        )
    r.raise_for_status()
    url = r.text.strip()
    if not url.startswith("https://"):
        raise RuntimeError("unexpected litterbox reply")
    return url


def _tmpfiles(path):
    with open(path, "rb") as f:
        r = requests.post(
            "https://tmpfiles.org/api/v1/upload",
            files={"file": (path.name, f, "image/jpeg")},
            headers={"User-Agent": USER_AGENT},
            timeout=60,
        )
    r.raise_for_status()
    url = r.json()["data"]["url"]  # page URL; /dl/ gives the raw file
    return url.replace("http://", "https://").replace("tmpfiles.org/", "tmpfiles.org/dl/", 1)


def _uguu(path):
    with open(path, "rb") as f:
        r = requests.post(
            "https://uguu.se/upload",
            files={"files[]": (path.name, f, "image/jpeg")},
            headers={"User-Agent": USER_AGENT},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()["files"][0]["url"]


def _reachable(url):
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
        return r.ok and r.headers.get("Content-Type", "").startswith("image/")
    except requests.RequestException:
        return False


def upload(path):
    for host in (_litterbox, _uguu, _tmpfiles):
        try:
            url = host(path)
            if _reachable(url):
                print(f"[hosting] {path.name} -> {host.__name__.strip('_')}")
                return url
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", "")
            print(f"[hosting] {host.__name__.strip('_')} failed: {type(e).__name__} {code} {str(e)[:120]}")
    raise RuntimeError(f"Could not host {path.name}")
