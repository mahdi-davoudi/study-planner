from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

from gui import theme
from i18n import MONTHS, STRINGS
from study_goals import load_goal, trend_direction, trend_series, week_rows

INK = "#1f2328"
MUTED = "#59636e"
LINE = "#d0d7de"
HEADER_BG = "#f0f3f6"
WHITE = "#ffffff"


def _digits(text: object, language: str) -> str:
    value = str(text)
    if language == "fa":
        return value.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    return value


def _tr(key: str, language: str, **kwargs) -> str:
    text = STRINGS.get(language, {}).get(key) or STRINGS["en"].get(key) or key
    if kwargs:
        text = text.format(**kwargs)
    return _digits(text, language)


def _hm(minutes: int | float, language: str) -> str:
    hours, mins = divmod(max(0, int(round(minutes))), 60)
    return _digits(f"{hours}:{mins:02d}", language)


def _date_text(day: date, language: str) -> str:
    return _digits(day.isoformat(), language)


class _PdfCanvas:
    def __init__(self, painter: QPainter, width: int, height: int, language: str):
        self.painter = painter
        self.width = float(width)
        self.height = float(height)
        self.language = language
        self.rtl = language == "fa"
        self.margin = 12.0
        self.colors = list(theme.PALETTES["light"]["SLICE_COLORS"])
        self.painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def text(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        value: object,
        size: float = 9,
        bold: bool = False,
        color: str = INK,
        align: str = "start",
    ) -> None:
        font = QFont("Tahoma")
        font.setPointSizeF(size)
        font.setBold(bold)
        self.painter.setFont(font)
        self.painter.setPen(QColor(color))
        if align == "center":
            flags = Qt.AlignmentFlag.AlignHCenter
        elif align == "start":
            flags = Qt.AlignmentFlag.AlignRight if self.rtl else Qt.AlignmentFlag.AlignLeft
        else:
            flags = Qt.AlignmentFlag.AlignLeft if self.rtl else Qt.AlignmentFlag.AlignRight
        flags |= Qt.AlignmentFlag.AlignVCenter
        self.painter.drawText(QRectF(x, y, width, height), flags, _digits(value, self.language))

    def line(self, x1: float, y: float, x2: float, color: str = LINE, width: float = 1):
        self.painter.setPen(QPen(QColor(color), width))
        self.painter.drawLine(int(x1), int(y), int(x2), int(y))

    def rect(self, x: float, y: float, width: float, height: float, color: str, radius: float = 0):
        self.painter.setPen(Qt.PenStyle.NoPen)
        self.painter.setBrush(QColor(color))
        box = QRectF(x, y, width, height)
        if radius:
            self.painter.drawRoundedRect(box, radius, radius)
        else:
            self.painter.drawRect(box)

    def header(self, title: str, subtitle: str) -> float:
        self.text(self.margin, 8, self.width - 2 * self.margin, 30, title, 18, True)
        self.text(self.margin, 39, self.width - 2 * self.margin, 20, subtitle, 8.5, False, MUTED)
        self.line(self.margin, 66, self.width - self.margin, LINE, 1)
        return 80

    def table_row(
        self,
        y: float,
        columns: list[tuple[object, float, str]],
        height: float = 27,
        header: bool = False,
        font_size: float = 8.5,
        bold: bool = False,
    ) -> None:
        if self.rtl:
            columns = list(reversed(columns))
        x = self.margin
        if header:
            self.rect(self.margin, y, sum(width for _value, width, _align in columns), height, HEADER_BG)
        for value, width, align in columns:
            if value is not None:
                self.text(x + 4, y, width - 8, height, value, font_size, bold or header, MUTED if header else INK, align)
            x += width
        self.line(self.margin, y + height, x, LINE, 0.6)


def _draw_donut(canvas: _PdfCanvas, summary: list[dict], total: int, center_x: float, center_y: float) -> None:
    painter = canvas.painter
    outer = 76.0
    inner = 45.0
    rect = QRectF(center_x - outer, center_y - outer, outer * 2, outer * 2)
    angle = -90.0
    painter.setPen(Qt.PenStyle.NoPen)
    for index, item in enumerate(summary):
        fraction = int(item["total_minutes"]) / total if total else 0
        sweep = fraction * 360.0
        painter.setBrush(QColor(canvas.colors[index % len(canvas.colors)]))
        painter.drawPie(rect, int(angle * 16), int(sweep * 16))
        angle += sweep
    painter.setBrush(QColor(WHITE))
    painter.drawEllipse(QRectF(center_x - inner, center_y - inner, inner * 2, inner * 2))
    canvas.text(center_x - inner + 2, center_y - 19, inner * 2 - 4, 18, _tr("common.total", canvas.language), 8, False, MUTED, "center")
    canvas.text(center_x - inner + 2, center_y - 2, inner * 2 - 4, 23, _hm(total, canvas.language), 14, True, INK, "center")


def _draw_page_one(canvas: _PdfCanvas, db, start: str | None, end: str | None, subtitle: str, new_page) -> None:
    y = canvas.header(_tr("rep.title", canvas.language), subtitle)
    summary = db.get_subject_percentages(start, end) if start and end else db.get_subject_percentages()
    total = sum(int(item["total_minutes"]) for item in summary)
    canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 24, _tr("rep.distribution", canvas.language), 12, True)

    if not summary:
        canvas.text(canvas.margin, y + 40, canvas.width - 2 * canvas.margin, 40, _tr("rep.no_data", canvas.language), 11, False, MUTED, "center")
        return

    center_x = canvas.width / 2
    center_y = y + 120
    _draw_donut(canvas, summary, total, center_x, center_y)

    table_y = y + 218
    widths = [40.0, 285.0, 150.0, 95.0]
    headers = [
        ("#", widths[0], "start"),
        (_tr("rep.col_subject", canvas.language), widths[1], "start"),
        (_tr("rep.col_time", canvas.language), widths[2], "start"),
        (_tr("rep.col_share", canvas.language), widths[3], "end"),
    ]
    canvas.table_row(table_y, headers, 26, True, 8.5)
    table_y += 26
    for index, item in enumerate(summary, 1):
        values = [
            (_digits(index, canvas.language), widths[0], "start"),
            (item["subject_name"], widths[1], "start"),
            (_hm(item["total_minutes"], canvas.language), widths[2], "start"),
            (_digits(f"{item['percentage']:.1f}%", canvas.language), widths[3], "end"),
        ]
        if table_y + 25 > canvas.height - 24:
            new_page()
            table_y = canvas.header(_tr("rep.title", canvas.language), subtitle)
            canvas.table_row(table_y, headers, 26, True, 8.5)
            table_y += 26
        canvas.table_row(table_y, values, 25, False, 8.2)
        table_y += 25


def _monthly_data(db, year: int):
    per_subject: dict[str, list[int]] = {}
    for row in db.get_monthly_subject_totals(year):
        per_subject.setdefault(row["subject_name"], [0] * 12)[int(row["month"]) - 1] += int(row["total_minutes"])
    totals = [sum(values[index] for values in per_subject.values()) for index in range(12)]
    return per_subject, totals


def _draw_page_two(canvas: _PdfCanvas, db, year: int, subtitle: str) -> None:
    y = canvas.header(_tr("rep.title", canvas.language), subtitle)
    per_subject, month_totals = _monthly_data(db, year)
    year_total = sum(month_totals)
    canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 24, _tr("pdf.year_chart", canvas.language, year=year), 12, True)
    canvas.text(canvas.margin, y + 25, canvas.width - 2 * canvas.margin, 20, _tr("pdf.year_total", canvas.language, time=_hm(year_total, canvas.language)), 9, False, MUTED)

    left = 58.0
    right = canvas.width - 18.0
    top = y + 75
    bottom = canvas.height - 105
    plot_height = bottom - top
    max_hours = max(4, int((max(month_totals, default=0) / 60 + 3) // 4 * 4)) if year_total else 4
    max_hours = max(4, ((max_hours + 3) // 4) * 4)
    for step in range(5):
        gy = bottom - plot_height * step / 4
        canvas.line(left, gy, right, LINE, 0.7)
        canvas.text(5, gy - 9, left - 12, 18, _digits(max_hours * step // 4, canvas.language), 7.5, False, MUTED, "end")
    canvas.text(6, top - 22, 46, 18, _tr("pdf.hours", canvas.language), 7.5, False, MUTED)

    slot = (right - left) / 12
    months = MONTHS[canvas.language]
    for index, minutes in enumerate(month_totals):
        bar_width = slot * 0.58
        x = left + slot * index + (slot - bar_width) / 2
        if minutes > 0:
            bar_height = plot_height * (minutes / (max_hours * 60))
            canvas.rect(x, bottom - bar_height, bar_width, bar_height, "#0969da")
            canvas.text(x - 9, bottom - bar_height - 22, bar_width + 18, 18, _hm(minutes, canvas.language), 6.7, False, MUTED, "center")
        month_label = months[index]
        if len(month_label) > 4:
            month_label = month_label[:3]
        canvas.text(left + slot * index - 3, bottom + 7, slot + 6, 22, month_label, 7, False, MUTED, "center")
    if not year_total:
        canvas.text(left, top + plot_height / 2 - 15, right - left, 30, _tr("rep.no_data", canvas.language), 10, False, MUTED, "center")


def _draw_page_three(canvas: _PdfCanvas, db, year: int, subtitle: str, new_page) -> None:
    y = canvas.header(_tr("rep.title", canvas.language), subtitle)
    canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 24, _tr("pdf.matrix_title", canvas.language, year=year), 11.5, True)
    y += 34
    per_subject, month_totals = _monthly_data(db, year)
    if not per_subject:
        canvas.text(canvas.margin, y + 20, canvas.width - 2 * canvas.margin, 30, _tr("rep.no_data", canvas.language), 10, False, MUTED, "center")
        return

    subject_width = 140.0
    month_width = 39.0
    total_width = 68.0
    columns = [(_tr("rep.col_subject", canvas.language), subject_width, "start")]
    columns += [(MONTHS[canvas.language][index][:3], month_width, "center") for index in range(12)]
    columns.append((_tr("common.total", canvas.language), total_width, "center"))
    canvas.table_row(y, columns, 28, True, 7.1)
    y += 28

    ordered = sorted(per_subject.items(), key=lambda pair: (-sum(pair[1]), pair[0]))
    all_rows = ordered + [(_tr("common.total", canvas.language), month_totals)]
    for name, values in all_rows:
        if y + 25 > canvas.height - 24:
            new_page()
            y = canvas.header(_tr("rep.title", canvas.language), subtitle)
            canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 24, _tr("pdf.matrix_title", canvas.language, year=year), 11.5, True)
            y += 34
            canvas.table_row(y, columns, 28, True, 7.1)
            y += 28
        cells = [(name, subject_width, "start")]
        cells += [(_hm(value, canvas.language) if value else "-", month_width, "center") for value in values]
        cells.append((_hm(sum(values), canvas.language), total_width, "center"))
        canvas.table_row(y, cells, 25, False, 6.9, name == _tr("common.total", canvas.language))
        y += 25
    canvas.text(canvas.margin, y + 8, canvas.width - 2 * canvas.margin, 18, _tr("pdf.matrix_note", canvas.language), 7.5, False, MUTED)


def _draw_page_four(canvas: _PdfCanvas, db, start: str | None, end: str | None, subtitle: str) -> None:
    y = canvas.header(_tr("rep.title", canvas.language), subtitle)
    logs = db.get_all_logs()
    end_day = min(date.fromisoformat(end), date.today()) if end else date.today()
    start_day = date.fromisoformat(start) if start else min(
        (date.fromisoformat(row["date"]) for row in logs), default=end_day
    )
    series = trend_series(db, start_day, end_day)
    directions = {
        "up": "روند صعودی" if canvas.rtl else "Increasing",
        "down": "روند نزولی" if canvas.rtl else "Decreasing",
        "flat": "روند ثابت" if canvas.rtl else "Stable",
        "insufficient": "داده ناکافی" if canvas.rtl else "Insufficient data",
    }
    canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 25, directions[trend_direction(series)], 12, True)
    canvas.text(canvas.margin, y + 27, canvas.width - 2 * canvas.margin, 22,
                "میانگین ساعت مطالعه در روز؛ روزهای بدون مطالعه صفر هستند." if canvas.rtl else
                "Average study hours per day; days without study count as zero.", 8.5, False, MUTED)

    if not series:
        canvas.text(canvas.margin, y + 70, canvas.width - 2 * canvas.margin, 30, _tr("rep.no_data", canvas.language), 10, False, MUTED, "center")
        return

    left, right = 54.0, canvas.width - 20.0
    top, bottom = y + 95, canvas.height - 120
    max_hours = max(4, int((max(value for _day, value in series) + 3) // 4 * 4))
    for step in range(5):
        gy = bottom - (bottom - top) * step / 4
        canvas.line(left, gy, right, LINE, 0.7)
        canvas.text(5, gy - 8, left - 12, 16, _digits(max_hours * step / 4, canvas.language), 7, False, MUTED, "end")
    points = []
    for index, (day, value) in enumerate(series):
        x = left + (right - left) * index / max(1, len(series) - 1)
        yy = bottom - (bottom - top) * value / max_hours
        points.append((x, yy, day))
    painter = canvas.painter
    painter.setPen(QPen(QColor("#0969da"), 2))
    for first, second in zip(points, points[1:]):
        painter.drawLine(int(first[0]), int(first[1]), int(second[0]), int(second[1]))
    painter.setBrush(QColor("#0969da"))
    painter.setPen(Qt.PenStyle.NoPen)
    for x, yy, _day in points:
        painter.drawEllipse(QRectF(x - 2.4, yy - 2.4, 4.8, 4.8))
    labels = sorted(set(round(index * (len(points) - 1) / min(5, max(1, len(points) - 1))) for index in range(min(5, max(1, len(points) - 1)) + 1)))
    for index in labels:
        x, _yy, day = points[index]
        canvas.text(max(0, min(canvas.width - 65, x - 30)), bottom + 9, 60, 18, _date_text(day, canvas.language), 6.8, False, MUTED, "center")
    canvas.text(canvas.margin, bottom + 34, canvas.width - 2 * canvas.margin, 18,
                f"{'دوره: ' if canvas.rtl else 'Period: '}{_date_text(start_day, canvas.language)} — {_date_text(end_day, canvas.language)}", 8, False, MUTED)


def _draw_goal_page(canvas: _PdfCanvas, db, start: str | None, end: str | None, subtitle: str, new_page) -> bool:
    goal = load_goal(db)
    if not goal:
        return False
    logs = db.get_all_logs()
    start_day = date.fromisoformat(start) if start else min(
        (date.fromisoformat(row["date"]) for row in logs), default=date.today()
    )
    end_day = date.fromisoformat(end) if end else date.today()
    rows = week_rows(db, start_day, end_day, goal)
    y = canvas.header("تحقق هدف هفتگی" if canvas.rtl else "Weekly goal achievement", subtitle)
    canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 22,
                "مبنای مقایسه: هدف فعلی؛ هفته کامل دوشنبه تا یکشنبه." if canvas.rtl else
                "Benchmark: current goal; full Monday–Sunday weeks.", 8.5, False, MUTED)
    y += 30
    widths = [210.0, 135.0, 135.0, 100.0, 100.0]
    headers = [
        ("هفته" if canvas.rtl else "Week", widths[0], "center"),
        ("مطالعه" if canvas.rtl else "Actual", widths[1], "center"),
        ("هدف" if canvas.rtl else "Goal", widths[2], "center"),
        ("تحقق" if canvas.rtl else "Achieved", widths[3], "center"),
        ("وضعیت" if canvas.rtl else "Status", widths[4], "center"),
    ]
    canvas.table_row(y, headers, 28, True, 8)
    y += 28
    for first, last, actual, expected, percent, ongoing in reversed(rows):
        if y + 25 > canvas.height - 24:
            new_page()
            y = canvas.header("تحقق هدف هفتگی" if canvas.rtl else "Weekly goal achievement", subtitle)
            canvas.text(canvas.margin, y, canvas.width - 2 * canvas.margin, 22,
                        "مبنای مقایسه: هدف فعلی؛ هفته کامل دوشنبه تا یکشنبه." if canvas.rtl else
                        "Benchmark: current goal; full Monday–Sunday weeks.", 8.5, False, MUTED)
            y += 30
            canvas.table_row(y, headers, 28, True, 8)
            y += 28
        label = f"{_date_text(first, canvas.language)} / {_date_text(last, canvas.language)}"
        status = ("جاری" if canvas.rtl else "Open") if ongoing else ("پایان" if canvas.rtl else "Closed")
        values = [
            (label, widths[0], "center"),
            (_hm(actual, canvas.language), widths[1], "center"),
            (_hm(expected, canvas.language), widths[2], "center"),
            (_digits(f"{percent:.1f}%", canvas.language), widths[3], "center"),
            (status, widths[4], "center"),
        ]
        canvas.table_row(y, values, 25, False, 7.8)
        y += 25
    return True


def generate_report_pdf(
    db,
    path: str | Path,
    start: str | None = None,
    end: str | None = None,
    year: int | None = None,
    language: str = "fa",
) -> None:
    """Create a localized multi-page PDF report using Qt's built-in PDF writer."""
    if language not in ("fa", "en"):
        language = "fa"
    year = int(year or date.today().year)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    if start and end:
        caption = _tr("rep.showing", language, start=start, end=end)
    else:
        caption = _tr("rep.showing_all", language)
    created = _tr("pdf.created", language, date=_date_text(date.today(), language))
    subtitle = f"{caption}  |  {created}"

    writer = QPdfWriter(str(destination))
    writer.setCreator("Study Planner")
    writer.setTitle(_tr("rep.title", language))
    writer.setResolution(96)
    layout = QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(12, 12, 12, 12),
        QPageLayout.Unit.Millimeter,
    )
    writer.setPageLayout(layout)

    painter = QPainter()
    if not painter.begin(writer):
        raise RuntimeError("Could not initialize the PDF writer.")
    try:
        page_rect = writer.pageLayout().paintRectPixels(writer.resolution())
        painter.translate(page_rect.topLeft())
        canvas = _PdfCanvas(painter, page_rect.width(), page_rect.height(), language)

        def new_page() -> None:
            writer.newPage()
            painter.resetTransform()
            painter.translate(page_rect.topLeft())

        _draw_page_one(canvas, db, start, end, subtitle, new_page)
        new_page()
        _draw_page_two(canvas, db, year, subtitle)
        new_page()
        _draw_page_three(canvas, db, year, subtitle, new_page)
        new_page()
        _draw_page_four(canvas, db, start, end, subtitle)
        if load_goal(db):
            new_page()
            _draw_goal_page(canvas, db, start, end, subtitle, new_page)
    finally:
        painter.end()
