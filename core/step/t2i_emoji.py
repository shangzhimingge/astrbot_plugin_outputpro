"""Draw bundled Noto Color Emoji in pillowmd without changing its shared renderer."""

from copy import copy
from functools import lru_cache
import json
from pathlib import Path
import re
from types import FunctionType

import emoji
from PIL import Image


_ASSETS = Path(__file__).resolve().parents[2] / "t2i_style" / "emoji"
_KEYCAP = re.compile(r"([0-9#*])\ufe0f?\u20e3")
_KEYCAP_LABELS = dict(zip("0123456789#*", "⓪①②③④⑤⑥⑦⑧⑨＃＊"))
_SKIN_TONES = str.maketrans("", "", "\U0001f3fb\U0001f3fc\U0001f3fd\U0001f3fe\U0001f3ff")
_LINK_TARGET = re.compile(r"(\]\([^\r\n)]*\)|[a-zA-Z][a-zA-Z0-9+.-]*://[^\s<>\])]+)")


@lru_cache(maxsize=1)
def _load_atlas():
    try:
        index = json.loads((_ASSETS / "index.json").read_text(encoding="utf-8"))
        with Image.open(_ASSETS / "atlas.webp") as file:
            atlas = file.convert("RGBA")
        return atlas, index["cell"], index["columns"], index["glyphs"]
    except (OSError, ValueError, KeyError):
        return None


def _monochrome(sequence: str) -> str:
    if keycap := _KEYCAP.fullmatch(sequence):
        return _KEYCAP_LABELS[keycap[1]]
    return sequence.translate(_SKIN_TONES) if len(sequence) > 1 else sequence


def _replace_emoji(text: str, glyphs: dict[str, int]):
    occupied = set(text)
    available = (chr(cp) for cp in range(0xF0000, 0xFFFFE) if chr(cp) not in occupied)
    markers = {}
    marker_for_glyph = {}

    def substitute(sequence: str, _data: dict) -> str:
        glyph = glyphs.get(sequence.replace("\ufe0f", ""))
        if glyph is None:
            return _monochrome(sequence)

        marker = marker_for_glyph.get(glyph)
        if marker is None:
            marker = next(available, None)
            if marker is None:
                return _monochrome(sequence)
            marker_for_glyph[glyph] = marker
            markers[marker] = glyph
        return marker

    parts = _LINK_TARGET.split(text)
    parts[::2] = [emoji.replace_emoji(part, replace=substitute) for part in parts[::2]]
    return "".join(parts), markers


class _EmojiFont:
    def __init__(self, font, markers: dict[str, int]):
        self._font = font
        self._markers = markers

    def __getattr__(self, name):
        return getattr(self._font, name)

    def GetSize(self, text: str):
        # pillowmd measures and draws the placeholders as single glyphs.
        if text in self._markers:
            return self.size, self.size
        return self._font.GetSize(text)


async def render_emoji_markdown(style, text: str, *, auto_page: bool):
    from pillowmd import CustomMarkdownRenderer as renderer

    source = renderer.MdToImage
    supports_color = isinstance(source, FunctionType) and "ImageDrawPro" in source.__code__.co_names
    assets = _load_atlas() if supports_color else None
    glyphs = assets[3] if assets is not None else {}
    prepared, markers = _replace_emoji(text, glyphs)
    if not markers:
        return await style.AioRender(text=prepared, useImageUrl=True, autoPage=auto_page)

    atlas, cell, columns, _ = assets
    sized_icons = {}
    fonts = {}

    class EmojiDraw(renderer.ImageDrawPro):
        def text(self, xy, text, fill=None, font=None, *args, **kwargs):
            glyph = markers.get(text)
            if glyph is None or font is None:
                original_font = font._font if isinstance(font, _EmojiFont) else font
                return super().text(xy, text, fill, original_font, *args, **kwargs)

            size = int(font.size)
            key = (glyph, size)
            if key not in sized_icons:
                x, y = (glyph % columns) * cell, (glyph // columns) * cell
                cropped = atlas.crop((x, y, x + cell, y + cell))
                sized_icons[key] = cropped.resize((size, size), Image.Resampling.LANCZOS)
            x, y = round(xy[0]), round(xy[1])
            self._image.alpha_composite(sized_icons[key], (x, y + max(1, size // 10)))
            if self.under_line_mode and kwargs.get("use_under_line_mode", True):
                self.line((x, y + size + 2, x + size, y + size + 2), fill, size // 10 + 1)
            if self.delete_line_mode and kwargs.get("use_delete_line_mode", True):
                self.line((x, y + size // 2, x + size, y + size // 2), fill, size // 10 + 1)

    def get_mix_font(*args, **kwargs):
        font = style.GetMixFont(*args, **kwargs)
        if font not in fonts:
            fonts[font] = _EmojiFont(font, markers)
        return fonts[font]

    # Override the font and drawing class only for this message.
    local_style = copy(style)
    local_style.GetMixFont = get_mix_font
    render = FunctionType(
        source.__code__,
        {**source.__globals__, "ImageDrawPro": EmojiDraw},
        source.__name__,
        source.__defaults__,
        source.__closure__,
    )
    render.__kwdefaults__ = source.__kwdefaults__
    return await render(text=prepared, style=local_style, useImageUrl=True, autoPage=auto_page)
