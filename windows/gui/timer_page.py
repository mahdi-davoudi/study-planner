from __future__ import annotations

import time
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from gui import theme
from gui.widgets import Card, muted_label, page_title
from i18n import localize_digits, tr
from utils.helpers import minutes_to_hm_text

if TYPE_CHECKING:
    from database import DatabaseManager

ROUND_STEP_MINUTES = 5
IDLE, RUNNING, PAUSED = "idle", "running", "paused"


def round_minutes(seconds: float, step: int = ROUND_STEP_MINUTES) -> int:
    return int(seconds / 60 / step + 0.5) * step


class StudyTimer:
    """Stopwatch state retained by MainWindow during appearance rebuilds."""

    def __init__(self) -> None:
        self.state = IDLE
        self.subject_id: int | None = None
        self.subject_name = ""
        self.day: date = date.today()
        self._accumulated = 0.0
        self._started_at: float | None = None

    def start(self, subject_id: int | None, subject_name: str) -> None:
        self.subject_id = subject_id
        self.subject_name = subject_name
        self.day = date.today()
        self._accumulated = 0.0
        self._started_at = time.monotonic()
        self.state = RUNNING

    def pause(self) -> None:
        if self.state == RUNNING and self._started_at is not None:
            self._accumulated += time.monotonic() - self._started_at
            self._started_at = None
            self.state = PAUSED

    def resume(self) -> None:
        if self.state == PAUSED:
            self._started_at = time.monotonic()
            self.state = RUNNING

    def elapsed(self) -> float:
        total = self._accumulated
        if self.state == RUNNING and self._started_at is not None:
            total += time.monotonic() - self._started_at
        return total

    def reset(self) -> None:
        self.state = IDLE
        self._accumulated = 0.0
        self._started_at = None
        self.subject_id = None
        self.subject_name = ""


class TimerPage(QWidget):
    logsChanged = Signal()

    def __init__(
        self, db: DatabaseManager, timer: StudyTimer, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.timer = timer
        self.selected_subject_id: int | None = timer.subject_id
        self.subject_buttons: dict[int, QPushButton] = {}
        self._build_ui()
        self.refresh_subjects()
        self._tick = QTimer(self)
        self._tick.setInterval(200)
        self._tick.timeout.connect(self._update_display)
        self._tick.start()
        self._update_display()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 20)
        root.setSpacing(12)
        scroll.setWidget(content)
        root.addWidget(page_title(tr("timer.title")))

        self.timer_card = Card(tr("timer.card"))
        self.timer_card.setMaximumWidth(760)
        self.timer_card.setMinimumWidth(360)

        self.subject_area = QWidget()
        self.subject_layout = QGridLayout(self.subject_area)
        self.subject_layout.setContentsMargins(0, 0, 0, 0)
        self.subject_layout.setHorizontalSpacing(8)
        self.subject_layout.setVerticalSpacing(8)
        self.timer_card.add(self.subject_area)

        self.display = QLabel("00:00:00")
        self.display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.display.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.display.setStyleSheet(
            f"font-size: 46pt; font-weight: 700; color: {theme.TEXT};"
        )
        self.timer_card.add(self.display)

        self.state_label = muted_label("")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timer_card.add(self.state_label)
        self.preview_label = QLabel("")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet(f"color: {theme.ACCENT}; font-weight: 600;")
        self.timer_card.add(self.preview_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.main_btn = QPushButton(tr("timer.start"))
        self.main_btn.setObjectName("primary")
        self.main_btn.setMinimumHeight(40)
        self.main_btn.clicked.connect(self._on_main_clicked)
        self.stop_btn = QPushButton(tr("timer.stop"))
        self.stop_btn.setObjectName("primary")
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.clicked.connect(self._on_stop)
        self.discard_btn = QPushButton(tr("timer.discard"))
        self.discard_btn.setObjectName("danger")
        self.discard_btn.clicked.connect(self._on_discard)
        buttons.addWidget(self.main_btn, 2)
        buttons.addWidget(self.stop_btn, 2)
        buttons.addWidget(self.discard_btn, 1)
        self.timer_card.add_layout(buttons)

        self.status_label = muted_label("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timer_card.add(self.status_label)

        wrapper = QHBoxLayout()
        wrapper.addStretch(1)
        wrapper.addWidget(self.timer_card)
        wrapper.addStretch(1)
        root.addLayout(wrapper)
        root.addStretch(1)

    def refresh_subjects(self) -> None:
        subjects = self.db.get_subjects()
        valid_ids = {item["_id"] for item in subjects}
        if self.timer.state != IDLE:
            self.selected_subject_id = self.timer.subject_id
        elif self.selected_subject_id not in valid_ids:
            self.selected_subject_id = subjects[0]["_id"] if subjects else None

        for button in self.subject_buttons.values():
            self.subject_group.removeButton(button)
            button.deleteLater()
        self.subject_buttons.clear()
        if hasattr(self, "subject_group"):
            self.subject_group.deleteLater()
        self.subject_group = QButtonGroup(self)
        self.subject_group.setExclusive(True)

        while self.subject_layout.count():
            item = self.subject_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        for index, subject in enumerate(subjects):
            sid = int(subject["_id"])
            chip = QPushButton(subject["name"])
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.setChecked(sid == self.selected_subject_id)
            chip.clicked.connect(
                lambda checked=False, subject_id=sid: self._pick_subject(subject_id)
            )
            self.subject_group.addButton(chip)
            self.subject_buttons[sid] = chip
            self.subject_layout.addWidget(chip, index // 3, index % 3)

        if not subjects:
            self.subject_layout.addWidget(muted_label(tr("add.no_subjects")), 0, 0)
        self._update_controls()

    def refresh(self) -> None:
        self.refresh_subjects()
        self._update_display()

    def _pick_subject(self, subject_id: int) -> None:
        if self.timer.state != IDLE:
            return
        self.selected_subject_id = subject_id
        for sid, button in self.subject_buttons.items():
            button.setChecked(sid == subject_id)

    def _update_controls(self) -> None:
        state = self.timer.state
        has_subjects = bool(self.subject_buttons)
        self.subject_area.setVisible(state == IDLE and has_subjects)

        if state == IDLE:
            self.main_btn.setObjectName("primary")
            self.main_btn.style().unpolish(self.main_btn)
            self.main_btn.style().polish(self.main_btn)
            self.main_btn.setText(tr("timer.start"))
            self.main_btn.setEnabled(self.selected_subject_id is not None)
            self.stop_btn.setEnabled(False)
            self.discard_btn.setEnabled(False)
            self.state_label.setText(
                tr("timer.idle") if has_subjects else tr("add.no_subjects")
            )
        elif state == RUNNING:
            self.main_btn.setObjectName("warning")
            self.main_btn.style().unpolish(self.main_btn)
            self.main_btn.style().polish(self.main_btn)
            self.main_btn.setText(tr("timer.pause"))
            self.main_btn.setEnabled(True)
            self.stop_btn.setEnabled(True)
            self.discard_btn.setEnabled(True)
            self.state_label.setText(tr("timer.running", name=self.timer.subject_name))
        else:
            self.main_btn.setObjectName("primary")
            self.main_btn.style().unpolish(self.main_btn)
            self.main_btn.style().polish(self.main_btn)
            self.main_btn.setText(tr("timer.resume"))
            self.main_btn.setEnabled(True)
            self.stop_btn.setEnabled(True)
            self.discard_btn.setEnabled(True)
            self.state_label.setText(tr("timer.paused", name=self.timer.subject_name))

    def _update_display(self) -> None:
        seconds = int(self.timer.elapsed())
        hours, rest = divmod(seconds, 3600)
        minutes, secs = divmod(rest, 60)
        self.display.setText(localize_digits(f"{hours:02d}:{minutes:02d}:{secs:02d}"))
        if self.timer.state == IDLE:
            self.preview_label.setText("")
        else:
            self.preview_label.setText(
                tr("timer.preview", time=minutes_to_hm_text(round_minutes(seconds)))
            )

    def _on_main_clicked(self) -> None:
        state = self.timer.state
        if state == IDLE:
            subject_id = self.selected_subject_id
            if subject_id is None:
                return
            subject = next(
                (item for item in self.db.get_subjects() if item["_id"] == subject_id),
                None,
            )
            if subject is None:
                self.refresh_subjects()
                return
            self.timer.start(subject_id, subject["name"])
            self.status_label.setText("")
        elif state == RUNNING:
            self.timer.pause()
        else:
            self.timer.resume()
        self._update_controls()
        self._update_display()

    def _on_stop(self) -> None:
        if self.timer.state == IDLE:
            return
        seconds = self.timer.elapsed()
        day = self.timer.day
        subject_id = self.timer.subject_id
        fallback_name = self.timer.subject_name
        self.timer.reset()
        self.refresh_subjects()
        self._update_display()

        minutes = round_minutes(seconds)
        if minutes <= 0:
            self._set_status(tr("timer.too_short"), theme.WARNING)
            return

        subjects = {item["_id"]: item["name"] for item in self.db.get_subjects()}
        if subject_id not in subjects:
            subject_id = None
        name = subjects.get(subject_id, fallback_name)
        iso = day.isoformat()
        self.db.add_logs_bulk(
            iso,
            [{"subject_id": subject_id, "subject_name": name, "duration_minutes": minutes}],
        )
        day_total = sum(
            int(log["duration_minutes"])
            for log in self.db.get_logs_by_date(iso)
            if log["subject_id"] == subject_id and log["subject_name"] == name
        )
        self._set_status(
            tr(
                "timer.saved",
                time=minutes_to_hm_text(minutes),
                name=name,
                total=minutes_to_hm_text(day_total),
            ),
            theme.SUCCESS,
        )
        self.logsChanged.emit()

    def _on_discard(self) -> None:
        if self.timer.state == IDLE:
            return
        answer = QMessageBox.question(self, tr("common.notice"), tr("timer.discard_q"))
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.timer.reset()
        self.refresh_subjects()
        self._update_display()

    def _set_status(self, text: str, color: str) -> None:
        self.status_label.setStyleSheet(f"color: {color};")
        self.status_label.setText(text)
