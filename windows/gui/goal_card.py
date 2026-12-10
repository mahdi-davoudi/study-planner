from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from gui import theme
from gui.widgets import Card, muted_label
from i18n import tr
from study_goals import DAYS, load_goal, parse_goal, save_goal, target, week_rows
from utils.helpers import minutes_to_hm_text


class GoalCard(Card):
    goalChanged = Signal()

    def __init__(self, db, parent: QWidget | None = None) -> None:
        super().__init__(tr("goal.title"), parent)
        self.db = db
        self.optional_hint = muted_label(tr("goal.optional"))
        self.add(self.optional_hint)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.progress_label = muted_label("")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(9)
        self.add(self.summary)
        self.add(self.progress_label)
        self.add(self.progress)

        self.edit_button = QPushButton(tr("goal.edit"))
        self.edit_button.clicked.connect(self._toggle_editor)
        self.add(self.edit_button)

        self.editor = QWidget()
        editor_layout = QVBoxLayout(self.editor)
        editor_layout.setContentsMargins(0, 6, 0, 0)
        editor_layout.setSpacing(8)

        self.period = QComboBox()
        self.period.addItem(tr("goal.daily"), "daily")
        self.period.addItem(tr("goal.weekly"), "weekly")
        self.period.addItem(tr("goal.monthly"), "monthly")
        self.hours = QDoubleSpinBox()
        self.hours.setDecimals(2)
        self.hours.setRange(0.01, 24)
        self.hours.setSingleStep(0.5)
        self.hours.setSuffix(" h")
        self.preview = muted_label("")
        self.preview.setWordWrap(True)

        period_row = QHBoxLayout()
        period_row.addWidget(self.period, 1)
        period_row.addWidget(self.hours)
        editor_layout.addLayout(period_row)
        editor_layout.addWidget(self.preview)

        actions = QHBoxLayout()
        self.save_button = QPushButton(tr("goal.save"))
        self.save_button.setObjectName("primary")
        self.save_button.clicked.connect(self._save)
        self.remove_button = QPushButton(tr("goal.remove"))
        self.remove_button.setObjectName("danger")
        self.remove_button.clicked.connect(self._remove)
        actions.addWidget(self.save_button)
        actions.addWidget(self.remove_button)
        actions.addStretch(1)
        editor_layout.addLayout(actions)
        self.add(self.editor)
        self.editor.hide()

        self.period.currentIndexChanged.connect(self._period_changed)
        self.hours.valueChanged.connect(self._update_preview)
        self.refresh()

    def _period_changed(self, _index: int = -1) -> None:
        period = str(self.period.currentData() or "daily")
        maximum = float(24 * DAYS[period])
        self.hours.setMaximum(maximum)
        if self.hours.value() > maximum:
            self.hours.setValue(maximum)
        self._update_preview()

    def _equivalents(self, goal) -> str:
        lines = []
        for key, label in (
            ("daily", tr("goal.daily")),
            ("weekly", tr("goal.weekly")),
            ("monthly", tr("goal.monthly")),
        ):
            minutes = round(float(target(goal, key)))
            lines.append(f"{label}: {minutes_to_hm_text(minutes)}")
        return "\n".join(lines)

    def _update_preview(self, *_args) -> None:
        try:
            goal = parse_goal(str(self.period.currentData()), self.hours.value())
            self.preview.setText(self._equivalents(goal))
        except ValueError:
            self.preview.setText(tr("goal.invalid"))

    def _toggle_editor(self) -> None:
        self.editor.setVisible(not self.editor.isVisible())

    def _save(self) -> None:
        try:
            goal = parse_goal(str(self.period.currentData()), self.hours.value())
        except ValueError:
            self.preview.setText(tr("goal.invalid"))
            return
        save_goal(self.db, goal)
        self.editor.hide()
        self.refresh()
        self.goalChanged.emit()

    def _remove(self) -> None:
        save_goal(self.db, None)
        self.editor.hide()
        self.refresh()
        self.goalChanged.emit()

    def refresh(self) -> None:
        goal = load_goal(self.db)
        if not goal:
            self.summary.setText(tr("goal.none"))
            self.progress_label.hide()
            self.progress.hide()
            self.remove_button.hide()
            self.period.setCurrentIndex(0)
            self.hours.setValue(1.0)
            self._update_preview()
            return

        self.summary.setText(self._equivalents(goal))
        self.progress_label.show()
        self.progress.show()
        self.remove_button.show()

        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        rows = week_rows(self.db, week_start, today, goal)
        if rows:
            _first, _last, actual, expected, percent, _ongoing = rows[-1]
            self.progress_label.setText(
                f"{tr('goal.achievement')}: {percent:.1f}%  ·  "
                f"{minutes_to_hm_text(actual)} / {minutes_to_hm_text(round(expected))}"
            )
            self.progress.setValue(max(0, min(100, round(percent))))
        else:
            self.progress_label.setText(tr("goal.achievement"))
            self.progress.setValue(0)

        index = self.period.findData(goal["period"])
        self.period.setCurrentIndex(max(0, index))
        self.hours.setValue(round(int(goal["minutes"]) / 60, 2))
        self._update_preview()
