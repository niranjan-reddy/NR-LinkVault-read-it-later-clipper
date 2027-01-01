"""Generate LinkVault's Windows ICO and Linux PNG application icons."""

from pathlib import Path

from PIL import Image, ImageDraw


BUILD_DIR = Path(__file__).resolve().parent
ICON_SIZE = 256


def make_icon() -> Image.Image:
    image = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (15, 23, 42, 255))
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((14, 14, 242, 242), radius=54, fill=(19, 34, 57, 255))
    draw.rounded_rectangle((53, 38, 202, 217), radius=24, fill=(41, 58, 84, 255))
    draw.polygon(
        [(84, 70), (172, 70), (172, 205), (128, 178), (84, 205)],
        fill=(45, 212, 191, 255),
    )
    draw.rounded_rectangle((101, 98, 155, 110), radius=6, fill=(15, 23, 42, 255))
    draw.rounded_rectangle((101, 125, 155, 137), radius=6, fill=(15, 23, 42, 255))
    return image


def main() -> None:
    windows_dir = BUILD_DIR / "windows"
    linux_dir = BUILD_DIR / "linux"
    windows_dir.mkdir(parents=True, exist_ok=True)
    linux_dir.mkdir(parents=True, exist_ok=True)

    image = make_icon()
    image.save(linux_dir / "linkvault.png", format="PNG", optimize=True)
    image.save(
        windows_dir / "linkvault.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    main()