"""Publish a saved draft to Instagram.

Usage:
    python -m autopost.publish <draft_id>     # publish drafts/<draft_id>
    python -m autopost.publish --check        # only test the Instagram login
"""
import json
import os
import sys
from datetime import datetime, timezone

from . import config, hosting
from .draft import load_history, save_history
from .instagram import Instagram


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: python -m autopost.publish <draft_id> | --check")
    ig = Instagram()
    if sys.argv[1] == "--check":
        me = ig.whoami()
        print(f"Instagram login OK: @{me.get('username')}")
        return

    draft_id = sys.argv[1].strip()
    folder = config.DRAFTS / draft_id
    meta_path = folder / "post.json"
    if not meta_path.exists():
        sys.exit(f"Draft not found: drafts/{draft_id}")
    meta = json.loads(meta_path.read_text())
    if meta.get("status") == "published":
        print(f"Already published: {meta.get('permalink')}")
        return

    urls = [hosting.public_url(draft_id, folder / name) for name in meta["files"]]
    media_id, link = ig.publish_carousel(urls, meta["full_caption"])

    meta.update(status="published", media_id=media_id, permalink=link,
                published_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    history = load_history()
    for h in history:
        if h.get("id") == draft_id:
            h["status"] = "published"
    save_history(history)

    print(f"Published: {link}")
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"permalink={link}\n")


if __name__ == "__main__":
    main()
