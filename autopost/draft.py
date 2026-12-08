"""Create one draft post: pick news, write copy, render cards, save to drafts/<id>/.

Usage:
    python -m autopost.draft            # real run (needs ANTHROPIC_API_KEY)
    python -m autopost.draft --sample   # offline sample, for checking the design
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

from . import config, news, render

SAMPLE_POST = {
    "headline": "OpenAI Cuts API Prices By 50% For Developers",
    "category": "AI TOOLS | CODE",
    "summary_title": "Building with AI just got cheaper",
    "summary": "OpenAI halved prices on its most used API models today, "
               "the biggest price cut since the API launched.",
    "points": [
        "New pricing halves the cost of the most used API models",
        "Change applies to all existing accounts starting today",
        "Batch requests get an extra 25% discount on top",
    ],
    "why_it_matters": "Cheaper AI means more apps can afford to add smart features, "
                      "and small teams can now compete with big companies.",
    "caption": "OpenAI Cuts API Prices By 50%\n\n(sample caption)",
    "hashtags": ["#AI", "#OpenAI", "#AINews", "#Tech"],
}


def load_history():
    if config.HISTORY.exists():
        return json.loads(config.HISTORY.read_text())
    return []


def save_history(history):
    config.HISTORY.parent.mkdir(parents=True, exist_ok=True)
    config.HISTORY.write_text(json.dumps(history[-500:], indent=2, ensure_ascii=False) + "\n")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def build_caption(post, item, credit):
    parts = [post["caption"].strip()]
    extra = [f"Full story: {news.domain(item['url'])}"]
    if credit:
        extra.append(credit)
    parts.append("\n".join(extra))
    parts.append(" ".join(post["hashtags"][:8]))
    return "\n\n".join(parts)[:2150]


def write_review(folder, meta):
    """Markdown body for the GitHub review issue (images + caption)."""
    repo = os.getenv("GITHUB_REPOSITORY", "OWNER/REPO")
    branch = os.getenv("DEFAULT_BRANCH", "main")
    imgs = " ".join(
        f'<img src="https://github.com/{repo}/blob/{branch}/drafts/{meta["id"]}/{n}?raw=true" width="260">'
        for n in meta["files"]
    )
    caption = meta["full_caption"].replace("```", "'''")
    lines = [
        f"<!-- draft_id: {meta['id']} -->",
        imgs,
        "",
        f"**Source:** [{meta['source']}]({meta['url']}) · Image: {meta['image']}",
        "",
        "**Caption**",
        "```",
        caption,
        "```",
        "",
        "---",
        "✅ 게시하려면 이 이슈에 **`approved`** 라벨을 붙이세요.",
        "❌ 게시하지 않으려면 그냥 이슈를 닫으세요.",
    ]
    (folder / "review.md").write_text("\n".join(lines) + "\n")


def official_images(item, image_urls, links, want=4):
    """Copyright rule: only images published by the company itself.
    Official article -> its own images. News-outlet article -> images from the company
    announcement pages it links to. Gathers up to `want` usable photos from several pages.
    Returns (list of bytes, credit name)."""
    pages = [(item["url"], image_urls, links)] if item["official"] else []
    for link in links:
        _, urls, _ = news.article(link)
        pages.append((link, urls, []))
    images, seen, credit_from = [], set(), []
    for page, urls, _ in pages:
        got = 0
        for u in urls[:6]:
            if u in seen or len(images) >= want:
                continue
            seen.add(u)
            b = news.download_image(u)
            if b and render.load_photos([b]):
                images.append(b)
                got += 1
        if got:
            credit_from.append(item["source"] if page == item["url"] else news.domain(page))
        if len(images) >= want:
            break
    if images:
        print(f"[draft] {len(images)} image(s) from {', '.join(credit_from)}")
    return images, (credit_from[0] if credit_from else None)  # short credit: main source


def main():
    sample = "--sample" in sys.argv
    history = load_history()

    if sample:
        item = {"source": "OpenAI", "official": True, "title": "sample", "url": "https://openai.com/news/"}
        post = dict(SAMPLE_POST)
        # Placeholder photos for design checks only (never used for real posts).
        urls = [f"https://picsum.photos/seed/aibrief{i}/1200/1500" for i in range(1, 5)]
        images = [b for b in (news.download_image(u) for u in urls) if b]
    else:
        from . import writer

        seen = {h["url"] for h in history}
        candidates = news.collect(seen)
        if not candidates:
            print("No new articles found. Nothing to do.")
            return
        recent = [h["title"] for h in history[-20:]]
        item = writer.pick(candidates, recent)
        text, image_urls, links = news.article(item["url"])
        post = writer.write(item, text)
        images, image_source = official_images(item, image_urls, links)

    photos_used = len(render.load_photos(images))
    if sample:
        image_source = "placeholder"
    credit = f"Image: {image_source}" if photos_used else None
    slides = render.render_all(post, images, credit, f"{item['source']} · {news.domain(item['url'])}")

    now = datetime.now(timezone.utc)
    draft_id = f"{now:%Y%m%d-%H%M}-{slugify(post['headline'])}"
    if sample:
        draft_id = "sample"
    out = config.DRAFTS / draft_id
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for i, img in enumerate(slides, 1):
        name = f"{i}.jpg"
        img.save(out / name, "JPEG", quality=92)
        files.append(name)

    meta = {
        "id": draft_id,
        "created_utc": now.isoformat(timespec="seconds"),
        "status": "draft",
        "source": item["source"],
        "url": item["url"],
        "article_title": item["title"],
        "image": f"{photos_used} image(s) from {image_source}" if photos_used else "generated background",
        "files": files,
        **post,
        "full_caption": build_caption(post, item, credit),
    }
    (out / "post.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    write_review(out, meta)

    if not sample:
        history.append({"url": item["url"], "title": post["headline"], "id": draft_id, "status": "draft"})
        save_history(history)

    print(f"Draft saved: drafts/{draft_id}")
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"draft_id={draft_id}\n")


if __name__ == "__main__":
    main()
