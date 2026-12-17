"""
Plan dock — Cursor-style markdown plan with todo checkboxes.
"""

import json
import os

from qt_api import QObject, Qt, QUrl, pyqtSignal, pyqtSlot
from qt_api import QDockWidget, QLabel

from classes.bridge_guard import guarded_slot
from classes.logger import log
from windows.embedded_web import attach_webkit_window_object, run_js, web_embed_backend


class PlanDockBridge(QObject):
    """Bridge between Python and the plan dock Web UI."""

    execute_requested = pyqtSignal(str)
    edit_plan_requested = pyqtSignal()

    @guarded_slot(str)
    def executePlan(self, plan_id: str = ""):
        self.execute_requested.emit(plan_id or "")

    @guarded_slot()
    def editPlanInPlanningMode(self):
        self.edit_plan_requested.emit()


class PlanDock(QDockWidget):
    """Single plan dock: full edit plan with markdown-style todos."""

    execute_requested = pyqtSignal(str)
    edit_plan_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("Plan", parent)
        self.setObjectName("dockPlan")
        self.setAllowedAreas(Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)

        self.current_plan = None
        self.bridge = None
        self.web_view = None
        self.channel = None
        self._embed_backend = web_embed_backend()
        self._page_loaded = False
        self._pending_js = []

        self._setup_ui()

    def _html_path(self) -> str:
        from classes import info
        return os.path.join(info.PATH, "plan_ui", "plan.html")

    def _setup_ui(self):
        self.setMinimumSize(280, 200)
        if self._embed_backend is None:
            label = QLabel(
                "Qt WebEngine and Qt WebKit are unavailable.\n"
                "Plan dock cannot display."
            )
            label.setAlignment(Qt.AlignCenter)
            self.setWidget(label)

    def _ensure_web_view(self) -> bool:
        """Lazily create the web view on first show/load so hidden PlanDock uses zero Chromium RAM."""
        if self.web_view is not None:
            return True
        if self._embed_backend is None:
            return False

        self.bridge = PlanDockBridge()
        self.bridge.execute_requested.connect(self.execute_requested.emit)
        self.bridge.edit_plan_requested.connect(self.edit_plan_requested.emit)

        html_path = self._html_path()

        if self._embed_backend == "webengine":
            from qt_api import QWebEngineView
            from qt_api import QWebChannel

            self.web_view = QWebEngineView()
            self.channel = QWebChannel()
            self.channel.registerObject("planDockBridge", self.bridge)
            self.web_view.page().setWebChannel(self.channel)
        else:
            from qt_api import QWebView

            self.web_view = QWebView()
            attach_webkit_window_object(self.web_view, "planDockBridge", self.bridge)

        self._page_loaded = False
        if hasattr(self.web_view, "loadFinished"):
            self.web_view.loadFinished.connect(self._on_page_loaded)

        if os.path.exists(html_path):
            self.web_view.load(QUrl.fromLocalFile(html_path))
        else:
            log.error("Plan dock HTML not found: %s", html_path)
            self.web_view.setHtml("<html><body><p>Plan UI not found.</p></body></html>")
            self._page_loaded = True

        self.setWidget(self.web_view)
        return True

    def _on_page_loaded(self, _ok=True) -> None:
        self._page_loaded = True
        pending = list(self._pending_js)
        self._pending_js.clear()
        for code in pending:
            run_js(self.web_view, self._embed_backend, code)

    def _eval_js(self, code: str) -> None:
        if not self.web_view or not self._embed_backend:
            return
        if self._page_loaded:
            run_js(self.web_view, self._embed_backend, code)
        else:
            self._pending_js.append(code)

    def showEvent(self, event):
        self._ensure_web_view()
        super().showEvent(event)

    def load_plan(self, plan) -> None:
        if not self._ensure_web_view():
            return
        try:
            if hasattr(plan, "to_dict"):
                plan_data = plan.to_dict()
            elif isinstance(plan, dict):
                plan_data = plan
            else:
                plan_data = {"title": str(plan), "steps": []}
            self.current_plan = plan_data
            plan_json = json.dumps(plan_data)
            self._eval_js("if(window.loadPlan) window.loadPlan(%s);" % json.dumps(plan_json))
            self.show()
            self.raise_()
        except Exception as e:
            log.error("Failed to load plan into dock: %s", e, exc_info=True)

    def update_step_status(self, step_id: str, status: str, error: str = "") -> None:
        if not self.web_view or not self._embed_backend or not step_id:
            return
        self._eval_js(
            "if(window.updateStepStatus) window.updateStepStatus(%s, %s, %s);"
            % (json.dumps(step_id), json.dumps(status or ""), json.dumps(error or "")),
        )
