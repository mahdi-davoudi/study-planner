from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from config import ICON_PATH
from gui import theme
from gui.add_log_page import AddLogPage
from gui.edit_logs_page import EditLogsPage
from gui.report_page import ReportPage
from gui.subjects_page import SubjectsPage
from gui.timer_page import IDLE, StudyTimer, TimerPage
from gui.widgets import globe_icon, theme_icon
from i18n import LANGUAGES, manager, tr

if TYPE_CHECKING:
    from database import DatabaseManager


class MainWindow(QMainWindow):
    """Desktop shell following the mobile app's header + bottom navigation."""

    def __init__(self, db: DatabaseManager) -> None:
        super().__init__()
        self.db = db
        self.resize(1180, 760)
        self.setMinimumSize(820, 620)
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.study_timer = StudyTimer()
        self._current_key = "add"
        self._build_content()
        manager.languageChanged.connect(self._on_appearance_changed)
        theme.manager.themeChanged.connect(self._on_appearance_changed)

    def _build_content(self) -> None:
        self.setWindowTitle(tr("app.name"))
        self.add_page = AddLogPage(self.db)
        self.timer_page = TimerPage(self.db, self.study_timer)
        self.report_page = ReportPage(self.db)
        self.subjects_page = SubjectsPage(self.db)
        self.edit_page = EditLogsPage(self.db)

        self._pages: dict[str, QWidget] = {
            "add": self.add_page,
            "timer": self.timer_page,
            "reports": self.report_page,
            "subjects": self.subjects_page,
            "edit": self.edit_page,
        }
        self._build_ui()
        self._connect_signals()
        self._set_page(self._current_key, refresh=True)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("root")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget()
        header.setObjectName("appHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 8, 16, 8)
        header_layout.setSpacing(10)

        self.menu_button = QToolButton()
        self.menu_button.setObjectName("headerIconBtn")
        self.menu_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarMenuButton))
        self.menu_button.setIconSize(QSize(20, 20))
        self.menu_button.setToolTip(tr("nav.edit"))
        self.menu_button.clicked.connect(self._show_menu)
        header_layout.addWidget(self.menu_button)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(0)
        brand = QLabel(tr("app.name"))
        brand.setObjectName("brand")
        tagline = QLabel(tr("app.tagline"))
        tagline.setObjectName("brandSub")
        brand_box.addWidget(brand)
        brand_box.addWidget(tagline)
        header_layout.addLayout(brand_box)
        header_layout.addStretch(1)

        self.language_button = QToolButton()
        self.language_button.setObjectName("langBtn")
        self.language_button.setIcon(globe_icon(theme.TEXT))
        self.language_button.setIconSize(QSize(18, 18))
        self.language_button.setText(tr("lang.short"))
        self.language_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.language_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.language_button.setToolTip(
            tr("lang.switch_to", name=LANGUAGES[manager.other_language])
        )
        self.language_button.clicked.connect(lambda _checked=False: manager.toggle())
        header_layout.addWidget(self.language_button)

        self.theme_button = QToolButton()
        self.theme_button.setObjectName("themeBtn")
        self.theme_button.setIcon(theme_icon("sun" if theme.manager.is_dark else "moon", theme.TEXT))
        self.theme_button.setIconSize(QSize(18, 18))
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.setToolTip(
            tr("theme.to_light" if theme.manager.is_dark else "theme.to_dark")
        )
        self.theme_button.clicked.connect(lambda _checked=False: theme.manager.toggle())
        header_layout.addWidget(self.theme_button)
        root.addWidget(header)

        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")
        self._stack_keys = ["add", "timer", "reports", "subjects", "edit"]
        for key in self._stack_keys:
            self.stack.addWidget(self._pages[key])
        root.addWidget(self.stack, 1)

        bottom = QWidget()
        bottom.setObjectName("bottomNav")
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(12, 6, 12, 6)
        bottom_layout.setSpacing(6)
        self.nav_buttons: dict[str, QToolButton] = {}
        destinations = [
            ("add", "nav.add", QStyle.StandardPixmap.SP_FileDialogNewFolder),
            ("timer", "nav.timer", QStyle.StandardPixmap.SP_MediaPlay),
            ("reports", "nav.reports", QStyle.StandardPixmap.SP_FileDialogDetailedView),
            ("subjects", "nav.subjects", QStyle.StandardPixmap.SP_DirIcon),
        ]
        for key, label_key, icon_key in destinations:
            button = QToolButton()
            button.setObjectName("bottomNavBtn")
            button.setCheckable(True)
            button.setAutoRaise(True)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setText(tr(label_key))
            button.setIcon(self.style().standardIcon(icon_key))
            button.setIconSize(QSize(20, 20))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, selected=key: self._set_page(selected))
            self.nav_buttons[key] = button
            bottom_layout.addWidget(button, 1)
        root.addWidget(bottom)

        self.setCentralWidget(central)

    def _connect_signals(self) -> None:
        self.add_page.logsChanged.connect(self.report_page.refresh)
        self.add_page.logsChanged.connect(self.edit_page.refresh)
        self.add_page.goalChanged.connect(self.report_page.refresh)
        self.edit_page.logsChanged.connect(self.add_page.refresh)
        self.edit_page.logsChanged.connect(self.report_page.refresh)
        self.timer_page.logsChanged.connect(self.add_page.refresh)
        self.timer_page.logsChanged.connect(self.report_page.refresh)
        self.timer_page.logsChanged.connect(self.edit_page.refresh)
        self.subjects_page.subjectsChanged.connect(self.add_page.refresh_subjects)
        self.subjects_page.subjectsChanged.connect(self.timer_page.refresh_subjects)
        self.subjects_page.subjectsChanged.connect(self.report_page.refresh)
        self.subjects_page.subjectsChanged.connect(self.edit_page.refresh)

    def _show_menu(self) -> None:
        menu = QMenu(self)
        edit_action = menu.addAction(tr("nav.edit"))
        edit_action.triggered.connect(lambda _checked=False: self._set_page("edit"))
        menu.exec(self.menu_button.mapToGlobal(QPoint(0, self.menu_button.height())))

    def _set_page(self, key: str, refresh: bool = True) -> None:
        if key not in self._pages:
            key = "add"
        self._current_key = key
        index = self._stack_keys.index(key)
        self.stack.setCurrentIndex(index)
        for nav_key, button in self.nav_buttons.items():
            button.setChecked(nav_key == key)
        if refresh:
            page = self._pages[key]
            refresh_method = getattr(page, "refresh", None)
            if callable(refresh_method):
                refresh_method()

    def _on_appearance_changed(self, _value: str) -> None:
        QTimer.singleShot(0, self._rebuild)

    def _rebuild(self) -> None:
        current = self._current_key
        self._build_content()
        self._set_page(current, refresh=True)

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if self.study_timer.state != IDLE:
            answer = QMessageBox.question(
                self, tr("common.notice"), tr("timer.quit_q")
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        super().closeEvent(event)
