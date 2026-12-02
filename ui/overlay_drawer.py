"""
BOOB Player - Overlay Drawer
A side panel that slides over the right edge of the video instead of taking layout space,
so opening or closing it never resizes or moves anything underneath.
"""

from PyQt6.QtWidgets import (
    QFrame, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QScrollArea, QStyle
)
from PyQt6.QtCore import Qt, QEvent
from PyQt6.QtGui import QAction


class OverlayDrawer(QFrame):
    """A titled panel pinned to the right edge of its parent. Only one is open at a time."""

    MIN_WIDTH = 340
    MAX_WIDTH = 600

    def __init__(self, title: str, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("OverlayDrawer")
        # The video surface is a native window; the drawer must be one too to sit above it.
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAutoFillBackground(True)
        self.setMouseTracking(True)
        self._content = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame(self)
        header.setObjectName("OverlayDrawerHeader")
        row = QHBoxLayout(header)
        row.setContentsMargins(12, 6, 6, 6)
        label = QLabel(title, header)
        label.setObjectName("OverlayDrawerTitle")
        row.addWidget(label, 1)
        self.btn_close = QPushButton("✕", header)
        self.btn_close.setObjectName("OverlayDrawerClose")
        self.btn_close.setToolTip("Close (Esc)")
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_close.clicked.connect(self.hide)
        row.addWidget(self.btn_close)
        layout.addWidget(header)

        self._toggle_action = QAction(title, self)
        self._toggle_action.setCheckable(True)
        self._toggle_action.triggered.connect(self.setVisible)
        self.hide()

    def setWidget(self, widget: QWidget):
        self._content = widget
        self.layout().addWidget(widget, 1)

    def toggleViewAction(self) -> QAction:
        return self._toggle_action

    def preferred_width(self) -> int:
        wanted = self.MIN_WIDTH
        if self._content is not None:
            wanted = max(wanted, self._content.minimumWidth(), self._content.sizeHint().width())
            # A panel that scrolls vertically only must be wide enough for what is inside it
            for area in self._content.findChildren(QScrollArea):
                inner = area.widget()
                if inner and area.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff:
                    bar = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
                    wanted = max(wanted, inner.minimumSizeHint().width() + bar)
        return min(wanted, self.MAX_WIDTH)

    def reposition(self):
        """Pin to the right edge, full height of the parent."""
        parent = self.parentWidget()
        width = min(self.preferred_width(), parent.width())
        self.setGeometry(parent.width() - width, 0, width, parent.height())

    def setVisible(self, visible: bool):
        if visible:
            for other in self.parentWidget().findChildren(OverlayDrawer):
                if other is not self and not other.isHidden():
                    other.hide()
            self.reposition()
        super().setVisible(visible)
        if visible:
            self.raise_()
        self._toggle_action.setChecked(not self.isHidden())

    # Input on the drawer stays on the drawer (no volume wheel, video context menu, etc.)
    def mousePressEvent(self, ev):
        ev.accept()

    def mouseReleaseEvent(self, ev):
        ev.accept()

    def mouseDoubleClickEvent(self, ev):
        ev.accept()

    def mouseMoveEvent(self, ev):
        ev.accept()

    def wheelEvent(self, ev):
        ev.accept()

    def contextMenuEvent(self, ev):
        ev.accept()

    def event(self, ev):
        # A hidden-to-shown content change can alter the width we want.
        if ev.type() == QEvent.Type.LayoutRequest and not self.isHidden():
            if self.width() != min(self.preferred_width(), self.parentWidget().width()):
                self.reposition()
        return super().event(ev)
