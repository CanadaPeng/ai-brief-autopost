"""Draw the 1080x1350 carousel slides with Pillow."""
import hashlib
import io
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import config

W, H = config.W, config.H
M = 72  # side margin
WHITE = (255, 255, 255)
SOFT = (210, 216, 228)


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


def generated_background(seed_text):
    """Abstract dark 'tech' background, unique per story. No copyright issues."""
    rnd = random.Random(hashlib.md5(seed_text.encode()).hexdigest())
    palettes = [
        [(10, 14, 40), (34, 60, 160), (120, 70, 220)],
        [(6, 20, 30), (0, 110, 140), (40, 200, 190)],
        [(20, 8, 34), (110, 30, 140), (240, 90, 140)],
        [(8, 12, 24), (30, 80, 200), (60, 190, 255)],
    ]
    base, mid, glow = rnd.choice(palettes)
    img = Image.new("RGB", (W, H), base)
    layer = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(layer)
    for _ in range(5):
        r = rnd.randint(260, 620)
        x, y = rnd.randint(-100, W + 100), rnd.randint(-100, int(H * 0.75))
        d.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice([mid, glow]))
    layer = layer.filter(ImageFilter.GaussianBlur(160))
    img = Image.blend(img, layer, 0.85)
    # subtle grid + nodes for a "network" feel
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    for x in range(0, W, 60):
        od.line([(x, 0), (x, H)], fill=(255, 255, 255, 14))
    for y in range(0, H, 60):
        od.line([(0, y), (W, y)], fill=(255, 255, 255, 14))
    pts = [(rnd.randint(0, W), rnd.randint(0, int(H * 0.7))) for _ in range(28)]
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            if math.dist(p, q) < 230:
                od.line([p, q], fill=(255, 255, 255, 40), width=2)
        od.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=(255, 255, 255, 120))
    img = Image.alpha_composite(img.convert("RGBA"), over)
    return img.convert("RGB")


def photo_background(image_bytes):
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    if min(img.size) < 400:
        raise ValueError("image too small")
    return ImageOps.fit(img, (W, H), method=Image.LANCZOS, centering=(0.5, 0.4))


def bottom_gradient(img, start=0.35, max_alpha=245):
    """Dark gradient fading up from the bottom so white text stays readable."""
    grad = Image.new("L", (1, H), 0)
    s = int(H * start)
    for y in range(s, H):
        t = (y - s) / (H - s)
        grad.putpixel((0, y), int(max_alpha * (t ** 0.9)))
    grad = grad.resize((W, H))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    return Image.composite(black, img, grad)


def top_shade(img, height=260, max_alpha=150):
    grad = Image.new("L", (1, H), 0)
    for y in range(height):
        grad.putpixel((0, y), int(max_alpha * (1 - y / height)))
    grad = grad.resize((W, H))
    return Image.composite(Image.new("RGB", (W, H)), img, grad)


def draw_header(d):
    d.text((M, 64), "AI TREND", font=font("Inter-Bold.otf", 30), fill=WHITE)
    f = font("Inter-SemiBold.otf", 28)
    d.text((W - M - d.textlength(config.HANDLE, font=f), 66), config.HANDLE, font=f, fill=SOFT)


def pill(d, x, y, text):
    f = font("Inter-Bold.otf", 28)
    tw = d.textlength(text, font=f)
    h = 54
    d.rounded_rectangle([x, y, x + tw + 48, y + h], radius=h // 2, fill=config.ACCENT)
    d.text((x + 24, y + h / 2), text, font=f, fill=WHITE, anchor="lm")
    return h


def cover(post, bg, credit=None):
    img = top_shade(bottom_gradient(bg))
    d = ImageDraw.Draw(img)
    draw_header(d)

    size = 104
    while True:
        f = font("InterDisplay-ExtraBold.otf", size)
        lines = wrap(d, post["headline"], f, W - 2 * M)
        if len(lines) <= 4 or size <= 72:
            break
        size -= 6
    lh = int(size * 1.08)
    footer_y = H - 70
    text_bottom = footer_y - 50
    y = text_bottom - lh * len(lines)
    pill(d, M, y - 54 - 34, post["category"].upper())
    for line in lines:
        d.text((M, y), line, font=f, fill=WHITE)
        y += lh

    small = font("Inter-Medium.otf", 24)
    if credit:
        d.text((M, footer_y), credit, font=small, fill=(170, 176, 190))
    swipe = "Swipe →"
    d.text((W - M - d.textlength(swipe, font=small), footer_y), swipe, font=small, fill=SOFT)
    return img


def inner_bg(bg):
    img = bg.filter(ImageFilter.GaussianBlur(40))
    return Image.blend(img, Image.new("RGB", (W, H), (6, 8, 16)), 0.78)


def points_slide(post, bg, page, total):
    img = inner_bg(bg)
    d = ImageDraw.Draw(img)
    draw_header(d)
    d.text((M, 230), "KEY POINTS", font=font("Inter-Bold.otf", 34), fill=config.ACCENT)
    f = font("InterDisplay-Bold.otf", 52)
    num = font("InterDisplay-ExtraBold.otf", 64)
    y = 330
    for i, p in enumerate(post["points"], 1):
        d.text((M, y - 6), f"{i}", font=num, fill=config.ACCENT)
        lines = wrap(d, p, f, W - 2 * M - 90)
        for line in lines:
            d.text((M + 90, y), line, font=f, fill=WHITE)
            y += 66
        y += 60
    footer(d, page, total)
    return img


def why_slide(post, bg, source, page, total):
    img = inner_bg(bg)
    d = ImageDraw.Draw(img)
    draw_header(d)
    d.text((M, 230), "WHY IT MATTERS", font=font("Inter-Bold.otf", 34), fill=config.ACCENT)
    f = font("InterDisplay-Bold.otf", 58)
    y = 330
    for line in wrap(d, post["why_it_matters"], f, W - 2 * M):
        d.text((M, y), line, font=f, fill=WHITE)
        y += 74
    s = font("Inter-Medium.otf", 30)
    d.text((M, H - 300), f"Source: {source}", font=s, fill=SOFT)
    d.line([(M, H - 240), (W - M, H - 240)], fill=(70, 74, 86), width=2)
    d.text((M, H - 210), f"Follow {config.HANDLE}", font=font("Inter-Bold.otf", 36), fill=WHITE)
    d.text((M, H - 160), "One card. One story. Zero noise.", font=s, fill=SOFT)
    footer(d, page, total)
    return img


def footer(d, page, total):
    f = font("Inter-Medium.otf", 24)
    t = f"{page}/{total}"
    d.text((W - M - d.textlength(t, font=f), H - 70), t, font=f, fill=(150, 156, 170))


def render_all(post, image_bytes, credit, source_label):
    """Return list of PIL images: cover, key points, why it matters."""
    bg = None
    if image_bytes:
        try:
            bg = photo_background(image_bytes)
        except Exception as e:
            print(f"[render] photo unusable ({e}); using generated background")
            credit = None
    if bg is None:
        bg = generated_background(post["headline"])
    return [
        cover(post, bg, credit),
        points_slide(post, bg, 2, 3),
        why_slide(post, bg, source_label, 3, 3),
    ]
