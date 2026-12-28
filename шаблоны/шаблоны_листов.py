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

Шрифт: GOST type A (ГОСТ 2.304, тип А, наклон 75°), файл GOST.TTF.
"""

from __future__ import annotations

from typing import Dict, Optional

import ezdxf
from ezdxf.enums import TextEntityAlignment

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

ROLES = ("Разраб.", "Пров.", "Т.контр.", "", "И.контр.", "Утв.")
ROLE_TAGS = ("razrab", "prov", "tkontr", "svob", "ikontr", "utv")
# по ГОСТ Р 2.104-2023 табл. 1 обязательные значения графы 10 — «Разраб.» и «И.контр.»;
# свободная строка (4-я) заполняется по усмотрению разработчика.

# ключ: (ширина листа, высота листа, форма основной надписи, доп. графа 26)
SHAPES = {
    "A3_FORM1": dict(sheet=(420.0, 297.0), form="1", graph26=True),
    "A4_FORM2": dict(sheet=(210.0, 297.0), form="2", graph26=False),
    "A4_FORM2A": dict(sheet=(210.0, 297.0), form="2а", graph26=False),
}

FILE_NAMES = {
    "A3_FORM1": "А3_форма1",
    "A4_FORM2": "А4_форма2",
    "A4_FORM2A": "А4_форма2а",
}

# значения по умолчанию для шаблонов комплекта (тикет #2):
# «Разработал — Калаганский М.С.», «Проверил» — пусто до нормоконтроля
DEFAULTS = {
    "razrab_fio": "Калаганский М.С.",
}


class Pen:
    """Рисование линий и текста в блок с ГОСТ-слоями и шрифтом."""

    def __init__(self, block, style: str):
        self.b = block
        self.style = style

    def line(self, x1: float, y1: float, x2: float, y2: float,
             main: bool = False) -> None:
        self.b.add_line((x1, y1), (x2, y2), dxfattribs=self._layer(main))

    def rect(self, x: float, y: float, w: float, h: float,
             main: bool = False) -> None:
        self.b.add_lwpolyline(
            [(x, y), (x + w, y), (x + w, y + h), (x, y + h)],
            close=True, dxfattribs=self._layer(main),
        )

    def text(self, x: float, y: float, s: str, h: float, rot: float = 0.0,
             align=TextEntityAlignment.MIDDLE_CENTER) -> None:
        if not s:
            return
        t = self.b.add_text(s, dxfattribs=dict(
            layer=L_LABELS, style=self.style, height=h, rotation=rot))
        t.set_placement((x, y), align=align)

    def attdef(self, tag: str, x: float, y: float, cell_h: float,
               default: str = "", height: float = H_TEXT, rot: float = 0.0) -> None:
        """Атрибут — заполняемая графа штампа (x, y — центр ячейки)."""
        a = self.b.add_attdef(tag.upper(), insert=(x, y), text=default,
                              height=height, rotation=rot,
                              dxfattribs=dict(layer=L_DATA, style=self.style))
        a.set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)

    @staticmethod
    def _layer(main: bool) -> dict:
        return dict(layer=L_FRAME if main else L_FRAME_THIN)


def _izm_header(p: Pen, x: float, y: float) -> None:
    """Шапка таблицы изменений (графы 14-18): колонки 7|10|23|15|10, строка 5 мм.
    x, y — левый верхний угол штампа; шапка — первая строка."""
    widths = (7.0, 10.0, 23.0, 15.0, 10.0)
    labels = ("Изм.", "Лист", "№ докум.", "Подп.", "Дата")
    xx = x
    for w in widths[:-1]:
        xx += w
        p.line(xx, y, xx, y - 5.0)
    xx = x
    for w, s in zip(widths, labels):
        p.text(xx + w / 2, y - 2.5, s, H_SMALL)
        xx += w


def _sign_block(p: Pen, x: float, y: float, top: float, attrs: Dict[str, str],
                with_sign: bool = False) -> None:
    """Блок подписей (графы 10-13): колонки 17|23|15|10, строки по 5 мм сверху вниз.
    x — левый край, y — низ, top — верх блока."""
    role_w, fio_w, sign_w, date_w = 17.0, 23.0, 15.0, 10.0
    n = len(ROLES)
    for i in range(1, n):
        yy = top - 5.0 * i
        p.line(x, yy, x + 65.0, yy)
    for xx, w in ((role_w, fio_w), (role_w + fio_w, sign_w),
                  (role_w + fio_w + sign_w, date_w)):
        p.line(x + xx, y, x + xx, top)
    for i, (role, tag) in enumerate(zip(ROLES, ROLE_TAGS)):
        ry = top - 5.0 * i - 2.5
        if role:
            p.text(x + 1.0, ry, role, H_SMALL, align=TextEntityAlignment.MIDDLE_LEFT)
        p.attdef(f"{tag}_fio", x + role_w + fio_w / 2, ry,
                 5.0, default=attrs.get(f"{tag}_fio", ""))
        p.attdef(f"{tag}_date", x + role_w + fio_w + sign_w + date_w / 2, ry,
                 5.0, default=attrs.get(f"{tag}_date", ""), height=H_SMALL)
        if with_sign:
            p.attdef(f"{tag}_sign", x + role_w + fio_w + sign_w / 2, ry,
                     5.0, default="", height=H_SMALL)


def _fit_height(s: str, cell_w: float, big: float = H_CODE) -> float:
    """Высота шрифта под длину строки (шрифт типа А узкий, ~0,38×h): 7 → 5 → 3,5 → 2,5."""
    if not s:
        return big
    for h in (big, 5.0, 3.5, 2.5):
        if len(s) * 0.38 * h <= cell_w - 1.0:
            return h
    return 2.5


def _stamp_form1(p: Pen, x: float, y: float, attrs: Dict[str, str]) -> None:
    """Основная надпись форма 1 (185×55, чертежи и схемы). x, y — левый ВЕРХНИЙ угол."""
    W, H = 185.0, 55.0
    p.rect(x, y - H, W, H, main=True)
    p.line(x + 65, y - H, x + 65, y, main=True)      # левая часть | правая часть

    # --- левая часть 0..65 ---
    _izm_header(p, x, y)                              # шапка изменений Y0..5
    p.line(x, y - 25, x + 65, y - 25, main=True)      # низ блока записей (4 строки)
    for yy in (10.0, 15.0, 20.0):
        p.line(x, y - yy, x + 65, y - yy)
    _sign_block(p, x, y - 55, y - 25, attrs, with_sign=True)

    # --- правая часть 65..185 ---
    p.line(x + 65, y - 15, x + 185, y - 15, main=True)     # низ графы 2
    p.attdef("obozn", x + 125, y - 7.5, 15.0,
             default=attrs.get("obozn", ""),
             height=_fit_height(attrs.get("obozn", ""), 118.0))
    p.line(x + 135, y - 15, x + 135, y - 55, main=True)    # 70-я зона | правый столб 50
    p.line(x + 65, y - 40, x + 185, y - 40, main=True)     # низ наименования/значений
    # графа 1 — наименование 70×25
    p.attdef("naim", x + 100, y - 27.5, 25.0,
             default=attrs.get("naim", ""),
             height=_fit_height(attrs.get("naim", ""), 68.0))
    # Лит./Масса/Масштаб: заголовки Y15..20, значения Y20..35
    p.line(x + 135, y - 20, x + 185, y - 20)
    p.line(x + 135, y - 35, x + 185, y - 35)
    p.line(x + 150, y - 15, x + 150, y - 40)
    p.line(x + 167, y - 15, x + 167, y - 40)
    p.text(x + 142.5, y - 17.5, "Лит.", H_SMALL)
    p.text(x + 158.5, y - 17.5, "Масса", H_SMALL)
    p.text(x + 176.0, y - 17.5, "Масштаб", H_SMALL)
    for xx in (140.0, 145.0):                              # клетки литеры — основные линии
        p.line(x + xx, y - 20, x + xx, y - 35, main=True)
    p.attdef("lit1", x + 137.5, y - 27.5, 15.0, default=attrs.get("lit1", ""))
    p.attdef("lit2", x + 142.5, y - 27.5, 15.0, default=attrs.get("lit2", ""))
    p.attdef("lit3", x + 147.5, y - 27.5, 15.0, default=attrs.get("lit3", ""))
    p.attdef("mass", x + 158.5, y - 27.5, 15.0, default=attrs.get("mass", ""))
    p.attdef("masht", x + 176.0, y - 27.5, 15.0, default=attrs.get("masht", ""))
    # Лист (графа 7) / Листов (графа 8): строка Y35..40
    p.line(x + 155, y - 35, x + 155, y - 40)
    p.text(x + 136.5, y - 37.5, "Лист", H_SMALL, align=TextEntityAlignment.MIDDLE_LEFT)
    p.attdef("list", x + 151, y - 37.5, 5.0, default=attrs.get("list", ""))
    p.text(x + 156.5, y - 37.5, "Листов", H_SMALL, align=TextEntityAlignment.MIDDLE_LEFT)
    p.attdef("listov", x + 177, y - 37.5, 8.0, default=attrs.get("listov", ""))
    # материал (графа 3, 70×15) и организация (графа 9, 50×15): нижняя строка Y40..55
    p.attdef("mat", x + 100, y - 47.5, 15.0, default=attrs.get("mat", ""))
    p.attdef("org", x + 160, y - 47.5, 15.0, default=attrs.get("org", ""))


def _stamp_form2(p: Pen, x: float, y: float, attrs: Dict[str, str]) -> None:
    """Основная надпись форма 2 (185×40, первый лист текстового документа)."""
    W, H = 185.0, 40.0
    p.rect(x, y - H, W, H, main=True)
    p.line(x + 65, y - H, x + 65, y, main=True)
    _izm_header(p, x, y)                              # шапка Y0..5
    p.line(x, y - 10, x + 65, y - 10, main=True)      # одна строка записей Y5..10
    _sign_block(p, x, y - 40, y - 10, attrs)          # подписи 6×5

    p.line(x + 65, y - 15, x + 185, y - 15, main=True)     # низ графы 2
    p.attdef("obozn", x + 125, y - 7.5, 15.0,
             default=attrs.get("obozn", ""),
             height=_fit_height(attrs.get("obozn", ""), 118.0))
    p.line(x + 135, y - 15, x + 135, y - 40, main=True)
    # графа 1 — наименование изделия и документа 70×25
    p.attdef("naim", x + 100, y - 27.5, 25.0,
             default=attrs.get("naim", ""),
             height=_fit_height(attrs.get("naim", ""), 68.0))
    # Лит./Лист/Листов: заголовки Y15..20, значения Y20..25 (колонки 15|15|20)
    p.line(x + 135, y - 20, x + 185, y - 20)
    p.line(x + 135, y - 25, x + 185, y - 25, main=True)
    p.line(x + 150, y - 15, x + 150, y - 25)
    p.line(x + 165, y - 15, x + 165, y - 25)
    p.text(x + 142.5, y - 17.5, "Лит.", H_SMALL)
    p.text(x + 157.5, y - 17.5, "Лист", H_SMALL)
    p.text(x + 175.0, y - 17.5, "Листов", H_SMALL)
    for xx in (140.0, 145.0):                              # клетки литеры
        p.line(x + xx, y - 20, x + xx, y - 25, main=True)
    p.attdef("lit1", x + 137.5, y - 22.5, 5.0, default=attrs.get("lit1", ""))
    p.attdef("lit2", x + 142.5, y - 22.5, 5.0, default=attrs.get("lit2", ""))
    p.attdef("lit3", x + 147.5, y - 22.5, 5.0, default=attrs.get("lit3", ""))
    p.attdef("list", x + 157.5, y - 22.5, 5.0, default=attrs.get("list", ""))
    p.attdef("listov", x + 175.0, y - 22.5, 5.0, default=attrs.get("listov", ""))
    # организация (графа 9): 50×15 внизу правого столба
    p.attdef("org", x + 160, y - 32.5, 15.0, default=attrs.get("org", ""))


def _stamp_form2a(p: Pen, x: float, y: float, attrs: Dict[str, str]) -> None:
    """Основная надпись форма 2а (185×15, последующие листы)."""
    W, H = 185.0, 15.0
    p.rect(x, y - H, W, H, main=True)
    for xx in (7.0, 17.0, 40.0, 55.0):
        p.line(x + xx, y - 15, x + xx, y)
    _izm_header(p, x, y)
    p.line(x, y - 5, x + 65, y - 5, main=True)         # низ шапки
    p.line(x, y - 10, x + 65, y - 10)                  # две строки записей
    p.line(x + 65, y - 5, x + 65, y - 5)
    p.line(x + 65, y - 15, x + 65, y, main=True)
    p.line(x + 175, y - 15, x + 175, y, main=True)
    p.attdef("obozn", x + 120, y - 7.5, 15.0,
             default=attrs.get("obozn", ""), height=H_CODE)
    p.text(x + 178, y - 2.5, "Лист", H_SMALL)
    p.attdef("list", x + 180, y - 10, 10.0, default=attrs.get("list", ""))


def _graph26(p: Pen, x_frame: float, y_top: float, attrs: Dict[str, str]) -> None:
    """Дополнительная графа 26 — обозначение, повёрнутое на 180° (70×14).
    Внутри рамки, левый верхний угол. Только для графических КД (чертежи, схемы)."""
    w, h = 70.0, 14.0
    gx, gy = x_frame, y_top - h
    p.rect(gx, gy, w, h)
    p.attdef("obozn26", gx + w / 2, gy + h / 2, h,
             default=attrs.get("obozn26", ""), height=H_TEXT, rot=180.0)


def _podshivka(p: Pen, x_frame: float, y_frame: float) -> None:
    """Графы 19-23 на поле подшивки: колонка 12 мм от рамки влево, снизу вверх:
    Инв. № подл. (35), Подп. и дата (25), Взам. инв. № (25),
    Инв. № дубл. (35), Подп. и дата (25). Текст повёрнут на 90°."""
    cw = 12.0
    cx = x_frame - cw
    heights = (35.0, 25.0, 25.0, 35.0, 25.0)
    labels = ("Инв. № подл.", "Подп. и дата", "Взам. инв. №",
              "Инв. № дубл.", "Подп. и дата")
    total = sum(heights)
    p.line(cx, y_frame, cx, y_frame + total)
    yy = y_frame
    for h, s in zip(heights, labels):
        p.line(cx, yy + h, cx + cw, yy + h)
        p.text(cx + cw / 2, yy + h / 2, s, H_SMALL, rot=90.0)
        yy += h


def _kopiya_strip(p: Pen, x: float, y_bottom: float, w: float) -> None:
    """Полоса «Копировал (31) | Формат (32)» — 8 мм, внутри рамки под штампом.
    Допускается по ГОСТ Р 2.104-2023 Б.8 (ограничения печати по краю листа)."""
    h = 8.0
    p.rect(x, y_bottom - h, w, h)
    p.line(x + w - 50, y_bottom - h, x + w - 50, y_bottom)
    p.text(x + (w - 50) / 2, y_bottom - h / 2, "Копировал", H_SMALL)
    p.text(x + w - 25, y_bottom - h / 2, "Формат", H_SMALL)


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


def build_sheet_block(doc, kind: str, attrs: Optional[Dict[str, str]] = None) -> str:
    """Построить блок полного листа (рамка + основная надпись + доп. графы).
    Возвращает имя блока; вставляется в точку (0, 0), координаты — мм бумаги."""
    attrs = dict(DEFAULTS, **(attrs or {}))
    spec = SHAPES[kind]
    sw, sh = spec["sheet"]
    name = f"ЛИСТ_{kind}"
    if name in doc.blocks:
        return name
    blk = doc.blocks.new(name=name)
    p = Pen(blk, _ensure_style(doc))

    fx, fy = 20.0, 5.0                      # рамка ГОСТ 2.301: 20 слева, 5 с остальных
    fw, fh = sw - 25.0, sh - 10.0
    p.rect(fx, fy, fw, fh, main=True)
    p.rect(0.15, 0.15, sw - 0.3, sh - 0.3)  # граница формата — тонкая линия

    form = spec["form"]
    if form == "1":
        stamp_w, stamp_h, strip_h = 185.0, 55.0, 8.0
        sx = fx + fw - stamp_w
        sy_top = fy + strip_h + stamp_h     # штамп над полосой 31/32 у нижней рамки
        _stamp_form1(p, sx, sy_top, attrs)
        _kopiya_strip(p, sx, sy_top - stamp_h, stamp_w)
        _graph26(p, fx, fy + fh, attrs)
    elif form == "2":
        stamp_w, stamp_h = 185.0, 40.0
        sx = fx + fw - stamp_w
        sy_top = fy + fh                    # штамп прижат к рамке
        _stamp_form2(p, sx, sy_top, attrs)
    else:
        stamp_w, stamp_h = 185.0, 15.0
        sx = fx + fw - stamp_w
        sy_top = fy + fh
        _stamp_form2a(p, sx, sy_top, attrs)
    _podshivka(p, fx, fy)
    return name


def _fill_attribs(insert, attrs: Dict[str, str]) -> None:
    """Проставить все атрибуты вставки блока (недостающие — пустые)."""
    values = {}
    for attdef in insert.block().query("ATTDEF"):
        tag = attdef.dxf.tag
        values[tag] = attrs.get(tag.lower(), attrs.get(tag, ""))
    insert.add_auto_attribs(values)


def new_sheet_doc(kind: str, attrs: Optional[Dict[str, str]] = None):
    """Новый DXF-документ — лист заданного шаблона с заполненными графами."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4          # миллиметры
    doc.header["$LWDISPLAY"] = 1
    _ensure_layers(doc)
    _ensure_style(doc)
    merged = dict(DEFAULTS, **(attrs or {}))
    blk = build_sheet_block(doc, kind, merged)
    insert = doc.modelspace().add_blockref(blk, (0, 0))
    _fill_attribs(insert, merged)
    return doc


def add_sheet_frame(msp, kind: str, **attrs) -> str:
    """Вставить рамку шаблона в modelspace с заполнением граф.

    attrs — значения граф (obozn, naim, mat, mass, masht, list, listov, org,
    razrab_fio, razrab_date, prov_fio, ...). По умолчанию берутся из DEFAULTS.
    """
    doc = msp.doc
    merged = dict(DEFAULTS, **attrs)
    blk = build_sheet_block(doc, kind, merged)
    insert = msp.add_blockref(blk, (0, 0))
    _fill_attribs(insert, merged)
    return insert.dxf.name


def _render_pdf(doc, w_mm: float, h_mm: float, path: str,
                png_path: Optional[str] = None) -> None:
    """Рендер листа в PDF точного размера листа — контроль печати в масштабе 1:1."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    fig = plt.figure()
    ax = fig.add_axes([0, 0, 1, 1])
    ctx = RenderContext(doc)
    backend = MatplotlibBackend(ax)
    Frontend(ctx, backend).draw_layout(doc.modelspace(), finalize=True)
    fig.set_size_inches(w_mm / 25.4, h_mm / 25.4, forward=True)
    fig.savefig(path, dpi=300, facecolor="white")
    if png_path:
        fig.savefig(png_path, dpi=120, facecolor="white")
    plt.close(fig)


def generate_all(out_dir: str, demo: bool = False, png: bool = False) -> list:
    """Сгенерировать DXF + PDF всех шаблонов; вернёт список созданных файлов.
    demo=True — с образцом заполнения (обозначение, масштаб, номера листов)."""
    import os
    demo_attrs = {
        "obozn": "СТД.100000.000",
        "naim": "Стенд диагностики насосов. Сборочный чертёж"
        if False else "Стенд диагностики насосов",
        "masht": "1:1",
        "list": "1",
        "listov": "1",
        "obozn26": "СТД.100000.000",
    } if demo else {}
    created = []
    for kind in SHAPES:
        attrs = dict(demo_attrs)
        if kind == "A3_FORM1" and demo:
            attrs["naim"] = "Стенд диагностики насосов. Сборочный чертёж"
        doc = new_sheet_doc(kind, attrs)
        base = os.path.join(out_dir, FILE_NAMES[kind])
        dxf_path = base + ".dxf"
        doc.saveas(dxf_path)
        created.append(dxf_path)
        pdf_path = base + ".pdf"
        _render_pdf(doc, *SHAPES[kind]["sheet"], pdf_path,
                    png_path=base + ".png" if png else None)
        created.append(pdf_path)
        if png:
            created.append(base + ".png")
    return created


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    for f in generate_all(out, demo=True, png=True):
        print(f)
