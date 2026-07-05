"""Transcript history browser dialog."""

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QTextEdit,
    QPushButton,
    QSplitter,
    QWidget,
    QApplication,
    QMessageBox,
)

from ..history import TranscriptHistory, HistoryEntry

_ROLE_ENTRY = Qt.ItemDataRole.UserRole


def _format_timestamp(ts: str) -> str:
    """Render an ISO timestamp as 'YYYY-MM-DD HH:MM'; fall back to raw."""
    try:
        return datetime.fromisoformat(ts).strftime("%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return ts or "unknown"


def _snippet(text: str, limit: int = 60) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


class HistoryDialog(QDialog):
    """Browse, search, copy, and delete past transcripts."""

    def __init__(self, history: TranscriptHistory, parent=None):
        super().__init__(parent)
        self._history = history
        self._entries: list[HistoryEntry] = []
        self._setup_ui()
        self._reload()

    def _setup_ui(self):
        self.setWindowTitle("Transcript History")
        self.setMinimumSize(560, 480)
        self.resize(720, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Search box
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search transcripts...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_filter)
        layout.addWidget(self.search_edit)

        # Split: list on the left, full text on the right
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.list_widget = QListWidget()
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.list_widget)

        self.detail_edit = QTextEdit()
        self.detail_edit.setReadOnly(True)
        self.detail_edit.setPlaceholderText("Select a transcript to view it here...")
        splitter.addWidget(self.detail_edit)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([320, 380])
        layout.addWidget(splitter, 1)

        # Count / empty label
        self.count_label = QLabel("")
        self.count_label.setObjectName("statusLabel")
        layout.addWidget(self.count_label)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.copy_btn = QPushButton("Copy")
        self.copy_btn.setObjectName("copyButton")
        self.copy_btn.clicked.connect(self._copy_selected)
        btn_layout.addWidget(self.copy_btn)

        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setObjectName("clearButton")
        self.delete_btn.clicked.connect(self._delete_selected)
        btn_layout.addWidget(self.delete_btn)

        self.clear_btn = QPushButton("Clear All")
        self.clear_btn.setObjectName("clearButton")
        self.clear_btn.clicked.connect(self._clear_all)
        btn_layout.addWidget(self.clear_btn)

        btn_layout.addStretch()

        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.accept)
        self.close_btn.setDefault(True)
        btn_layout.addWidget(self.close_btn)

        layout.addLayout(btn_layout)

    def _reload(self):
        """Reload entries from disk and repopulate the list."""
        self._entries = self._history.load()
        self._populate(self.search_edit.text())

    def _populate(self, filter_text: str = ""):
        self.list_widget.clear()
        needle = filter_text.strip().lower()
        shown = 0
        for entry in self._entries:
            if needle and needle not in entry.text.lower():
                continue
            label = f"{_format_timestamp(entry.timestamp)}   {_snippet(entry.text)}"
            item = QListWidgetItem(label)
            item.setData(_ROLE_ENTRY, entry)
            self.list_widget.addItem(item)
            shown += 1

        total = len(self._entries)
        if total == 0:
            self.count_label.setText("No transcripts saved yet.")
        elif needle:
            self.count_label.setText(f"{shown} of {total} transcripts match")
        else:
            self.count_label.setText(f"{total} transcript{'s' if total != 1 else ''}")

        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
        else:
            self.detail_edit.clear()
        self._update_buttons()

    def _apply_filter(self, text: str):
        self._populate(text)

    def _current_entry(self) -> Optional[HistoryEntry]:
        item = self.list_widget.currentItem()
        return item.data(_ROLE_ENTRY) if item is not None else None

    def _on_selection_changed(self):
        entry = self._current_entry()
        self.detail_edit.setPlainText(entry.text if entry else "")
        self._update_buttons()

    def _update_buttons(self):
        has_selection = self._current_entry() is not None
        self.copy_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
        self.clear_btn.setEnabled(len(self._entries) > 0)

    def _copy_selected(self):
        entry = self._current_entry()
        if entry:
            QApplication.clipboard().setText(entry.text)
            self.count_label.setText("Copied to clipboard")

    def _delete_selected(self):
        entry = self._current_entry()
        if not entry:
            return
        confirm = QMessageBox.question(
            self,
            "Delete transcript",
            "Delete this transcript permanently?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self._history.delete(entry)
            self._reload()

    def _clear_all(self):
        if not self._entries:
            return
        confirm = QMessageBox.question(
            self,
            "Clear history",
            f"Delete all {len(self._entries)} saved transcripts permanently?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self._history.clear()
            self._reload()
