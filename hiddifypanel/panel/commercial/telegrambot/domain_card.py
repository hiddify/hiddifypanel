"""The picture on top of a domain alert: the way from a phone through the domain to this server, cut (red) or whole again
(green), and the domain's name. No other words, so it reads right in every language; the message says the rest."""

from __future__ import annotations

import functools
import io
import math
from typing import Literal

from loguru import logger
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .chart import _FONTS

type Kind = Literal["no_dns", "elsewhere", "back"]

W, H = 1200, 560
_S = 2  # drawn larger and scaled down: smooth edges
_ROUTE_Y = 205
_NODE, _MID = 168, 224
_STEP = 330  # from the domain to the phone and to the server
_NAME_Y, _NAME_MAX = 445, W - 120

RED, GREEN = (239, 68, 68), (34, 197, 94)
_LOOK = {
    False: {"color": RED, "light": (252, 135, 135), "top": (255, 246, 246), "bottom": (253, 224, 224), "name": (127, 29, 29)},
    True: {"color": GREEN, "light": (110, 226, 155), "top": (244, 254, 248), "bottom": (212, 246, 225), "name": (20, 83, 45)},
}
_GREY, _WHITE = (100, 116, 139), (255, 255, 255)
type Color = tuple[int, int, int]


def _gradient(size: tuple[int, int], top: Color, bottom: Color) -> Image.Image:
    strip = Image.new("RGB", (1, 256))
    strip.putdata([tuple(round(a + (b - a) * y / 255) for a, b in zip(top, bottom, strict=True)) for y in range(256)])
    return strip.resize(size, Image.Resampling.BICUBIC)


class _Canvas:
    """Drawing in the picture's own measures (scaled by ``_S`` here)."""

    def __init__(self, top: Color, bottom: Color) -> None:
        self.img = _gradient((W * _S, H * _S), top, bottom)
        self.d = ImageDraw.Draw(self.img)

    def box(self, x: float, y: float, w: float, h: float) -> tuple[float, float, float, float]:
        return ((x - w / 2) * _S, (y - h / 2) * _S, (x + w / 2) * _S, (y + h / 2) * _S)

    def tile(self, x: float, y: float, size: float, top: Color, bottom: Color, shadow: tuple[int, int, int, int]) -> None:
        """A rounded square with a soft shadow under it."""
        radius = size * 0.3 * _S
        glow = Image.new("RGBA", self.img.size, (*shadow[:3], 0))
        ImageDraw.Draw(glow).rounded_rectangle(self.box(x, y + size * 0.09, size * 0.94, size * 0.94), radius, fill=shadow)
        self.img.paste(glow.filter(ImageFilter.GaussianBlur(size * 0.09 * _S)), (0, 0), glow.filter(ImageFilter.GaussianBlur(size * 0.09 * _S)))
        px = round(size * _S)
        mask = Image.new("L", (px, px))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, px - 1, px - 1), radius, fill=255)
        self.img.paste(_gradient((px, px), top, bottom), (round((x - size / 2) * _S), round((y - size / 2) * _S)), mask)

    def line(self, points: list[tuple[float, float]], color: Color, width: float) -> None:
        pts = [(x * _S, y * _S) for x, y in points]
        self.d.line(pts, fill=color, width=round(width * _S), joint="curve")
        r = width * _S / 2
        for x, y in (pts[0], pts[-1]):  # round ends
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    def outline(self, x: float, y: float, w: float, h: float, color: Color, width: float, radius: float | None = None) -> None:
        box = self.box(x, y, w, h)
        if radius is None:
            self.d.ellipse(box, outline=color, width=round(width * _S))
        else:
            self.d.rounded_rectangle(box, radius * _S, outline=color, width=round(width * _S))

    def dot(self, x: float, y: float, r: float, color: Color) -> None:
        self.d.ellipse(self.box(x, y, 2 * r, 2 * r), fill=color)


def _phone(c: _Canvas, x: float, y: float) -> None:
    c.outline(x, y, 54, 96, _GREY, 7, 15)
    c.line([(x - 8, y + 33), (x + 8, y + 33)], _GREY, 6)


def _server(c: _Canvas, x: float, y: float) -> None:
    for dy in (-23, 23):
        c.outline(x, y + dy, 92, 38, _GREY, 7, 11)
        c.dot(x - 27, y + dy, 4.5, _GREY)
        c.line([(x - 6, y + dy), (x + 28, y + dy)], _GREY, 6)


def _globe(c: _Canvas, x: float, y: float) -> None:
    c.outline(x, y, 122, 122, _WHITE, 8)
    c.outline(x, y, 56, 122, _WHITE, 8)
    c.line([(x - 57, y), (x + 57, y)], _WHITE, 8)


def _mark(c: _Canvas, kind: Kind, x: float, y: float, color: Color) -> None:
    c.dot(x, y, 42, _WHITE)
    c.dot(x, y, 34, color)
    if kind == "back":
        c.line([(x - 15, y + 1), (x - 4, y + 12), (x + 16, y - 11)], _WHITE, 7)
    elif kind == "no_dns":
        c.line([(x - 12, y - 12), (x + 12, y + 12)], _WHITE, 7)
        c.line([(x + 12, y - 12), (x - 12, y + 12)], _WHITE, 7)
    else:  # it turns off to somewhere else
        c.line([(x - 14, y + 15), (x - 14, y - 4), (x + 14, y - 4)], _WHITE, 7)
        c.line([(x + 4, y - 15), (x + 15, y - 4), (x + 4, y + 7)], _WHITE, 7)


def _shown(domain: str) -> str:
    """The name in letters the font has: another script's as it is in DNS (xn--…)."""
    if domain.isascii():
        return domain
    try:
        return domain.encode("idna").decode()
    except UnicodeError:
        return domain.encode("ascii", "replace").decode()


def _name(c: _Canvas, text: str, color: Color) -> None:
    """The domain, as large as it fits; a very long one is cut in the middle (both ends tell it apart)."""

    def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        try:
            return ImageFont.truetype(str(_FONTS / "Vazir-Bold.ttf"), size * _S)
        except OSError:
            return ImageFont.load_default(size * _S)

    size = 66
    while size > 38 and c.d.textlength(text, font=font(size)) > _NAME_MAX * _S:
        size -= 2
    face, keep = font(size), len(text)
    shown = text
    while c.d.textlength(shown, font=face) > _NAME_MAX * _S and keep > 8:
        keep -= 1
        shown = f"{text[: math.ceil(keep / 2)]}…{text[-(keep // 2) :]}"
    c.d.text((W / 2 * _S, _NAME_Y * _S), shown, font=face, fill=color, anchor="mm")


@functools.lru_cache(maxsize=16)  # the same picture for every admin
def render(domain: str, kind: Kind) -> bytes | None:
    """The picture as PNG, None when it can not be drawn (the message then goes without it)."""
    try:
        look, y, mid = _LOOK[kind == "back"], _ROUTE_Y, W / 2
        color = look["color"]
        c = _Canvas(look["top"], look["bottom"])
        left, right = mid - _STEP, mid + _STEP
        from_phone, to_server = (left + _NODE / 2 + 18, mid - _MID / 2 - 18), (mid + _MID / 2 + 18, right - _NODE / 2 - 18)
        c.line([(from_phone[0], y), (from_phone[1], y)], color if kind == "back" else (203, 213, 225), 11)
        if kind == "back":
            c.line([(to_server[0], y), (to_server[1], y)], color, 11)
        else:
            for i in range(4):  # cut: short dashes
                x = to_server[0] + i * (to_server[1] - to_server[0] - 14) / 3
                c.line([(x, y), (x + 14, y)], color, 11)
        for x, icon in ((left, _phone), (right, _server)):
            c.tile(x, y, _NODE, _WHITE, (248, 250, 252), (15, 23, 42, 58))
            icon(c, x, y)
        c.tile(mid, y, _MID, look["light"], color, (*color, 135))
        _globe(c, mid, y)
        _mark(c, kind, mid + _MID / 2 - 12, y + _MID / 2 - 12, color)
        _name(c, _shown(domain), look["name"])
        out = io.BytesIO()
        c.img.resize((W, H), Image.Resampling.LANCZOS).save(out, "PNG", optimize=True)
        return out.getvalue()
    except Exception as e:
        logger.warning(f"tgbot domains: the picture of {domain} was not drawn: {e}")
        return None
