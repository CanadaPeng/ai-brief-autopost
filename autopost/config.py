"""All settings in one place. Edit this file to change sources, brand or look."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
DRAFTS = ROOT / "drafts"
HISTORY = ROOT / "data" / "history.json"

BRAND = "AI News Daily Brief"
HANDLE = "@ai.in.brief"
TAGLINE = "AI news, made simple. One card. One story. Zero noise."

# News feeds. official=True means the article comes from the company itself,
# so its press image (og:image) may be used on the card with credit.
# For news outlets (official=False) we never reuse their photos; the card
# gets a generated background instead.
FEEDS = [
    {"name": "OpenAI", "url": "https://openai.com/news/rss.xml", "official": True},
    {"name": "Google", "url": "https://blog.google/technology/ai/rss/", "official": True},
    {"name": "Google DeepMind", "url": "https://deepmind.google/blog/rss.xml", "official": True},
    {"name": "NVIDIA", "url": "https://blogs.nvidia.com/feed/", "official": True},
    {"name": "Microsoft", "url": "https://blogs.microsoft.com/ai/feed/", "official": True},
    {"name": "Hugging Face", "url": "https://huggingface.co/blog/feed.xml", "official": True},
    {"name": "AWS", "url": "https://aws.amazon.com/blogs/machine-learning/feed/", "official": True},
    {"name": "TechCrunch", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "official": False},
    {"name": "The Verge", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "official": False},
]

# Company/press sites whose own images we may use (with credit). When a news-outlet
# article links to the company's own announcement, the card uses images from there.
OFFICIAL_DOMAINS = [
    "openai.com", "anthropic.com", "blog.google", "deepmind.google", "google.com",
    "nvidia.com", "microsoft.com", "huggingface.co", "aws.amazon.com", "aboutamazon.com",
    "meta.com", "about.fb.com", "apple.com", "blog.youtube", "x.ai", "mistral.ai",
    "samsung.com", "adobe.com", "notion.com", "linuxfoundation.org", "github.blog",
    "blogs.nvidia.com", "news.microsoft.com", "about.google", "perplexity.ai", "cohere.com", "amd.com", "intel.com", "ibm.com", "salesforce.com",
]

# Only consider articles newer than this many hours.
MAX_AGE_HOURS = int(os.getenv("MAX_AGE_HOURS", "48"))

# Claude model used to pick the story and write the copy.
LLM_MODEL = os.getenv("LLM_MODEL") or "claude-opus-5-5"

# Card look
W, H = 1080, 1350
ACCENT = (64, 156, 255)  # blue used for the pill and highlights
USER_AGENT = "Mozilla/5.0 (compatible; ai-brief-autopost/1.0)"
