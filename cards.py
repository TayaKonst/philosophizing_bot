"""Postcards with a child's thought, drawn with Pillow.

One card per lesson in which the parent wrote down what the child said. The
design is the bot's Instagram style: type, colour and the child's own words,
no pictures to give away a generator. Two looks, "dark" and "paper"; the
fifth card carries the gift.

    render(card, style) -> PNG bytes

`card` keys: quote, name, age, title, question, n, total, seat (optional).
"""
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import texts
from texts import _

HERE = Path(__file__).parent
W, H, PAD = 1080, 1350, 96

NAVY, CREAM, BERRY = "#141B3F", "#FBEFD9", "#C9335F"
STYLES = {
    "dark": {"bg": NAVY, "fg": CREAM, "accent": "#5FC7BF", "muted": "#9AA2C6",
             "dot_off": "#3A4470", "dot_on": BERRY, "rule": "#2A3366"},
    "paper": {"bg": CREAM, "fg": NAVY, "accent": "#2E8C85", "muted": "#6B6F86",
              "dot_off": "#D9CBB2", "dot_on": NAVY, "rule": NAVY},
}
STYLE_NAMES = {"dark": "Тёмная", "paper": "Бумага"}


@lru_cache(maxsize=None)
def font(family: str, size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(HERE / "fonts" / f"{family}.ttf"), size)
    try:
        f.set_variation_by_axes([weight])
    except (OSError, AttributeError):  # a build without variable-font support
        pass
    return f


@lru_cache(maxsize=1)
def owl() -> Image.Image:
    img = Image.open(HERE / "owl.jpg").convert("RGB").resize((88, 88), Image.LANCZOS)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, *img.size), fill=255)
    img.putalpha(mask)
    return img


def wrap(draw: ImageDraw.ImageDraw, text: str, f, width: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=f) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fit(draw, text: str, family: str, weight: int, width: int, height: int,
        sizes: range, leading: float) -> tuple:
    """The largest size at which the text fits the box."""
    for size in sizes:
        f = font(family, size, weight)
        lines = wrap(draw, text, f, width)
        if len(lines) * size * leading <= height:
            return f, lines, size
    f = font(family, sizes[-1], weight)
    lines = wrap(draw, text, f, width)
    step = sizes[-1] * leading
    keep = max(1, int(height // step))
    if len(lines) > keep:  # still too long: cut, visibly
        lines = lines[:keep]
        lines[-1] = lines[-1].rstrip(".,;:!? ") + "…"
    return f, lines, sizes[-1]


def text_lines(draw, xy, lines, f, size, leading, fill):
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=f, fill=fill)
        y += size * leading
    return y


def dots(draw, right: int, cy: int, n: int, total: int, s: dict, d: int = 28):
    gap = 14
    x = right - total * d - (total - 1) * gap
    for i in range(total):
        box = (x, cy - d // 2, x + d, cy + d // 2)
        if i < n:
            draw.ellipse(box, fill=s["dot_on"])
        else:
            draw.ellipse(box, outline=s["dot_off"], width=3)
        x += d + gap


def render(card: dict, style: str = "dark") -> bytes:
    s = STYLES.get(style, STYLES["dark"])
    img = Image.new("RGB", (W, H), s["bg"])
    draw = ImageDraw.Draw(img)
    inner = W - 2 * PAD

    if style == "paper":  # the big pale question mark of the Instagram style
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((-40, 520), "?", font=font("Unbounded", 900, 800),
                                   fill=(0xC9, 0x33, 0x5F, 30))
        img.paste(layer, (0, 0), layer)

    # Top: lesson title and how many cards there are.
    label = font("Unbounded", 26, 500)
    title = (card.get("title") or "").upper()
    while draw.textlength(title, font=label) > inner - 300 and len(title) > 4:
        title = title[:-2].rstrip() + "…"
    draw.text((PAD, PAD), title, font=label, fill=s["accent"])
    dots(draw, W - PAD, PAD + 16, card.get("n", 1), card.get("total", 5), s)

    # Bottom block first, so the quote gets whatever is left.
    seat = card.get("seat")
    bottom = H - PAD
    if seat:
        box_h = 250
        top = bottom - box_h
        draw.rounded_rectangle((PAD, top, W - PAD, bottom), radius=24, fill=BERRY)
        draw.text((PAD + 48, top + 40), _("ПЯТЬ МЫСЛЕЙ СОБРАНЫ"),
                  font=font("Unbounded", 26, 700), fill=CREAM)
        draw.text((PAD + 48, top + 92), _("Место в мини-группе с автором — ваше"),
                  font=font("Manrope", 40, 700), fill=CREAM)
        draw.text((PAD + 48, top + 160), _("№ {seat} из {seats}").format(seat=seat, seats=card.get('seats', 10)),
                  font=font("Manrope", 32, 500), fill=CREAM)
        quote_bottom = top - 64
    else:
        img.paste(owl(), (W - PAD - 88, bottom - 88), owl())
        q = card.get("question")
        if q:
            qf = font("Manrope", 32, 500)
            qlines = wrap(draw, q, qf, inner - 140)[:3]
            qh = 34 + len(qlines) * 32 * 1.35
            y = bottom - qh
            draw.text((PAD, y), _("НА ВОПРОС"), font=font("Manrope", 24, 700), fill=s["muted"])
            text_lines(draw, (PAD, y + 38), qlines, qf, 32, 1.35, s["fg"])
            quote_bottom = y - 72
        else:
            quote_bottom = bottom - 140

    # The quote, as large as fits, with its signature under it.
    sig = ", ".join(x for x in (card.get("name"), card.get("age")) if x)
    sig_h = 70 if sig else 0
    top = PAD + 150
    mark = font("Unbounded", 200, 800)
    draw.text((PAD - 8, top - 70), "«" if texts.lang() == "ru" else "\u201c", font=mark, fill=BERRY)
    top += 130
    qf, lines, size = fit(draw, card.get("quote", ""), "Unbounded", 700, inner,
                          quote_bottom - top - sig_h, range(84, 39, -4), 1.18)
    block = len(lines) * size * 1.18 + sig_h
    y = top + max(0, (quote_bottom - top - block) / 2 - 40)
    y = text_lines(draw, (PAD, y), lines, qf, size, 1.18, s["fg"])
    if sig:
        draw.text((PAD, y + 20), f"— {sig}", font=font("Manrope", 38, 500), fill=s["accent"])

    out = BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


if __name__ == "__main__":  # draw samples: python cards.py OUTDIR
    import sys
    outdir = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    samples = [
        dict(quote="Корабль тот же, потому что на нём плывут те же люди", name="Миша",
             age="7 лет", title="Корабль Тесея", n=1, total=5,
             question="Как ты думаешь, какой из двух кораблей — настоящий корабль Тесея?"),
        dict(quote="Друг — это кто не уходит, когда тебе скучно, и даже когда ты сам "
             "скучный и ничего не хочешь делать вообще никогда", name="Соня", age="6 лет",
             title="Настоящий друг", n=2, total=5, question="Кто такой настоящий друг?"),
        dict(quote="Красиво — это когда хочется посмотреть ещё раз", name="Лиза",
             age="9 лет", title="Что такое красиво?", n=5, total=5, seat=3, seats=10),
    ]
    for i, c in enumerate(samples, 1):
        for st in STYLES:
            (outdir / f"card{i}_{st}.png").write_bytes(render(c, st))
