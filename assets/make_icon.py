"""Generate the Preflight icon.

This is a build-time helper only. It uses Pillow and is never imported by
Preflight itself. Run: python assets/make_icon.py

Produces assets/icon.png and assets/icon.ico from the SVG design in
assets/icon.svg.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SIZE = 1024

# Colours matching assets/icon.svg
NAVY_START = (37, 99, 235, 255)    # #2563eb
NAVY_END = (30, 64, 175, 255)      # #1e40af
WHITE = (255, 255, 255, 255)
BG = (248, 250, 252, 255)          # #f8fafc


def build() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), BG)

    draw = ImageDraw.Draw(image)

    # Background circle.
    draw.ellipse((24, 24, SIZE - 25, SIZE - 25), fill=BG)

    # Gradient shield body.
    shield = [
        (SIZE * 0.50, SIZE * 0.235),
        (SIZE * 0.80, SIZE * 0.43),
        (SIZE * 0.79, SIZE * 0.76),
        (SIZE * 0.50, SIZE * 0.86),
        (SIZE * 0.21, SIZE * 0.76),
        (SIZE * 0.20, SIZE * 0.43),
    ]

    # Build gradient shield as vertical bands composited onto a shield mask.
    mask = Image.new("L", (SIZE, SIZE), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.polygon(shield, fill=255)

    gradient = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    grad_draw = ImageDraw.Draw(gradient)
    for y in range(SIZE):
        t = y / (SIZE - 1)
        r = int(NAVY_START[0] + (NAVY_END[0] - NAVY_START[0]) * t)
        g = int(NAVY_START[1] + (NAVY_END[1] - NAVY_START[1]) * t)
        b = int(NAVY_START[2] + (NAVY_END[2] - NAVY_START[2]) * t)
        grad_draw.line((0, y, SIZE, y), fill=(r, g, b, 255))

    shield_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shield_layer.paste(gradient, (0, 0), mask)
    image.alpha_composite(shield_layer)

    # Inner highlight on shield.
    inner_mask = Image.new("L", (SIZE, SIZE), 0)
    inner_draw = ImageDraw.Draw(inner_mask)
    inner_shield = [(x * 0.92 + SIZE * 0.04, y * 0.92 + SIZE * 0.04) for x, y in shield]
    inner_draw.polygon(inner_shield, fill=255)

    highlight = Image.new("RGBA", (SIZE, SIZE), WHITE)
    highlight_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    highlight_layer.paste(highlight, (0, 0), inner_mask)
    # Reduce opacity for subtle effect.
    highlight_layer = Image.blend(
        Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)),
        highlight_layer,
        0.14,
    )
    image.alpha_composite(highlight_layer)

    # Wing lines (subtle).
    wing_left = [
        (SIZE * 0.215, SIZE * 0.45),
        (SIZE * 0.275, SIZE * 0.39),
        (SIZE * 0.355, SIZE * 0.43),
    ]
    wing_right = [
        (SIZE * 0.785, SIZE * 0.45),
        (SIZE * 0.725, SIZE * 0.39),
        (SIZE * 0.645, SIZE * 0.43),
    ]

    wing_mask = Image.new("L", (SIZE, SIZE), 0)
    wing_draw = ImageDraw.Draw(wing_mask)
    wing_draw.line(wing_left, fill=255, width=34)
    wing_draw.line(wing_right, fill=255, width=34)

    wing_layer = Image.new("RGBA", (SIZE, SIZE), WHITE)
    wing_comp = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    wing_comp.paste(wing_layer, (0, 0), wing_mask)
    wing_comp = Image.blend(
        Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)),
        wing_comp,
        0.30,
    )
    image.alpha_composite(wing_comp)

    # Check mark (thick, rounded).
    check_points = [
        (int(SIZE * 0.355), int(SIZE * 0.53)),
        (int(SIZE * 0.475), int(SIZE * 0.64)),
        (int(SIZE * 0.675), int(SIZE * 0.42)),
    ]
    check_mask = Image.new("L", (SIZE, SIZE), 0)
    check_draw = ImageDraw.Draw(check_mask)
    check_draw.line(check_points, fill=255, width=130, joint="curve")
    for x, y in check_points:
        check_draw.ellipse((x - 65, y - 65, x + 65, y + 65), fill=255)

    check_layer = Image.new("RGBA", (SIZE, SIZE), WHITE)
    check_comp = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    check_comp.paste(check_layer, (0, 0), check_mask)
    image.alpha_composite(check_comp)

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
