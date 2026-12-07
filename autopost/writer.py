"""Use Claude to pick today's story and write the card copy."""
import json
import os
import subprocess

import anthropic

from . import config

SYSTEM = f"""You are the editor of "{config.BRAND}" ({config.HANDLE}), an English Instagram account
for a global audience. Tagline: "{config.TAGLINE}"
Style: plain English, concrete facts and numbers, no hype, no emojis in headlines, never invent facts.
Only state what the source text supports."""

PICK_SCHEMA = {
    "type": "object",
    "properties": {
        "index": {"type": "integer"},
        "reason": {"type": "string"},
    },
    "required": ["index", "reason"],
    "additionalProperties": False,
}

POST_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "category": {"type": "string"},
        "summary_title": {"type": "string"},
        "summary": {"type": "string"},
        "points": {"type": "array", "items": {"type": "string"}},
        "why_it_matters": {"type": "string"},
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["headline", "category", "summary_title", "summary", "points", "why_it_matters", "caption", "hashtags"],
    "additionalProperties": False,
}


def _ask(prompt, schema, effort):
    # Claude subscription (CLAUDE_CODE_OAUTH_TOKEN) -> run Claude Code CLI.
    # Otherwise use the API key (ANTHROPIC_API_KEY) with the SDK.
    if os.getenv("CLAUDE_CODE_OAUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
        return _ask_cli(prompt, schema)
    return _ask_api(prompt, schema, effort)


def _ask_cli(prompt, schema):
    cmd = [
        "claude", "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(schema),
        "--system-prompt", SYSTEM,
        "--tools", "",
        "--model", config.LLM_MODEL,
    ]
    env = dict(os.environ)
    # setup-token output often wraps across lines; remove any whitespace from the copy.
    tok = "".join(env["CLAUDE_CODE_OAUTH_TOKEN"].split())
    env["CLAUDE_CODE_OAUTH_TOKEN"] = tok
    # Safe diagnostics only: format check and length, never the token itself.
    print(f"[writer] oauth token format ok={tok.startswith('sk-ant-oat')} length={len(tok)}")
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600, env=env)
    if proc.returncode != 0:
        raise RuntimeError(
            f"claude CLI failed (exit {proc.returncode}): {proc.stderr[-400:]} {proc.stdout[-800:]}"
        )
    out = json.loads(proc.stdout)
    data = out.get("structured_output")
    if data is None:
        text = out.get("result") or ""
        try:
            data = json.loads(text[text.find("{"): text.rfind("}") + 1])
        except ValueError:
            raise RuntimeError(
                f"claude CLI gave no JSON (reason={out.get('terminal_reason')}): {text[:300]}"
            ) from None
    u = out.get("usage", {})
    print(f"[writer] tokens in={u.get('input_tokens')} out={u.get('output_tokens')} (subscription)")
    return data


def _ask_api(prompt, schema, effort):
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    resp = client.beta.messages.create(
        model=config.LLM_MODEL,
        max_tokens=16000,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        # If the main model declines, the API retries on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request")
    text = next(b.text for b in resp.content if b.type == "text")
    u = resp.usage
    print(f"[writer] tokens in={u.input_tokens} out={u.output_tokens}")
    return json.loads(text)


def pick(candidates, recent_titles):
    lines = [
        f"[{i}] ({c['source']}{', official' if c['official'] else ''}) {c['title']} :: {c['summary'][:200]}"
        for i, c in enumerate(candidates)
    ]
    prompt = (
        "Pick the ONE article that makes the best single-story card today: real news (launch, "
        "release, research result, funding, policy), interesting to a broad global audience, "
        "with a concrete fact or number. Skip tutorials, event recaps, customer stories and "
        "anything that repeats a recently posted story. Strongly prefer official company sources "
        "(their own product/promo images can go on the cards); pick a news-outlet story only if it "
        "is clearly much bigger news.\n\n"
        "Recently posted (do not repeat):\n- " + "\n- ".join(recent_titles or ["(none)"]) +
        "\n\nCandidates:\n" + "\n".join(lines)
    )
    out = _ask(prompt, PICK_SCHEMA, "low")
    idx = out["index"]
    if not 0 <= idx < len(candidates):
        raise RuntimeError(f"Claude picked an invalid index {idx}")
    print(f"[writer] picked [{idx}] {candidates[idx]['title']} - {out['reason']}")
    return candidates[idx]


def write(item, article_text):
    prompt = f"""Write an Instagram carousel about this article.

Source: {item['source']}  URL: {item['url']}
Title: {item['title']}
Article text:
{article_text or item['summary']}

Rules:
- headline: 6-8 words, max 48 characters, fact- or number-led hook, Title Case not required,
  no clickbait, no trailing period. Example style: "OpenAI Cuts GPT Prices By 50%".
- category: 2 short uppercase tags joined by " | ", e.g. "AI TOOLS | CODE", "AI MODELS | OPEN SOURCE".
- summary_title: max 45 characters, a short line that sets up the story (page 2 title).
- summary: 1-2 short sentences, max 150 characters, what happened in plain words (page 2 text).
- points: exactly 3 key facts, each max 85 characters, one line each, no numbering.
- why_it_matters: 1-2 sentences, max 170 characters, for a non-expert.
- caption: Instagram caption, max 900 characters: first line = hook, then the 3 facts as short
  lines, then "Why it matters:" followed by the exact why_it_matters text, then "Source: {item['source']}". No hashtags in the caption.
- hashtags: 6-8 relevant hashtags, each starting with #."""
    post = _ask(prompt, POST_SCHEMA, "medium")
    post["points"] = post["points"][:3]
    return post
