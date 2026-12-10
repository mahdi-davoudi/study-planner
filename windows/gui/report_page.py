from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from gui import theme
from gui.donut import DonutChart
from gui.widgets import Card, StatCard, muted_label, page_title, swatch_icon
from i18n import localize_digits, manager, tr
from study_goals import load_goal, week_rows
from utils.helpers import minutes_to_hm_text

if TYPE_CHECKING:
    from database import DatabaseManager

PRESETS = [
    ("today", "common.today"),
    ("7", "preset.7"),
    ("30", "preset.30"),
    ("month", "stat.month"),
    ("year", "preset.year"),
    ("all", "preset.all"),
]


def _range(key: str, today: date) -> tuple[date | None, date | None]:
    if key == "today":
        return today, today
    if key == "7":
        return today - timedelta(days=6), today
    if key == "30":
        return today - timedelta(days=29), today
    if key == "month":
        return today.replace(day=1), today
    if key == "year":
        return today.replace(month=1, day=1), today
    return None, None


class ReportPage(QWidget):
    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.range_key = "30"
        self.pdf_language = manager.language
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(20, 18, 20, 20)
        self.content_layout.setSpacing(12)
        scroll.setWidget(self.content)

    def _clear(self) -> None:
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _choose_range(self, key: str) -> None:
        if key == self.range_key:
            return
        self.range_key = key
        self.refresh()

    def _range_bounds(self) -> tuple[date | None, date | None]:
        return _range(self.range_key, date.today())

    def refresh(self) -> None:
        self._clear()
        today = date.today()
        start, end = self._range_bounds()
        start_iso = start.isoformat() if start else None
        end_iso = end.isoformat() if end else None
        summary = self.db.get_subject_percentages(start_iso, end_iso)
        total_minutes = sum(int(item["total_minutes"]) for item in summary)

        self.content_layout.addWidget(page_title(tr("rep.title")))
        self.content_layout.addWidget(self._build_range_card(start, end))
        self.content_layout.addWidget(self._build_download_card(total_minutes, start_iso, end_iso, today))

        goal_card = self._build_weekly_goal_card(start, end)
        if goal_card is not None:
            self.content_layout.addWidget(goal_card)

        if not summary:
            empty = Card()
            empty.add(muted_label(tr("rep.no_data")))
            self.content_layout.addWidget(empty)
            self.content_layout.addStretch(1)
            return

        self.content_layout.addWidget(self._build_distribution_card(summary))

        total = sum(int(item["total_minutes"]) for item in summary)
        most, least = summary[0], summary[-1]
        row_one = QHBoxLayout()
        row_one.setSpacing(8)
        total_card = StatCard(tr("common.total"), theme.SUCCESS)
        total_card.set_value(minutes_to_hm_text(total))
        average_card = StatCard(tr("rep.average"), theme.ACCENT)
        average_card.set_value(minutes_to_hm_text(round(total / len(summary))))
        row_one.addWidget(total_card, 1)
        row_one.addWidget(average_card, 1)
        self.content_layout.addLayout(row_one)

        row_two = QHBoxLayout()
        row_two.setSpacing(8)
        most_card = StatCard(tr("rep.most"), theme.ORANGE, small=True)
        least_card = StatCard(tr("rep.least"), theme.MUTED, small=True)
        most_card.set_value(self._name_with_time(most))
        least_card.set_value(self._name_with_time(least))
        row_two.addWidget(most_card, 1)
        row_two.addWidget(least_card, 1)
        self.content_layout.addLayout(row_two)
        self.content_layout.addStretch(1)

    def _build_range_card(self, start: date | None, end: date | None) -> Card:
        card = Card(tr("rep.range_card"))
        row = QGridLayout()
        row.setHorizontalSpacing(6)
        row.setVerticalSpacing(6)
        if hasattr(self, "range_group"):
            self.range_group.deleteLater()
        self.range_group = QButtonGroup(self)
        self.range_group.setExclusive(True)
        for key, label_key in PRESETS:
            button = QPushButton(tr(label_key))
            button.setObjectName("chip")
            button.setCheckable(True)
            button.setChecked(key == self.range_key)
            button.clicked.connect(
                lambda checked=False, selected=key: self._choose_range(selected)
            )
            self.range_group.addButton(button)
            row.addWidget(button, PRESETS.index((key, label_key)) // 3, PRESETS.index((key, label_key)) % 3)
        card.add_layout(row)
        if start is None or end is None:
            caption = tr("rep.showing_all")
        else:
            caption = tr("rep.showing", start=start.isoformat(), end=end.isoformat())
        card.add(muted_label(caption))
        return card

    def _build_download_card(
        self,
        total_minutes: int,
        start_iso: str | None,
        end_iso: str | None,
        today: date,
    ) -> Card:
        card = Card(tr("rep.download_card"))
        card.add(muted_label(tr("rep.download_hint")))
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("rep.language")))
        self.language_combo = QComboBox()
        self.language_combo.addItem("فارسی", "fa")
        self.language_combo.addItem("English", "en")
        index = self.language_combo.findData(self.pdf_language)
        self.language_combo.setCurrentIndex(max(0, index))
        self.language_combo.currentIndexChanged.connect(
            lambda _index: setattr(self, "pdf_language", self.language_combo.currentData())
        )
        row.addWidget(self.language_combo)
        row.addStretch(1)
        save_btn = QPushButton(tr("rep.download_btn"))
        save_btn.setObjectName("primary")
        save_btn.setEnabled(total_minutes > 0)
        save_btn.clicked.connect(
            lambda: self._save_pdf(start_iso, end_iso, today, self.language_combo.currentData())
        )
        row.addWidget(save_btn)
        card.add_layout(row)
        return card

    def _build_distribution_card(self, summary: list[dict]) -> QWidget:
        """Show the original donut chart beside its subject breakdown table."""
        wrapper = QWidget()
        layout = QHBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        colors = [
            QColor(theme.SLICE_COLORS[i % len(theme.SLICE_COLORS)])
            for i in range(len(summary))
        ]

        chart_card = Card(tr("rep.distribution"))
        donut = DonutChart()
        donut.setMinimumSize(260, 300)
        donut.set_items([
            (item["subject_name"], int(item["total_minutes"]), color)
            for item, color in zip(summary, colors)
        ])
        chart_card.add(donut, 1)

        results_card = Card(tr("rep.results"))
        table = QTableWidget(len(summary), 3)
        table.setHorizontalHeaderLabels(
            [tr("rep.col_subject"), tr("rep.col_time"), tr("rep.col_share")]
        )
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.setMinimumHeight(260)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        for row, (item, color) in enumerate(zip(summary, colors)):
            name = QTableWidgetItem(swatch_icon(color), str(item["subject_name"]))
            time_item = QTableWidgetItem(
                minutes_to_hm_text(int(item["total_minutes"]))
            )
            share = QTableWidgetItem(
                localize_digits(f'{float(item["percentage"]):.1f}%')
            )
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            share.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, 0, name)
            table.setItem(row, 1, time_item)
            table.setItem(row, 2, share)
            table.setRowHeight(row, 40)

        results_card.add(table, 1)
        layout.addWidget(chart_card, 5)
        layout.addWidget(results_card, 6)
        return wrapper

    def _build_weekly_goal_card(self, start: date | None, end: date | None) -> Card | None:
        goal = load_goal(self.db)
        if not goal:
            return None

        if start is None:
            logs = self.db.get_all_logs()
            start = min(
                (date.fromisoformat(item["date"]) for item in logs),
                default=date.today(),
            )
        end = end or date.today()
        card = Card(tr("goal.achievement"))
        card.add(muted_label(tr("goal.compare")))
        rows = week_rows(self.db, start, end, goal)
        for first, last, actual, expected, percent, ongoing in reversed(rows):
            suffix = f" · {tr('goal.ongoing')}" if ongoing else f" · {tr('goal.completed')}"
            label = QLabel(f"{first.isoformat()} — {last.isoformat()}{suffix}")
            label.setObjectName("muted")
            value = QLabel(
                f"{minutes_to_hm_text(actual)} / {minutes_to_hm_text(round(expected))}  ·  "
                f"{localize_digits(f'{percent:.1f}%')}"
            )
            progress = QProgressBar()
            progress.setRange(0, 100)
            progress.setValue(max(0, min(100, round(percent))))
            progress.setTextVisible(False)
            progress.setFixedHeight(8)
            card.add(label)
            card.add(value)
            card.add(progress)
        return card

    @staticmethod
    def _name_with_time(item: dict) -> str:
        return f"\u2068{item['subject_name']}\u2069 ({minutes_to_hm_text(item['total_minutes'])})"

    def _save_pdf(
        self,
        start_iso: str | None,
        end_iso: str | None,
        today: date,
        language: str,
    ) -> None:
        if self.db.get_total_minutes(start_iso, end_iso) <= 0:
            QMessageBox.information(self, tr("common.notice"), tr("rep.download_empty"))
            return

        default_name = f"study_report_{today.isoformat()}.pdf"
        path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            tr("rep.download_btn"),
            str(Path.home() / default_name),
            "PDF files (*.pdf)",
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        try:
            from gui.pdf_report import generate_report_pdf

            generate_report_pdf(
                self.db,
                path,
                start=start_iso,
                end=end_iso,
                year=today.year,
                language=str(language or manager.language),
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                tr("common.error"),
                tr("rep.download_error", error=str(exc)),
            )
            return

        QMessageBox.information(self, tr("common.notice"), tr("rep.download_saved"))
