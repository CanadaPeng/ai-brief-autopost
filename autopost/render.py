"""Draw the 1080x1350 carousel slides with Pillow.

Slides:
  1. Cover          - full photo, dark gradient from the bottom, category pill + big headline
  2. Summary        - full photo, dark gradient, short title + 1-2 lines low on the page
  3. Key points     - photo on top, 3 points below
  4. Why it matters - photo on top, short explanation + source below
  5. Follow         - account promo page (always last)
"""
import hashlib
import io
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import config

W, H = config.W, config.H
M = 72  # side margin
TOP_PHOTO_H = 680  # photo height on slides 3-4
WHITE = (255, 255, 255)
SOFT = (205, 210, 222)
MUTED = (150, 156, 170)
PANEL = (10, 12, 20)
TOTAL = 5


def font(name, size):
    return ImageFont.truetype(str(config.FONTS / name), size)


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=fnt) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------- backgrounds ----------

def generated_background(seed_text, w=W, h=H):
    """Abstract dark 'tech' background, unique per seed. No copyright issues."""
    rnd = random.Random(hashlib.md5(seed_text.encode()).hexdigest())
    palettes = [
        [(10, 14, 40), (34, 60, 160), (120, 70, 220)],
        [(6, 20, 30), (0, 110, 140), (40, 200, 190)],
        [(20, 8, 34), (110, 30, 140), (240, 90, 140)],
        [(8, 12, 24), (30, 80, 200), (60, 190, 255)],
    ]
    base, mid, glow = rnd.choice(palettes)
    img = Image.new("RGB", (w, h), base)
    layer = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(layer)
    for _ in range(5):
        r = rnd.randint(260, 620)
        x, y = rnd.randint(-100, w + 100), rnd.randint(-100, int(h * 0.8))
        d.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice([mid, glow]))
    layer = layer.filter(ImageFilter.GaussianBlur(160))
    img = Image.blend(img, layer, 0.85)
    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    for x in range(0, w, 60):
        od.line([(x, 0), (x, h)], fill=(255, 255, 255, 14))
    for y in range(0, h, 60):
        od.line([(0, y), (w, y)], fill=(255, 255, 255, 14))
    pts = [(rnd.randint(0, w), rnd.randint(0, int(h * 0.8))) for _ in range(28)]
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            if math.dist(p, q) < 230:
                od.line([p, q], fill=(255, 255, 255, 40), width=2)
        od.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=(255, 255, 255, 120))
    return Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")


def load_photos(images_bytes):
    """Decode usable photos (big enough), keep order."""
    photos = []
    for b in images_bytes or []:
        try:
            img = Image.open(io.BytesIO(b)).convert("RGB")
            if min(img.size) >= 500:
                photos.append(img)
        except Exception:
            continue
    return photos


def text_amount(img):
    """Rough count of words printed on an image (needs the tesseract tool; 0 if missing)."""
    import shutil
    import subprocess
    import tempfile

    if not shutil.which("tesseract"):
        return 0
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        small = img.copy()
        small.thumbnail((1200, 1200))
        small.convert("L").save(f.name)
        out = subprocess.run(["tesseract", f.name, "-", "--psm", "11", "tsv"],
                             capture_output=True, text=True).stdout
    count = 0
    for row in out.splitlines()[1:]:
        cols = row.split("\t")
        # only confident, real-looking words (photo textures give low-confidence noise)
        if len(cols) == 12 and cols[11].isalpha() and len(cols[11]) >= 3 and float(cols[10]) >= 75:
            count += 1
    return count


def split_by_text(photos):
    """(clean photos, text-heavy photos). Text-heavy = title cards / ads with big words,
    which would clash with our headline on full-page slides."""
    clean, texty = [], []
    for p in photos:
        (texty if text_amount(p) >= 4 else clean).append(p)
    if texty:
        print(f"[render] {len(texty)} text-heavy image(s) kept for the top-photo slides")
    return clean, texty


MAX_USES = 2  # each photo may appear on at most 2 slides


def fit_photo(img, w, h, use):
    """First use: normal crop. Second use: a tighter, shifted crop so it looks different."""
    if use:
        zw, zh = int(img.width / 1.35), int(img.height / 1.35)
        left, top = int((img.width - zw) * 0.7), int((img.height - zh) * 0.35)
        img = img.crop((left, top, left + zw, top + zh))
    return ImageOps.fit(img, (w, h), method=Image.LANCZOS, centering=(0.5, 0.4))


def assign_photos(clean, texty):
    """Pick a photo index for each of the 4 story slides.
    slots: cover(full), summary(full), points(top), why(top).
    Full-page slides only take clean photos. A photo is used at most MAX_USES times
    and never on two slides in a row. None = use a generated background."""
    photos = clean + texty
    full_ok = list(range(len(clean)))
    top_ok = list(range(len(clean), len(photos))) + full_ok[2:] + full_ok[:2]
    uses = [0] * len(photos)
    picks, prev = [], None
    for allowed in (full_ok, full_ok, top_ok, top_ok):
        choice = None
        for want in range(MAX_USES):  # prefer unused photos, then a 2nd use
            for i in allowed:
                if uses[i] == want and i != prev:
                    choice = i
                    break
            if choice is not None:
                break
        if choice is not None:
            picks.append((choice, uses[choice]))
            uses[choice] += 1
        else:
            picks.append(None)
        prev = choice
    return photos, picks


def bottom_gradient(img, start=0.45, max_alpha=250):
    """Dark gradient fading up from the bottom so white text stays readable."""
    w, h = img.size
    grad = Image.new("L", (1, h), 0)
    s = int(h * start)
    for y in range(s, h):
        t = (y - s) / (h - s)
        grad.putpixel((0, y), int(max_alpha * min(1, t * 1.15) ** 1.1))
    grad = grad.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), PANEL), img, grad)


def top_shade(img, height=240, max_alpha=140):
    w, h = img.size
    grad = Image.new("L", (1, h), 0)
    for y in range(min(height, h)):
        grad.putpixel((0, y), int(max_alpha * (1 - y / height)))
    grad = grad.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h)), img, grad)


# ---------- shared bits ----------

def header(d):
    d.text((M, 64), "AI TREND", font=font("Inter-Bold.otf", 30), fill=WHITE)
    f = font("Inter-SemiBold.otf", 28)
    d.text((W - M - d.textlength(config.HANDLE, font=f), 66), config.HANDLE, font=f, fill=SOFT)


def pill(d, x, y, text):
    f = font("Inter-Bold.otf", 28)
    tw = d.textlength(text, font=f)
    h = 54
    d.rounded_rectangle([x, y, x + tw + 48, y + h], radius=h // 2, fill=config.ACCENT)
    d.text((x + 24, y + h / 2), text, font=f, fill=WHITE, anchor="lm")


def page_no(d, page):
    f = font("Inter-Medium.otf", 24)
    t = f"{page}/{TOTAL}"
    d.text((W - M - d.textlength(t, font=f), H - 66), t, font=f, fill=MUTED)


def fit_lines(d, text, name, size, min_size, max_lines, max_w):
    while True:
        f = font(name, size)
        lines = wrap(d, text, f, max_w)
        if len(lines) <= max_lines or size <= min_size:
            return f, lines, size
        size -= 4


# ---------- slides ----------

def cover(post, photo, credit=None):
    img = top_shade(bottom_gradient(photo, start=0.42))
    d = ImageDraw.Draw(img)
    header(d)
    f, lines, size = fit_lines(d, post["headline"], "InterDisplay-ExtraBold.otf", 104, 72, 3, W - 2 * M)
    lh = int(size * 1.08)
    footer_y = H - 66
    y = footer_y - 50 - lh * len(lines)
    pill(d, M, y - 54 - 30, post["category"].upper())
    for line in lines:
        d.text((M, y), line, font=f, fill=WHITE)
        y += lh
    small = font("Inter-Medium.otf", 24)
    if credit:
        d.text((M, footer_y), credit, font=small, fill=MUTED)
    swipe = "Swipe →"
    d.text((W - M - d.textlength(swipe, font=small), footer_y), swipe, font=small, fill=SOFT)
    return img


def summary_slide(post, photo):
    """Full photo, gradient, short title + 1-2 lines sitting low on the page."""
    img = top_shade(bottom_gradient(photo, start=0.5))
    d = ImageDraw.Draw(img)
    header(d)
    tf, tlines, tsize = fit_lines(d, post["summary_title"], "InterDisplay-Bold.otf", 56, 44, 2, W - 2 * M)
    bf = font("Inter-Medium.otf", 34)
    blines = wrap(d, post["summary"], bf, W - 2 * M)[:3]
    tlh = int(tsize * 1.15)
    y = H - 120 - (len(tlines) * tlh + 22 + len(blines) * 48)
    for line in tlines:
        d.text((M, y), line, font=tf, fill=WHITE)
        y += tlh
    y += 22
    for line in blines:
        d.text((M, y), line, font=bf, fill=SOFT)
        y += 48
    page_no(d, 2)
    return img


def split_slide(photo):
    """Photo on top that fades into the dark text panel below."""
    img = Image.new("RGB", (W, H), PANEL)
    img.paste(bottom_gradient(photo, start=0.5, max_alpha=255), (0, 0))
    return top_shade(img, height=200, max_alpha=120)


def points_slide(post, photo):
    img = split_slide(photo)
    d = ImageDraw.Draw(img)
    header(d)
    y = TOP_PHOTO_H + 10
    d.text((M, y), "WHAT'S NEW", font=font("Inter-Bold.otf", 30), fill=config.ACCENT)
    f = font("InterDisplay-Bold.otf", 42)
    num = font("InterDisplay-ExtraBold.otf", 46)
    y += 70
    for i, p in enumerate(post["points"], 1):
        d.text((M, y - 2), f"{i}", font=num, fill=config.ACCENT)
        for line in wrap(d, p, f, W - 2 * M - 70)[:3]:
            d.text((M + 70, y), line, font=f, fill=WHITE)
            y += 54
        y += 36
    page_no(d, 3)
    return img


def why_slide(post, photo, source):
    img = split_slide(photo)
    d = ImageDraw.Draw(img)
    header(d)
    y = TOP_PHOTO_H + 10
    d.text((M, y), "WHY IT MATTERS", font=font("Inter-Bold.otf", 30), fill=config.ACCENT)
    f, lines, size = fit_lines(d, post["why_it_matters"], "InterDisplay-Bold.otf", 48, 38, 5, W - 2 * M)
    y += 70
    for line in lines:
        d.text((M, y), line, font=f, fill=WHITE)
        y += int(size * 1.25)
    d.text((M, H - 66), f"Source: {source}", font=font("Inter-Medium.otf", 24), fill=MUTED)
    page_no(d, 4)
    return img


def follow_slide(photo):
    """Account promo page, always the last slide."""
    img = photo.filter(ImageFilter.GaussianBlur(28))
    img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), 0.72)
    d = ImageDraw.Draw(img)
    cy = H // 2
    d.text((W / 2, cy - 90), "AI IN BRIEF", font=font("InterDisplay-ExtraBold.otf", 96), fill=WHITE, anchor="mm")
    d.line([(W / 2 - 60, cy - 12), (W / 2 + 60, cy - 12)], fill=config.ACCENT, width=5)
    d.text((W / 2, cy + 50), f"Follow {config.HANDLE}", font=font("Inter-Bold.otf", 40), fill=WHITE, anchor="mm")
    sub = font("Inter-Medium.otf", 32)
    d.text((W / 2, cy + 112), "Daily AI news, made simple.", font=sub, fill=SOFT, anchor="mm")
    d.text((W / 2, cy + 158), "One card. One story. Zero noise.", font=sub, fill=SOFT, anchor="mm")
    page_no(d, 5)
    return img


def render_all(post, images_bytes, credit, source_label):
    """Return the 5 slides. images_bytes: list of photo bytes (may be empty)."""
    clean, texty = split_by_text(load_photos(images_bytes))
    if not clean and not texty:
        credit = None
    photos, picks = assign_photos(clean, texty)
    sizes = [(W, H), (W, H), (W, TOP_PHOTO_H), (W, TOP_PHOTO_H)]
    bgs = []
    for n, (pick, (w, h)) in enumerate(zip(picks, sizes)):
        if pick is None:
            bgs.append(generated_background(f"{post['headline']}-{n}", w, h))
        else:
            bgs.append(fit_photo(photos[pick[0]], w, h, pick[1]))
    print(f"[render] slide photos: {[p[0] if p else 'generated' for p in picks]}")
    return [
        cover(post, bgs[0], credit),
        summary_slide(post, bgs[1]),
        points_slide(post, bgs[2]),
        why_slide(post, bgs[3], source_label),
        follow_slide(generated_background("ai-in-brief-follow")),  # same brand page every time
    ]
