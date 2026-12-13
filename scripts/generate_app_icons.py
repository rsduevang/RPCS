"""Generate platform icons from the RPCS music-mark artwork."""

from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "assets"
ICONSET_DIR = ASSET_DIR / "rpcs.iconset"
BLUE = "#3b82f6"
WHITE = "#f7fbff"


def make_icon(size: int) -> Image.Image:
    scale = size / 40
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=round(12 * scale), fill=BLUE)
    width = max(1, round(2.4 * scale))

    # Match the blue tile and white music note used by the web app mark.
    draw.line(
        [
            (8 * scale, 14 * scale),
            (10.2 * scale, 11.7 * scale),
            (12.5 * scale, 10.8 * scale),
            (15.5 * scale, 10.6 * scale),
        ],
        fill=WHITE,
        width=max(1, round(2 * scale)),
        joint="curve",
    )
    draw.line([(22 * scale, 8 * scale), (22 * scale, 25 * scale)], fill=WHITE, width=width)
    draw.line([(22 * scale, 11 * scale), (31 * scale, 9 * scale), (31 * scale, 23 * scale)], fill=WHITE, width=width)
    draw.ellipse((12.3 * scale, 23.5 * scale, 22.7 * scale, 30.5 * scale), fill=WHITE)
    draw.ellipse((22.3 * scale, 21 * scale, 32.7 * scale, 28 * scale), fill=WHITE)
    return image


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    make_icon(512).save(ASSET_DIR / "rpcs.png", optimize=True)
    make_icon(1024).save(
        ASSET_DIR / "rpcs.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    ICONSET_DIR.mkdir(parents=True, exist_ok=True)
    iconset_sizes = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    for filename, size in iconset_sizes.items():
        make_icon(size).save(ICONSET_DIR / filename, optimize=True)


if __name__ == "__main__":
    main()
