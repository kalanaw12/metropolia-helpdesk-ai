"""Draw the app icons for the PWA manifest (a speech bubble, not Metropolia's logo).

    python scripts/make_icons.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "app" / "static" / "icons"
ORANGE = (255, 80, 0)
INK = (17, 17, 17)
WHITE = (255, 255, 255)


def draw(size, maskable=False):
    scale = 4  # draw large, then shrink for smooth edges
    s = size * scale
    img = Image.new("RGBA", (s, s), ORANGE + (255,))
    d = ImageDraw.Draw(img)
    if not maskable:
        # Rounded square on a transparent ground for the normal icon.
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22), fill=ORANGE)
    # Maskable icons keep the mark inside the central 80 % safe zone.
    pad = s * (0.27 if maskable else 0.22)
    box = [pad, pad, s - pad, s - pad * 1.25]
    d.rounded_rectangle(box, radius=int(s * 0.12), fill=WHITE)
    # Tail of the bubble
    x0, y1 = box[0] + (box[2] - box[0]) * 0.22, box[3]
    d.polygon([(x0, y1 - 2), (x0 + s * 0.13, y1 - 2), (x0 - s * 0.02, y1 + s * 0.12)], fill=WHITE)
    # Three dots
    cy = (box[1] + box[3]) / 2
    r = s * 0.045
    for i in (-1, 0, 1):
        cx = (box[0] + box[2]) / 2 + i * s * 0.14
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=INK)
    return img.resize((size, size), Image.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    draw(192).save(OUT / "icon-192.png")
    draw(512).save(OUT / "icon-512.png")
    draw(512, maskable=True).save(OUT / "icon-maskable-512.png")
    draw(180, maskable=True).convert("RGB").save(OUT / "apple-touch-icon.png")
    draw(32).save(OUT / "favicon-32.png")
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
