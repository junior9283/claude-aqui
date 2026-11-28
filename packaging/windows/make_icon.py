"""Gera claude-aqui.ico a partir do mesmo desenho de data/claude-aqui.svg (precisa de Pillow).

    python packaging/windows/make_icon.py SAÍDA.ico
"""
import sys

from PIL import Image, ImageDraw

# Mesmas formas do SVG (viewBox 128): quadrado arredondado e oito raios.
RAYS = [
    (24.0, 64.0, 104.0, 64.0), (36.3, 52.5, 91.7, 75.5), (35.7, 35.7, 92.3, 92.3),
    (52.5, 36.3, 75.5, 91.7), (64.0, 24.0, 64.0, 104.0), (75.5, 36.3, 52.5, 91.7),
    (92.3, 35.7, 35.7, 92.3), (91.7, 52.5, 36.3, 75.5),
]
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def draw(size: int) -> Image.Image:
    scale = size * 4 / 128  # desenha 4x maior e reduz: bordas suaves
    big = Image.new("RGBA", (size * 4,) * 2, (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([8 * scale, 8 * scale, 120 * scale, 120 * scale],
                        radius=26 * scale, fill="#d97757")
    width, r = 9 * scale, 4.5 * scale
    for x1, y1, x2, y2 in RAYS:
        d.line([x1 * scale, y1 * scale, x2 * scale, y2 * scale], fill="white", width=round(width))
        for x, y in ((x1, y1), (x2, y2)):  # stroke-linecap="round"
            d.ellipse([x * scale - r, y * scale - r, x * scale + r, y * scale + r], fill="white")
    return big.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    images = [draw(s) for s in SIZES]
    images[-1].save(sys.argv[1], format="ICO", sizes=[(s, s) for s in SIZES],
                    append_images=images[:-1])
