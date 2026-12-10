from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QInputDialog,
)

from config import DATE_FORMAT, SPIN_MAX_MINUTES, SPIN_STEP
from gui import theme
from gui.goal_card import GoalCard
from gui.heatmap import HeatmapView, HeatmapWidget
from gui.widgets import Card, NoWheelSpinBox, StatCard, muted_label, page_title
from i18n import manager, tr, tr_n
from utils.helpers import minutes_to_hm_text

if TYPE_CHECKING:
    from database import DatabaseManager


class AddLogPage(QWidget):
    logsChanged = Signal()
    goalChanged = Signal()

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.selected_date = date.today()
        self._spins: dict[int, tuple[NoWheelSpinBox, NoWheelSpinBox]] = {}
        self._build_ui()
        self.refresh_subjects()
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 20)
        root.setSpacing(12)
        outer.addWidget(scroll)
        scroll.setWidget(content)

        root.addWidget(page_title(tr("add.title")))

        stats = QHBoxLayout()
        stats.setSpacing(8)
        self.streak_card = StatCard(tr("stat.streak"), theme.ORANGE)
        self.week_card = StatCard(tr("stat.week"), theme.ACCENT)
        self.month_card = StatCard(tr("stat.month"), theme.SUCCESS)
        for item in (self.streak_card, self.week_card, self.month_card):
            stats.addWidget(item, 1)
        root.addLayout(stats)

        self.heatmap_card = Card(tr("add.activity"))
        self.heatmap = HeatmapWidget()
        self.heatmap_view = HeatmapView(self.heatmap)
        self.heatmap_view.setMinimumWidth(220)
        self.heatmap_view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.heatmap.dayClicked.connect(self._on_day_clicked)
        self.heatmap_card.add(self.heatmap_view)
        root.addWidget(self.heatmap_card)

        self.goal_card = GoalCard(self.db)
        self.goal_card.goalChanged.connect(self.goalChanged.emit)
        root.addWidget(self.goal_card)

        self.form_card = Card(tr("add.log_card"))
        date_row = QHBoxLayout()
        date_row.setSpacing(8)
        self.previous_btn = QPushButton("›" if manager.is_rtl else "‹")
        self.previous_btn.setObjectName("chip")
        self.previous_btn.setFixedWidth(38)
        self.previous_btn.clicked.connect(lambda: self._shift_day(-1))
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat(DATE_FORMAT)
        self.date_edit.setMaximumDate(QDate.currentDate())
        self.date_edit.setMinimumWidth(150)
        self.date_edit.dateChanged.connect(self._on_date_changed)
        self.next_btn = QPushButton("‹" if manager.is_rtl else "›")
        self.next_btn.setObjectName("chip")
        self.next_btn.setFixedWidth(38)
        self.next_btn.clicked.connect(lambda: self._shift_day(1))
        self.today_btn = QPushButton(tr("common.today"))
        self.today_btn.clicked.connect(lambda: self._set_date(date.today()))
        date_row.addWidget(self.previous_btn)
        date_row.addWidget(self.date_edit, 1)
        date_row.addWidget(self.next_btn)
        date_row.addWidget(self.today_btn)
        self.form_card.add_layout(date_row)

        self._rows_container = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_container)
        self._rows_layout.setContentsMargins(0, 2, 0, 2)
        self._rows_layout.setSpacing(8)
        self.form_card.add(self._rows_container)

        self.save_btn = QPushButton(tr("add.save"))
        self.save_btn.setObjectName("primary")
        self.save_btn.setMinimumHeight(38)
        self.save_btn.setShortcut("Ctrl+Return")
        self.save_btn.clicked.connect(self.submit)
        self.form_card.add(self.save_btn)
        self.status_label = muted_label("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.form_card.add(self.status_label)
        root.addWidget(self.form_card)

        self.details_card = Card(tr("add.day_title", iso=self.selected_date.isoformat()))
        self.details_layout = QVBoxLayout()
        self.details_layout.setSpacing(7)
        self.details_card.add_layout(self.details_layout)
        root.addWidget(self.details_card)
        root.addStretch(1)

    # ------------------------------------------------------------------
    # Subjects and duration fields
    # ------------------------------------------------------------------
    def refresh_subjects(self) -> None:
        previous = {
            sid: (hours.value(), minutes.value())
            for sid, (hours, minutes) in self._spins.items()
        }
        self._spins.clear()
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        subjects = self.db.get_subjects()
        self.save_btn.setEnabled(bool(subjects))
        if not subjects:
            self._rows_layout.addWidget(muted_label(tr("add.no_subjects")))
            return

        for index, subject in enumerate(subjects):
            row = QWidget()
            row_layout = QVBoxLayout(row)
            row_layout.setContentsMargins(0, 2, 0, 2)
            row_layout.setSpacing(5)

            name = QLabel(subject["name"])
            name.setWordWrap(True)
            name.setStyleSheet("font-weight: 600;")
            row_layout.addWidget(name)

            fields = QHBoxLayout()
            fields.setSpacing(8)
            hours_box = NoWheelSpinBox()
            hours_box.setRange(0, 12)
            hours_box.setSingleStep(1)
            hours_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hours_box.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            hours_box.setFixedWidth(104)
            hours_box.setValue(previous.get(subject["_id"], (0, 0))[0])

            minutes_box = NoWheelSpinBox()
            minutes_box.setRange(0, 59)
            minutes_box.setSingleStep(SPIN_STEP)
            minutes_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            minutes_box.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            minutes_box.setFixedWidth(104)
            minutes_box.setValue(previous.get(subject["_id"], (0, 0))[1])

            hours_group = QVBoxLayout()
            hours_group.addWidget(muted_label(tr("add.hours_label"), False))
            hours_group.addWidget(hours_box)
            minutes_group = QVBoxLayout()
            minutes_group.addWidget(muted_label(tr("add.minutes_label"), False))
            minutes_group.addWidget(minutes_box)
            fields.addLayout(hours_group)
            fields.addLayout(minutes_group)
            fields.addStretch(1)
            row_layout.addLayout(fields)
            self._spins[subject["_id"]] = (hours_box, minutes_box)
            self._rows_layout.addWidget(row)

            if index < len(subjects) - 1:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.HLine)
                line.setFrameShadow(QFrame.Shadow.Plain)
                line.setStyleSheet(f"color: {theme.BORDER};")
                self._rows_layout.addWidget(line)

    # ------------------------------------------------------------------
    # Stats / heatmap / selected day
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        today = date.today()
        self.date_edit.setMaximumDate(QDate.currentDate())
        if self.selected_date > today:
            self.selected_date = today
        self.streak_card.set_value(tr_n("streak", self.db.get_current_streak()))
        self.week_card.set_value(minutes_to_hm_text(self.db.get_week_total()))
        self.month_card.set_value(minutes_to_hm_text(self.db.get_month_total()))

        jan1 = today.replace(month=1, day=1)
        totals = self.db.get_daily_totals(jan1.isoformat(), today.isoformat())
        self.heatmap.set_data(totals, today)
        self.heatmap_card.set_title(tr("add.activity_year", year=today.year))
        self.heatmap.set_selected(self.selected_date)
        self.heatmap_view.scroll_to_end_later()

        self.date_edit.blockSignals(True)
        self.date_edit.setDate(QDate(
            self.selected_date.year, self.selected_date.month, self.selected_date.day
        ))
        self.date_edit.blockSignals(False)
        self.previous_btn.setEnabled(True)
        self.next_btn.setEnabled(self.selected_date < today)
        self.today_btn.setEnabled(self.selected_date != today)
        self._show_day_details(self.selected_date.isoformat())
        self.goal_card.refresh()

    def _set_date(self, day: date) -> None:
        today = date.today()
        day = min(day, today)
        self.selected_date = day
        self.date_edit.blockSignals(True)
        self.date_edit.setDate(QDate(day.year, day.month, day.day))
        self.date_edit.blockSignals(False)
        self.heatmap.set_selected(day)
        self.previous_btn.setEnabled(True)
        self.next_btn.setEnabled(day < today)
        self.today_btn.setEnabled(day != today)
        self._show_day_details(day.isoformat())

    def _shift_day(self, delta: int) -> None:
        self._set_date(self.selected_date + timedelta(days=delta))

    def _on_date_changed(self, qdate: QDate) -> None:
        day = date(qdate.year(), qdate.month(), qdate.day())
        self._set_date(day)

    def _on_day_clicked(self, iso: str) -> None:
        self._set_date(date.fromisoformat(iso))

    def _show_day_details(self, iso: str) -> None:
        self.details_card.set_title(tr("add.day_title", iso=iso))
        while self.details_layout.count():
            item = self.details_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        logs = self.db.get_logs_by_date(iso)
        if not logs:
            self.details_layout.addWidget(muted_label(tr("add.no_records")))
            return

        total = 0
        for log in logs:
            total += int(log["duration_minutes"])
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            name = QLabel(log["subject_name"])
            name.setWordWrap(True)
            value = muted_label(minutes_to_hm_text(log["duration_minutes"]), False)
            edit_btn = QToolButton()
            edit_btn.setText("✎")
            edit_btn.setObjectName("headerIconBtn")
            edit_btn.setToolTip(tr("edit.edit_btn"))
            edit_btn.clicked.connect(lambda _checked=False, item=log: self._edit_log(item))
            delete_btn = QToolButton()
            delete_btn.setText("×")
            delete_btn.setObjectName("headerIconBtn")
            delete_btn.setToolTip(tr("edit.delete_btn"))
            delete_btn.clicked.connect(lambda _checked=False, item=log: self._delete_log(item))
            layout.addWidget(name, 1)
            layout.addWidget(value)
            layout.addWidget(edit_btn)
            layout.addWidget(delete_btn)
            self.details_layout.addWidget(row)

        total_label = QLabel(f"{tr('common.total')}: {minutes_to_hm_text(total)}")
        total_label.setStyleSheet("font-weight: 700;")
        self.details_layout.addWidget(total_label)

    # ------------------------------------------------------------------
    # Saving / editing / deleting
    # ------------------------------------------------------------------
    def submit(self) -> None:
        subjects = {s["_id"]: s["name"] for s in self.db.get_subjects()}
        entries = []
        for sid, (hours_box, minutes_box) in self._spins.items():
            if sid not in subjects:
                continue
            minutes = min(
                SPIN_MAX_MINUTES,
                hours_box.value() * 60 + minutes_box.value(),
            )
            if minutes > 0:
                entries.append({
                    "subject_id": sid,
                    "subject_name": subjects[sid],
                    "duration_minutes": minutes,
                })

        if not entries:
            self._set_status(tr("add.need_minutes"), theme.WARNING)
            return

        iso = self.selected_date.isoformat()
        count = self.db.add_logs_bulk(iso, entries)
        total = sum(item["duration_minutes"] for item in entries)
        for hours_box, minutes_box in self._spins.values():
            hours_box.setValue(0)
            minutes_box.setValue(0)

        self._set_status(
            tr_n("add.saved", count, iso=iso, total=minutes_to_hm_text(total)),
            theme.SUCCESS,
        )
        self.refresh()
        self.logsChanged.emit()

    def _edit_log(self, log: dict) -> None:
        minutes, ok = QInputDialog.getInt(
            self,
            tr("edit.dialog_title"),
            tr("edit.minutes_prompt", name=log["subject_name"]),
            int(log["duration_minutes"]),
            1,
            SPIN_MAX_MINUTES,
            SPIN_STEP,
        )
        if not ok or minutes == log["duration_minutes"]:
            return
        self.db.update_log_duration(log["_id"], minutes)
        self.refresh()
        self.logsChanged.emit()

    def _delete_log(self, log: dict) -> None:
        answer = QMessageBox.question(
            self,
            tr("common.confirm_delete"),
            tr(
                "edit.delete_q",
                name=log["subject_name"],
                time=minutes_to_hm_text(log["duration_minutes"]),
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_log(log["_id"])
        self.refresh()
        self.logsChanged.emit()

    def _set_status(self, text: str, color: str) -> None:
        self.status_label.setStyleSheet(f"color: {color};")
        self.status_label.setText(text)
