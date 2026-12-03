"""Generate the Preflight icon.

This is a build-time helper only. It uses Pillow and is never imported by
Preflight itself. Run: python assets/make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SIZE = 1024


def build() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))

    # Deep navy rounded square with a vertical gradient.
    mask = Image.new("L", (SIZE, SIZE), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=224, fill=255)

    gradient = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    gradient_draw = ImageDraw.Draw(gradient)
    for y in range(SIZE):
        t = y / (SIZE - 1)
        colour = (
            int(9 + 20 * t),
            int(28 + 44 * t),
            int(49 + 62 * t),
            255,
        )
        gradient_draw.line((0, y, SIZE, y), fill=colour)
    image.paste(gradient, (0, 0), mask)

    draw = ImageDraw.Draw(image)

    # Teal frame.
    draw.rounded_rectangle(
        (72, 72, SIZE - 73, SIZE - 73),
        radius=184,
        outline=(45, 212, 191, 255),
        width=26,
    )

    # Shield.
    shield = [
        (SIZE * 0.50, SIZE * 0.20),
        (SIZE * 0.78, SIZE * 0.31),
        (SIZE * 0.76, SIZE * 0.60),
        (SIZE * 0.50, SIZE * 0.83),
        (SIZE * 0.24, SIZE * 0.60),
        (SIZE * 0.22, SIZE * 0.31),
    ]
    draw.polygon(shield, fill=(45, 212, 191, 255))

    centre = SIZE / 2
    inner = [(centre + (x - centre) * 0.86, centre + (y - centre) * 0.86) for x, y in shield]
    draw.polygon(inner, fill=(16, 185, 129, 255))

    # Check mark with rounded ends.
    points = [
        (int(SIZE * 0.36), int(SIZE * 0.51)),
        (int(SIZE * 0.47), int(SIZE * 0.62)),
        (int(SIZE * 0.67), int(SIZE * 0.39)),
    ]
    draw.line(points, fill=(255, 255, 255, 255), width=66, joint="curve")
    for x, y in points:
        draw.ellipse((x - 33, y - 33, x + 33, y + 33), fill=(255, 255, 255, 255))

    return image.resize((256, 256), Image.Resampling.LANCZOS)


def main() -> None:
    icon = build()
    png_path = ROOT / "icon.png"
    ico_path = ROOT / "icon.ico"
    icon.save(png_path, format="PNG")
    icon.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Wrote {png_path}")
    print(f"Wrote {ico_path}")


if __name__ == "__main__":
    main()
