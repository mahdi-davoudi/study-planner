from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from gui.widgets import Card, muted_label, page_title
from i18n import tr

if TYPE_CHECKING:
    from database import DatabaseManager


class SubjectsPage(QWidget):
    subjectsChanged = Signal()

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._subjects: list[dict] = []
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

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 20)
        root.setSpacing(12)
        scroll.setWidget(content)
        root.addWidget(page_title(tr("sub.title")))

        add_card = Card(tr("sub.add_card"))
        add_row = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(tr("sub.placeholder"))
        self.name_edit.returnPressed.connect(self.add_subject)
        add_btn = QPushButton(tr("sub.add_btn"))
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_subject)
        add_row.addWidget(self.name_edit, 1)
        add_row.addWidget(add_btn)
        add_card.add_layout(add_row)
        root.addWidget(add_card)

        self.list_card = Card(tr("sub.list_card"))
        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(8)
        self.list_card.add(self.rows_container)
        root.addWidget(self.list_card)
        root.addStretch(1)

    def refresh(self) -> None:
        self._subjects = self.db.get_subjects()
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not self._subjects:
            self.rows_layout.addWidget(muted_label(tr("add.no_subjects")))
            return

        for subject in self._subjects:
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 2, 0, 2)
            name_area = QVBoxLayout()
            name = QLabel(subject["name"])
            name.setWordWrap(True)
            name.setStyleSheet("font-weight: 600;")
            added = muted_label(str(subject.get("created_at", ""))[:10], False)
            name_area.addWidget(name)
            name_area.addWidget(added)

            rename_btn = QPushButton("✎")
            rename_btn.setObjectName("chip")
            rename_btn.setToolTip(tr("sub.rename"))
            rename_btn.setFixedWidth(38)
            rename_btn.clicked.connect(
                lambda _checked=False, item=subject: self.rename_subject(item)
            )
            delete_btn = QPushButton("×")
            delete_btn.setObjectName("danger")
            delete_btn.setToolTip(tr("sub.delete"))
            delete_btn.setFixedWidth(38)
            delete_btn.clicked.connect(
                lambda _checked=False, item=subject: self.delete_subject(item)
            )

            layout.addLayout(name_area, 1)
            layout.addWidget(rename_btn)
            layout.addWidget(delete_btn)
            self.rows_layout.addWidget(row)

    def add_subject(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, tr("common.error"), tr("sub.enter_name"))
            return
        if name in {subject["name"] for subject in self.db.get_subjects()}:
            QMessageBox.information(self, tr("common.notice"), tr("sub.exists"))
            return
        self.db.add_subject(name)
        self.name_edit.clear()
        self.refresh()
        self.subjectsChanged.emit()

    def rename_subject(self, subject: dict) -> None:
        new_name, ok = QInputDialog.getText(
            self,
            tr("sub.rename_title"),
            tr("sub.new_name"),
            QLineEdit.EchoMode.Normal,
            subject["name"],
        )
        new_name = new_name.strip()
        if not ok or not new_name or new_name == subject["name"]:
            return
        if not self.db.rename_subject(subject["_id"], new_name):
            QMessageBox.warning(self, tr("common.error"), tr("sub.exists_other"))
            return
        self.refresh()
        self.subjectsChanged.emit()

    def delete_subject(self, subject: dict) -> None:
        answer = QMessageBox.question(
            self,
            tr("common.confirm_delete"),
            tr("sub.delete_q", name=subject["name"]),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_subject(subject["_id"])
        self.refresh()
        self.subjectsChanged.emit()
