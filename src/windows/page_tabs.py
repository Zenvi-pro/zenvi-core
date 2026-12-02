"""
 @file
 @brief A strip of square editor tabs for the pages that open in the preview area (Settings, About, ...).

 Cursor opens Settings as a tab in its editor area instead of a popup. The preview area does the same: this strip
 sits above it, with the preview as the first tab and each opened page after it. It is hidden while only the preview
 is open, so nothing changes until a page is opened.
 """

from qt_api import QFrame, QHBoxLayout, QPushButton, QSizePolicy, QToolButton, QWidget, Qt, pyqtSignal


class PageTabs(QWidget):
    """The tab strip. Pages are identified by their position; the first one is the preview and cannot be closed."""

    currentChanged = pyqtSignal(int)
    closeRequested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("pageTabs")
        self.setFocusPolicy(Qt.NoFocus)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._layout.addStretch(1)
        self._tabs = []  # (frame, label button, close button or None)
        self._current = -1

    def count(self):
        return len(self._tabs)

    def add_tab(self, title, closable=True):
        """Append a tab and return its index."""
        frame = QFrame(self)
        frame.setObjectName("pageTab")
        frame.setProperty("active", False)
        row = QHBoxLayout(frame)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        label = QPushButton(title, frame)
        label.setObjectName("pageTabLabel")
        label.setFlat(True)
        label.setFocusPolicy(Qt.NoFocus)
        label.setCursor(Qt.PointingHandCursor)
        label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Expanding)
        row.addWidget(label)
        close = None
        if closable:
            close = QToolButton(frame)
            close.setObjectName("pageTabClose")
            close.setText("×")
            close.setToolTip("Close")
            close.setFocusPolicy(Qt.NoFocus)
            close.setCursor(Qt.PointingHandCursor)
            row.addWidget(close)
        index = len(self._tabs)
        self._tabs.append((frame, label, close))
        self._layout.insertWidget(index, frame)
        label.clicked.connect(lambda _checked=False, f=frame: self.set_current(self._index_of(f)))
        if close is not None:
            close.clicked.connect(lambda _checked=False, f=frame: self.closeRequested.emit(self._index_of(f)))
        return index

    def remove_tab(self, index):
        if not 0 <= index < len(self._tabs):
            return
        frame, _label, _close = self._tabs.pop(index)
        self._layout.removeWidget(frame)
        frame.hide()  # deleteLater waits for the event loop; do not leave the button on screen meanwhile
        frame.setParent(None)
        frame.deleteLater()
        if self._current >= len(self._tabs) or self._current == index:
            self._current = -1

    def set_current(self, index):
        if not 0 <= index < len(self._tabs):
            return
        changed = index != self._current
        self._current = index
        for position, (frame, _label, _close) in enumerate(self._tabs):
            frame.setProperty("active", position == index)
            frame.style().unpolish(frame)
            frame.style().polish(frame)
            for child in frame.findChildren(QWidget):
                child.style().unpolish(child)
                child.style().polish(child)
        if changed:
            self.currentChanged.emit(index)

    def current(self):
        return self._current

    def _index_of(self, frame):
        for position, (candidate, _label, _close) in enumerate(self._tabs):
            if candidate is frame:
                return position
        return -1
