# -*- coding: utf-8 -*-
"""Шаблоны листов комплекта КД стенда диагностики насосов.

Генерация рамок и основных надписей по ГОСТ Р 2.104-2023 (формы 1, 2, 2а)
с дополнительными графами 26 (повёрнутое обозначение, только графические КД)
и 19-23 (поле подшивки). Выдача: DXF (мм, блок с атрибутами) + PDF в масштабе 1:1.

Подключение к последующим листам (чертежи, спецификации, ВП) — единый источник
геометрии, этот модуль:

    from шаблоны.шаблоны_листов import add_sheet_frame

    doc = ezdxf.new("R2010")
    add_sheet_frame(doc.modelspace(), "A3_FORM1",
                    obozn="СТД.100000.000 СБ",
                    naim="Стенд диагностики насосов. Сборочный чертёж")

Готовые DXF/PDF в этой папке — контрольные образцы шаблонов для CAD и печати.

Шрифт: GOST type A (ГОСТ 2.304, тип А, наклон 75°), файл GOST.TTF. DXF всегда
ссылается на него. Для PDF/PNG файл ищется в системе; путь можно задать
переменной GOST_FONT. Если файла нет, PDF строится запасным шрифтом
(переменная GOST_FALLBACK, по умолчанию osifont.ttf) с предупреждением.
"""

from __future__ import annotations

import os
import sys
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.fonts import fonts

FONT_FILE = "GOST.TTF"          # наклонный тип А (75°)
FONT_FAMILY = "GOST type A"     # то же семейство для matplotlib-рендера

# толщины линий, мм (DXF lineweight = толщина × 100)
LW_MAIN = 60    # сплошная основная s = 0,6
LW_THIN = 20    # сплошная тонкая s/3 = 0,2

# высоты чертёжного шрифта по ГОСТ 2.304
H_SMALL = 2.5   # заголовки граф
H_TEXT = 3.5    # значения в графах, роли
H_CODE = 7.0    # обозначение документа, наименование

# слои
L_FRAME = "Рамка"          # основные линии: рамка, контур штампа, толстые разделители
L_FRAME_THIN = "Рамка_тонкая"
L_LABELS = "Надписи"       # заголовки граф
L_DATA = "Данные"          # заполняемые значения

ROLES = ("Разраб.", "Пров.", "Т.контр.", "", "Н.контр.", "Утв.")
ROLE_TAGS = ("razrab", "prov", "tkontr", "svob", "ikontr", "utv")
# по ГОСТ Р 2.104-2023 табл. 1 обязательные значения графы 10 — «Разраб.» и «Н.контр.»
# (тег нормоконтроля исторически ikontr — не переименован ради совместимости).

# ключ: (ширина листа, высота листа, форма основной надписи, доп. графа 26)
SHAPES = {
    "A3_FORM1": dict(sheet=(420.0, 297.0), form="1", graph26=True),
    "A3_FORM2A": dict(sheet=(420.0, 297.0), form="2а", graph26=True),
    "A4_FORM2": dict(sheet=(210.0, 297.0), form="2", graph26=False),
    "A4_FORM2A": dict(sheet=(210.0, 297.0), form="2а", graph26=False),
}

FILE_NAMES = {
    "A3_FORM1": "А3_форма1",
    "A3_FORM2A": "А3_форма2а",
    "A4_FORM2": "А4_форма2",
    "A4_FORM2A": "А4_форма2а",
}

# значения по умолчанию для шаблонов комплекта (тикет #2):
# «Разработал — Калаганский М.С.», «Проверил» — пусто до нормоконтроля
DEFAULTS = {
    "razrab_fio": "Калаганский М.С.",
}


class Pen:
    """Рисование линий и текста в блок. cells — ячейки атрибутов для подгонки."""

    def __init__(self, block, style: str):
        self.b = block
        self.style = style
        self.cells = {}

    def line(self, x1: float, y1: float, x2: float, y2: float,
             main: bool = False) -> None:
        self.b.add_line((x1, y1), (x2, y2), dxfattribs=self._layer(main))

    def rect(self, x: float, y: float, w: float, h: float,
             main: bool = False) -> None:
        self.b.add_lwpolyline(
            [(x, y), (x + w, y), (x + w, y + h), (x, y + h)],
            close=True, dxfattribs=self._layer(main),
        )

    def text(self, x: float, y: float, s: str, h: float = H_SMALL, rot: float = 0.0,
             align=TextEntityAlignment.MIDDLE_CENTER, fit: float = 0.0) -> None:
        if not s:
            return
        t = self.b.add_text(s, dxfattribs=dict(
            layer=L_LABELS, style=self.style, height=h, rotation=rot))
        if fit:                                  # сжать заголовок под ширину графы
            t.dxf.width = min(1.0, (fit - 0.8) / _text_width(s, h))
        t.set_placement((x, y), align=align)

    def attdef(self, tag: str, x: float, y: float, w: float,
               height: float = H_TEXT, rot: float = 0.0,
               hidden: bool = False) -> None:
        """Атрибут — заполняемая графа (x, y — центр ячейки, w — длина строки)."""
        tag = tag.upper()
        a = self.b.add_attdef(tag, insert=(x, y), text=DEFAULTS.get(tag.lower(), ""),
                              height=height, rotation=rot,
                              dxfattribs=dict(layer=L_DATA, style=self.style))
        a.set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)
        a.is_invisible = hidden
        self.cells[tag] = (x, y, w, height)

    @staticmethod
    def _layer(main: bool) -> dict:
        return dict(layer=L_FRAME if main else L_FRAME_THIN)


def _left_part(p: Pen, x: float, y: float, records: int, roles) -> None:
    """Левая часть 65 мм (графы 10-18), строки по 5 мм. x, y — левый ВЕРХНИЙ угол.
    Сверху вниз: records строк изменений, шапка таблицы изменений, строки подписей.
    roles — список (заголовок, префикс тега)."""
    head_top = 5.0 * records
    height = head_top + 5.0 * (1 + len(roles))
    for i in range(1, records + 1 + len(roles)):
        yy = 5.0 * i
        p.line(x, y - yy, x + 65, y - yy, main=yy in (head_top, head_top + 5.0))
    p.line(x + 7, y, x + 7, y - head_top - 5.0, main=True)
    for xx in (17.0, 40.0, 55.0, 65.0):
        p.line(x + xx, y, x + xx, y - height, main=True)
    for cx, w, s in ((3.5, 7, "Изм."), (12.0, 10, "Лист"), (28.5, 23, "№ докум."),
                     (47.5, 15, "Подп."), (60.0, 10, "Дата")):
        p.text(x + cx, y - head_top - 2.5, s, fit=w)
    for i, (role, tag) in enumerate(roles):
        ry = y - head_top - 5.0 * (i + 1) - 2.5
        p.text(x + 1.0, ry, role, align=TextEntityAlignment.MIDDLE_LEFT)
        p.attdef(f"{tag}_fio", x + 28.5, ry, 22.0, height=H_SMALL)
        p.attdef(f"{tag}_sign", x + 47.5, ry, 14.0, height=H_SMALL)
        p.attdef(f"{tag}_date", x + 60.0, ry, 9.4, height=H_SMALL)


def _litera(p: Pen, x: float, top: float, bottom: float) -> None:
    """Графа 4 «Лит.» — три клетки по 5 мм, разделители тонкие."""
    for xx in (5.0, 10.0):
        p.line(x + xx, top, x + xx, bottom)
    for i in range(3):
        p.attdef(f"lit{i + 1}", x + 5.0 * i + 2.5, (top + bottom) / 2, 4.6)


def _title(p: Pen, x: float, y: float, naim_y: float) -> None:
    """Графы 2 (120×15) и 1 (70×25). NAIM2 — вторая строка наименования."""
    p.line(x + 65, y - 15, x + 185, y - 15, main=True)
    p.attdef("obozn", x + 125, y - 7.5, 116.0, height=H_CODE)
    p.attdef("naim", x + 100, naim_y, 67.0, height=H_CODE)
    p.attdef("naim2", x + 100, naim_y - 9.0, 67.0, height=H_CODE)


def _stamp_form1(p: Pen, x: float, y: float) -> None:
    """Форма 1 (185×55). x, y — левый ВЕРХНИЙ угол."""
    p.rect(x, y - 55, 185, 55, main=True)
    _left_part(p, x, y, 4, list(zip(ROLES, ROLE_TAGS)))
    _title(p, x, y, y - 27.5)
    p.line(x + 65, y - 40, x + 185, y - 40, main=True)
    p.line(x + 135, y - 15, x + 135, y - 55, main=True)
    p.line(x + 135, y - 20, x + 185, y - 20, main=True)
    p.line(x + 135, y - 35, x + 185, y - 35, main=True)
    p.line(x + 150, y - 15, x + 150, y - 35, main=True)
    p.line(x + 167, y - 15, x + 167, y - 35, main=True)
    p.line(x + 155, y - 35, x + 155, y - 40, main=True)
    p.text(x + 142.5, y - 17.5, "Лит.", fit=15)
    p.text(x + 158.5, y - 17.5, "Масса", fit=17)
    p.text(x + 176.0, y - 17.5, "Масштаб", fit=18)
    _litera(p, x + 135, y - 20, y - 35)
    p.attdef("mass", x + 158.5, y - 27.5, 16.0, height=5.0)
    p.attdef("masht", x + 176.0, y - 27.5, 17.0, height=5.0)
    p.text(x + 136.5, y - 37.5, "Лист", align=TextEntityAlignment.MIDDLE_LEFT)
    p.attdef("list", x + 150, y - 37.5, 8.0)
    p.text(x + 156.5, y - 37.5, "Листов", align=TextEntityAlignment.MIDDLE_LEFT)
    p.attdef("listov", x + 177.5, y - 37.5, 12.0)
    p.attdef("mat", x + 100, y - 47.5, 67.0, height=5.0)
    p.attdef("org", x + 160, y - 47.5, 47.0, height=5.0)


def _stamp_form2(p: Pen, x: float, y: float) -> None:
    """Форма 2 (185×40). Пять строк подписей, без «Т.контр.»."""
    p.rect(x, y - 40, 185, 40, main=True)
    roles = [(r, t) for r, t in zip(ROLES, ROLE_TAGS) if t != "tkontr"]
    _left_part(p, x, y, 2, roles)
    for suffix in ("fio", "sign", "date"):   # теги tkontr_* сохранены скрытыми
        p.attdef(f"tkontr_{suffix}", x + 28.5, y - 27.5, 22.0, hidden=True)
    _title(p, x, y, y - 27.5)
    p.line(x + 135, y - 15, x + 135, y - 40, main=True)
    p.line(x + 135, y - 20, x + 185, y - 20, main=True)
    p.line(x + 135, y - 25, x + 185, y - 25, main=True)
    p.line(x + 150, y - 15, x + 150, y - 25, main=True)
    p.line(x + 165, y - 15, x + 165, y - 25, main=True)
    p.text(x + 142.5, y - 17.5, "Лит.", fit=15)
    p.text(x + 157.5, y - 17.5, "Лист", fit=15)
    p.text(x + 175.0, y - 17.5, "Листов", fit=20)
    _litera(p, x + 135, y - 20, y - 25)
    p.attdef("list", x + 157.5, y - 22.5, 14.0)
    p.attdef("listov", x + 175.0, y - 22.5, 19.0)
    p.attdef("org", x + 160, y - 32.5, 47.0, height=5.0)


def _stamp_form2a(p: Pen, x: float, y: float) -> None:
    """Форма 2а (185×15): две строки изменений, под ними шапка."""
    p.rect(x, y - 15, 185, 15, main=True)
    _left_part(p, x, y, 2, [])
    p.line(x + 175, y - 15, x + 175, y, main=True)
    p.line(x + 175, y - 5, x + 185, y - 5, main=True)
    p.attdef("obozn", x + 120, y - 7.5, 106.0, height=H_CODE)
    p.text(x + 180, y - 2.5, "Лист", fit=10)
    p.attdef("list", x + 180, y - 10, 9.0, height=5.0)


def _graph26(p: Pen, x_frame: float, y_top: float) -> None:
    """Графа 26 — обозначение, повёрнутое на 180° (70×14), только графические КД."""
    p.rect(x_frame, y_top - 14, 70, 14, main=True)
    p.attdef("obozn26", x_frame + 35, y_top - 7, 67.0, height=5.0, rot=180.0)


# графы 19-23 снизу вверх: (заголовок, высота, тег). Суммарно 145 мм.
PODSHIVKA = (("Инв. № подл.", 25.0, "inv_podl"),
             ("Подп. и дата", 35.0, "podp_podl"),
             ("Взам. инв. №", 25.0, "vzam_inv"),
             ("Инв. № дубл.", 25.0, "inv_dubl"),
             ("Подп. и дата", 35.0, "podp_dubl"))


def _podshivka(p: Pen, x_frame: float, y_frame: float) -> None:
    """Графы 19-23 на поле подшивки: 12 мм = 5 (заголовок) + 7 (значение)."""
    x0 = x_frame - 12.0
    total = sum(h for _, h, _ in PODSHIVKA)
    p.line(x0, y_frame, x0, y_frame + total, main=True)
    p.line(x0 + 5, y_frame, x0 + 5, y_frame + total, main=True)
    p.line(x0, y_frame, x_frame, y_frame, main=True)
    yy = y_frame
    for label, h, tag in PODSHIVKA:
        p.line(x0, yy + h, x_frame, yy + h, main=True)
        p.text(x0 + 2.5, yy + h / 2, label, rot=90.0, fit=h)
        p.attdef(tag, x0 + 8.5, yy + h / 2, h - 2.0, rot=90.0)
        yy += h


def _under_frame(p: Pen, x: float) -> None:
    """Графы 31 «Копировал» и 32 «Формат» — надписи под рамкой, на нижнем
    поле 5 мм, без линий. x — левый край основной надписи."""
    p.text(x + 70, 2.5, "Копировал", align=TextEntityAlignment.MIDDLE_LEFT)
    p.attdef("kopiroval", x + 107, 2.5, 40.0, height=H_SMALL)
    p.text(x + 140, 2.5, "Формат", align=TextEntityAlignment.MIDDLE_LEFT)
    p.attdef("format", x + 165, 2.5, 20.0, height=H_SMALL)


def _find_font() -> tuple:
    """(путь к шрифту для расчётов и рендера, это настоящий GOST.TTF?)."""
    env = os.environ.get("GOST_FONT")
    if env:
        if not Path(env).is_file():
            raise FileNotFoundError(f"GOST_FONT: нет файла {env}")
        return Path(env), True
    dirs = [Path(__file__).parent, Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
            Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
            Path.home() / ".fonts", Path.home() / ".local/share/fonts",
            Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
            Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
    fallback = os.environ.get("GOST_FALLBACK", "osifont.ttf")
    for wanted, real in ((FONT_FILE, True), (Path(fallback).name, False)):
        if not real and Path(fallback).is_file():
            return Path(fallback), False
        for d in dirs:
            if d.is_dir():
                for f in sorted(d.rglob("*")):
                    if f.name.lower() == wanted.lower():
                        return f, real
    raise FileNotFoundError(
        f"Нет ни {FONT_FILE}, ни запасного {fallback}: задайте GOST_FONT=путь")


@lru_cache(maxsize=None)
def _font() -> tuple:
    path, real = _find_font()
    fonts.font_manager.build([str(path.parent)], support_dirs=True)
    if not real:
        warnings.warn(f"{FONT_FILE} не найден, PDF/PNG и подгонка по {path.name}")
    from fontTools.ttLib import TTFont
    tt = TTFont(str(path))
    cmap, glyphs = tt.getBestCmap(), tt.getGlyphSet()
    from fontTools.pens.boundsPen import BoundsPen
    bad = []
    for ch in ":.,№0123456789":
        pen = BoundsPen(glyphs)
        if ord(ch) in cmap:
            glyphs[cmap[ord(ch)]].draw(pen)
        if pen.bounds is None:
            bad.append(ch)
    if bad:
        warnings.warn(f"{path.name}: нет глифов {' '.join(bad)} — проверьте шрифт")
    return path.name, real


def _text_width(s: str, h: float) -> float:
    return fonts.make_font(_font()[0], h).text_width(s)


def _split_name(s: str) -> list:
    """Две строки: по переводу строки, после «. » или по самому ровному пробелу."""
    if "\n" in s:
        return s.split("\n", 1)
    if ". " in s:
        head, tail = s.split(". ", 1)
        return [head, tail]
    cuts = [i for i, c in enumerate(s) if c == " "]
    if not cuts:
        return [s]
    i = min(cuts, key=lambda i: max(i, len(s) - i))
    return [s[:i], s[i + 1:]]


def _fit(lines: list, width: float, pref: float) -> tuple:
    """(высота, коэффициент сжатия): сначала меньшая высота, затем сжатие."""
    for h in [v for v in (7.0, 5.0, 3.5, 2.5) if v <= pref]:
        longest = max(_text_width(s, h) for s in lines)
        if longest <= width:
            return h, 1.0
    factor = width / longest
    if factor < 0.6:
        warnings.warn(f"Текст не помещается в графу: {lines}")
    return h, factor


def _ensure_style(doc) -> str:
    name = "ГОСТ_А_75"
    if name not in doc.styles:
        doc.styles.add(name, font=FONT_FILE)
    return name


def _ensure_layers(doc) -> None:
    for name, lw in ((L_FRAME, LW_MAIN), (L_FRAME_THIN, LW_THIN),
                     (L_LABELS, LW_THIN), (L_DATA, LW_THIN)):
        if name not in doc.layers:
            doc.layers.add(name, color=7, lineweight=lw)


def _draw_sheet(blk, style: str, kind: str) -> Pen:
    spec = SHAPES[kind]
    sw, sh = spec["sheet"]
    p = Pen(blk, style)
    fx, fy = 20.0, 5.0                      # рамка: 20 слева, 5 с остальных
    fw, fh = sw - 25.0, sh - 10.0
    p.rect(fx, fy, fw, fh, main=True)
    p.rect(0.15, 0.15, sw - 0.3, sh - 0.3)  # граница формата — тонкая линия
    sx = fx + fw - 185.0
    if spec["form"] == "1":
        _stamp_form1(p, sx, fy + 55.0)
    elif spec["form"] == "2":
        _stamp_form2(p, sx, fy + 40.0)
    else:
        _stamp_form2a(p, sx, fy + 15.0)
    if spec["graph26"]:
        _graph26(p, fx, fy + fh)
    _under_frame(p, sx)
    _podshivka(p, fx, fy)
    return p


@lru_cache(maxsize=None)
def _cells(kind: str) -> dict:
    doc = ezdxf.new("R2010")
    return _draw_sheet(doc.blocks.new("TMP"), _ensure_style(doc), kind).cells


def build_sheet_block(doc, kind: str, attrs: Optional[Dict[str, str]] = None) -> str:
    """Построить блок листа (без значений граф — они живут в атрибутах вставки).
    Возвращает имя блока; вставляется в (0, 0), координаты — мм бумаги."""
    _font()
    _ensure_layers(doc)
    name = f"ЛИСТ_{kind}"
    if name not in doc.blocks:
        _draw_sheet(doc.blocks.new(name=name), _ensure_style(doc), kind)
    return name


def _fill_attribs(insert, kind: str, attrs: Dict[str, str]) -> None:
    """Проставить атрибуты вставки и подогнать каждый под свою графу."""
    cells = _cells(kind)
    values = {k.upper(): str(v) for k, v in attrs.items()}
    unknown = set(values) - set(cells) - {k.upper() for k in DEFAULTS}
    if unknown - {"NAIM", "NAIM2", "MAT", "MASS", "MASHT", "ORG", "OBOZN26",
                  "KOPIROVAL", "FORMAT", "LIT1", "LIT2", "LIT3", "LISTOV"}:
        warnings.warn(f"{kind}: неизвестные графы {sorted(unknown)}")
    if "OBOZN26" in cells:
        values.setdefault("OBOZN26", values.get("OBOZN", ""))
    if "FORMAT" in cells:
        values.setdefault("FORMAT", kind.split("_")[0].replace("A", "А"))

    two_lines = False
    naim = values.get("NAIM", "")
    if "NAIM" in cells and naim and not values.get("NAIM2"):
        width = cells["NAIM"][2]
        if "\n" in naim or _text_width(naim, H_CODE) > width:
            parts = _split_name(naim)
            values["NAIM"] = parts[0]
            values["NAIM2"] = parts[1] if len(parts) > 1 else ""
    name_fit = None
    if values.get("NAIM2"):
        two_lines = True
        name_fit = _fit([values["NAIM"], values["NAIM2"]], cells["NAIM"][2], H_CODE)

    insert.add_auto_attribs({tag: values.get(tag, "") for tag in cells})
    for a in insert.attribs:
        tag = a.dxf.tag
        x, y, w, pref = cells[tag]
        if tag.startswith("TKONTR") and kind == "A4_FORM2":
            a.is_invisible = True
        if not a.dxf.text:
            continue
        if name_fit and tag in ("NAIM", "NAIM2"):
            h, factor = name_fit
        else:
            h, factor = _fit([a.dxf.text], w, pref)
        if two_lines and tag == "NAIM":
            y += 0.75 * h
        elif two_lines and tag == "NAIM2":
            y += 9.0 - 0.75 * h
        a.dxf.height = h
        a.dxf.width = factor
        a.set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)


def new_sheet_doc(kind: str, attrs: Optional[Dict[str, str]] = None):
    """Новый DXF-документ — лист заданного шаблона с заполненными графами."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4          # миллиметры
    doc.header["$LWDISPLAY"] = 1
    add_sheet_frame(doc.modelspace(), kind, **(attrs or {}))
    return doc


def add_sheet_frame(msp, kind: str, **attrs) -> str:
    """Вставить рамку шаблона в modelspace с заполнением граф.

    attrs — значения граф (obozn, naim, mat, mass, masht, list, listov, org,
    razrab_fio, razrab_date, prov_fio, ...). По умолчанию берутся из DEFAULTS.
    Длинное naim делится на NAIM и NAIM2 (или явно через перевод строки).
    """
    merged = dict(DEFAULTS, **attrs)
    blk = build_sheet_block(msp.doc, kind)
    insert = msp.add_blockref(blk, (0, 0))
    _fill_attribs(insert, kind, merged)
    return insert.dxf.name


def _render_pdf(doc, w_mm: float, h_mm: float, path: str,
                png_path: Optional[str] = None) -> None:
    """Рендер листа в PDF точного размера в масштабе 1:1."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend, config
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    name, real = _font()
    style = doc.styles.get("ГОСТ_А_75")
    if not real:                 # подмена шрифта только на время рендера
        style.dxf.font = name
    try:
        fig = plt.figure()
        ax = fig.add_axes([0, 0, 1, 1])
        cfg = config.Configuration(
            background_policy=config.BackgroundPolicy.WHITE,
            color_policy=config.ColorPolicy.BLACK,
            # ezdxf передаёт толщину в мм туда, где matplotlib ждёт пункты
            lineweight_scaling=72.0 / 25.4)
        Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False),
                 config=cfg).draw_layout(doc.modelspace(), finalize=True)
        fig.set_size_inches(w_mm / 25.4, h_mm / 25.4)
        ax.set_aspect("auto")
        ax.set_xlim(0, w_mm)     # 1 ед. = 1 мм, независимо от габаритов текста
        ax.set_ylim(0, h_mm)
        fig.savefig(path, facecolor="white", metadata={"CreationDate": None})
        if png_path:
            fig.savefig(png_path, dpi=200, facecolor="white")
        plt.close(fig)
    finally:
        style.dxf.font = FONT_FILE


def generate_all(out_dir: str, demo: bool = False, png: bool = False) -> list:
    """Сгенерировать DXF + PDF всех шаблонов; вернёт список созданных файлов.
    demo=True — с образцом заполнения."""
    os.makedirs(out_dir, exist_ok=True)
    demo_attrs = {
        "obozn": "СТД.100000.000",
        "naim": "Стенд диагностики насосов. Сборочный чертеж",
        "masht": "1:1",
        "list": "1",
        "listov": "1",
    } if demo else {}
    created = []
    for kind in SHAPES:
        attrs = dict(demo_attrs)
        if kind != "A3_FORM1" and demo:
            attrs["naim"] = "Стенд диагностики насосов"
        if SHAPES[kind]["form"] == "2а" and demo:
            attrs = {"obozn": "СТД.100000.000", "list": "2"}
        doc = new_sheet_doc(kind, attrs)
        base = os.path.join(out_dir, FILE_NAMES[kind])
        doc.saveas(base + ".dxf")
        _render_pdf(doc, *SHAPES[kind]["sheet"], base + ".pdf",
                    png_path=base + ".png" if png else None)
        created += [base + ext for ext in (".dxf", ".pdf", ".png")
                    if png or ext != ".png"]
    return created


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    for f in generate_all(out, demo=True, png=True):
        print(f)
