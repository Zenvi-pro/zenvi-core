"""
 @file
 @brief This file loads the main window (i.e. the primary user-interface)
 @author Noah Figg <eggmunkee@hotmail.com>
 @author Jonathan Thomas <jonathan@openshot.org>
 @author Olivier Girard <olivier@openshot.org>

 @section LICENSE

 Copyright (c) 2008-2018 OpenShot Studios, LLC
 (http://www.openshotstudios.com). This file is part of
 OpenShot Video Editor (http://www.openshot.org), an open-source project
 dedicated to delivering high quality video editing and animation solutions
 to the world.

 OpenShot Video Editor is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, either version 3 of the License, or
 (at your option) any later version.

 OpenShot Video Editor is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.

 You should have received a copy of the GNU General Public License
 along with OpenShot Library.  If not, see <http://www.gnu.org/licenses/>.
 """

import functools
import json
import os
import re
import shutil
import sys
import uuid
import webbrowser
from time import sleep, time
from datetime import datetime
from uuid import uuid4
import zipfile
import threading

import openshot  # Python module for libopenshot (required video editing module installed separately)
from qt_api import (
    Qt, pyqtSignal, pyqtSlot, QCoreApplication, QTimer, QDateTime, QFileInfo, QEvent, QUrl
)
from qt_api import QIcon, QCursor, QKeySequence
from qt_api import file_exists, show_open_file_dialog
from qt_api import (
    QApplication, QMainWindow, QWidget, QDockWidget, QMenu,
    QMessageBox, QDialog, QFileDialog, QInputDialog,
    QAction, QActionGroup, QSizePolicy, QWidgetAction,
    QStatusBar, QToolBar, QToolButton,
    QLineEdit, QComboBox, QTextEdit, QShortcut, QTabBar, QTabWidget, QAbstractButton,
    QPlainTextEdit, QSpinBox, QDoubleSpinBox
)

from classes import exceptions, headless, info, qt_types, sentry, ui_util, updates, tabstops
from classes.auto_updater import AutoUpdater, get_update_manifest
from classes.update_installer import is_version_newer
from classes.app import get_app
from classes.qt_main_thread import invoke_on_gui
from classes.exporters.edl import export_edl
from classes.exporters.final_cut_pro import export_xml
from classes.importers.edl import import_edl
from classes.importers.final_cut_pro import import_xml
from classes.logger import log
from classes.metrics import track_metric_session, track_metric_screen
from classes.path_utils import comparable_local_path, native_display_path, normalized_local_path
from classes.query import File, Clip, Transition, Marker, Track, Effect
from classes import track_ops
from classes.settings import apply_openmp_settings, lib_default_thread_counts
from classes.clipboard import ClipboardManager
from classes.proxy_service import ProxyService
from classes.generation_queue import GenerationQueueManager
from classes.generation_service import GenerationService
from classes.thumbnail import httpThumbnailServerThread, httpThumbnailException
from classes.timeline import TimelineSync
from classes.docking import DockingMixin
from themes.manager import ThemeName
from themes.cosmic.tokens import px as tokens_px
from windows.models.effects_model import EffectsModel
from windows.models.emoji_model import EmojisModel
from windows.models.files_model import FilesModel
from windows.views.optimized_preview_menu import optimized_preview_icon, populate_optimized_preview_menu
from windows.models.transition_model import TransitionsModel
from windows.audio_recording import AudioRecordingDockContent, RECORDING_DOCK_MIN_WIDTH
from windows.preview_thread import PreviewParent
from windows.agent_selector_button import AgentSelectorButton
from windows.update_panel import UpdatePanel
from windows.update_status_button import (
    UpdateStatusButton, STATE_DOWNLOADING, STATE_READY, STATE_FAILED,
    STATE_HIDDEN,
)
from windows.scope_panel import WaveformDockContent, HistogramDockContent, VectorscopeDockContent, AudioMeterWidget, AudioLevelsDockContent
from windows.video_widget import VideoWidget
from windows.views.effects_listview import EffectsListView
from windows.views.effects_treeview import EffectsTreeView
from windows.views.emojis_listview import EmojisListView
from windows.views.files_listview import FilesListView
from windows.views.files_treeview import FilesTreeView
from windows.views.properties_tableview import PropertiesTableView, SelectionLabel
from windows.views.timeline import TimelineView
from windows.views.timeline_backend.enums import MenuCopy, MenuSlice
from windows.views.transitions_listview import TransitionsListView
from windows.views.transitions_treeview import TransitionsTreeView
from windows.views.tutorial import TutorialManager

# Shipped Simple View / default window_state_v2 blob (must match _default.settings).
_DEFAULT_WINDOW_STATE = (
    "AAAA/wAAAAD9AAAAAwAAAAAAAAEnAAAC3/wCAAAAA/wAAAJeAAAApwAAAAAA////+gAAAAACAAAAAfsAAAAYAGQAbwBjAGsASwBlAHkAZgByAGEAbQBlAAAAAAD/////AAAAAAAAAAD7AAAAHABkAG8AYwBrAFAAcgBvAHAAZQByAHQAaQBlAHMAAAAAJwAAAt8AAAChAP////sAAAAYAGQAbwBjAGsAVAB1AHQAbwByAGkAYQBsAgAABUQAAAF6AAABYAAAANwAAAABAAABHAAAAUD8AgAAAAH7AAAAGABkAG8AYwBrAEsAZQB5AGYAcgBhAG0AZQEAAAFYAAAAFQAAAAAAAAAAAAAAAgAABEYAAALC/AEAAAAC/AAAAAAAAARGAAAA+gD////8AgAAAAL8AAAAPQAAAa4AAACvAP////wBAAAAAvwAAAAAAAABwQAAAJcA////+gAAAAACAAAABPsAAAASAGQAbwBjAGsARgBpAGwAZQBzAQAAAAD/////AAAAkgD////7AAAAHgBkAG8AYwBrAFQAcgBhAG4AcwBpAHQAaQBvAG4AcwEAAAAA/////wAAAJIA////+wAAABYAZABvAGMAawBFAGYAZgBlAGMAdABzAQAAAAD/////AAAAkgD////7AAAAFABkAG8AYwBrAEUAbQBvAGoAaQBzAQAAAAD/////AAAAkgD////7AAAAEgBkAG8AYwBrAFYAaQBkAGUAbwEAAAHHAAACfwAAAEcA////+wAAABgAZABvAGMAawBUAGkAbQBlAGwAaQBuAGUBAAAB8QAAAQ4AAACWAP////sAAAAiAGQAbwBjAGsAQwBhAHAAdABpAG8AbgBFAGQAaQB0AG8AcgAAAANtAAAA2QAAAFgA////AAAERgAAAAEAAAABAAAAAgAAAAEAAAAC/AAAAAEAAAACAAAAAQAAAA4AdABvAG8AbABCAGEAcgEAAAAA/////wAAAAAAAAAA"
)


def _report_media_left_out(parent, summary):
    """Say which sources an EDL / XML import skipped (not found, or unreadable)."""
    left_out = sorted({str(p) for p in ((summary or {}).get("missing") or []) if p})
    if not left_out:
        return
    _ = get_app()._tr
    listed = "\n".join(left_out[:10])
    if len(left_out) > 10:
        listed += "\n..."
    QMessageBox.warning(
        parent, _("Import"),
        _("These media files could not be opened and their clips were left out:") + "\n\n" + listed)


class MainWindow(updates.UpdateWatcher, DockingMixin, QMainWindow):
    """ This class contains the logic for the main window widget """

    # Path to ui file
    ui_path = os.path.join(info.PATH, 'windows', 'ui', 'main-window.ui')

    previewFrameSignal = pyqtSignal(int)
    refreshFrameSignal = pyqtSignal()
    refreshFilesSignal = pyqtSignal()
    refreshTransitionsSignal = pyqtSignal()
    refreshEffectsSignal = pyqtSignal()
    LoadFileSignal = pyqtSignal(str)
    PlaySignal = pyqtSignal()
    PauseSignal = pyqtSignal()
    StopSignal = pyqtSignal()
    SeekSignal = pyqtSignal(int)
    LoadTimelineAndSeekSignal = pyqtSignal(int)
    SpeedSignal = pyqtSignal(float)
    SeekPreviousFrame = pyqtSignal()
    SeekNextFrame = pyqtSignal()
    PlayPauseToggleSignal = pyqtSignal()
    RecoverBackup = pyqtSignal()
    FoundVersionSignal = pyqtSignal(str)
    UpdateReadySignal = pyqtSignal(str)
    # version, percent (-1 = size unknown), bytes downloaded, total bytes
    UpdateProgressSignal = pyqtSignal(str, int, int, int)
    UpdateFailedSignal = pyqtSignal(str, str)
    TransformSignal = pyqtSignal(list)
    KeyFrameTransformSignal = pyqtSignal(str, str)
    SelectRegionSignal = pyqtSignal(str)
    MaxSizeChanged = pyqtSignal(object)
    RunScopeSignal = pyqtSignal(int, bool, bool, bool, bool, object, object, object)   # Route scope GetFrame to worker thread to avoid mutex contention
    InsertKeyframe = pyqtSignal()
    OpenProjectSignal = pyqtSignal(str)
    # Emitted with the new project file path (or "" for an unsaved project)
    # whenever the user opens, creates, or save-as's a project.  The AI chat
    # dock listens to this so each project gets its own chat sessions.
    projectChanged = pyqtSignal(str)
    ThumbnailUpdated = pyqtSignal(str, int)
    FileUpdated = pyqtSignal(str)
    TimelineZoom = pyqtSignal(float)     # Signal to zoom into timeline from zoom slider
    TimelineScrolled = pyqtSignal(list)  # Scrollbar changed signal from timeline
    TimelineResize = pyqtSignal()  # Timeline length changed signal from timeline
    TimelineScroll = pyqtSignal(float)   # Signal to force scroll timeline to specific point
    TimelineCenter = pyqtSignal()        # Signal to force center scroll on playhead
    TimelineDragPreview = pyqtSignal(object)  # Live clip-drag overrides for the overview (or None to clear)
    TrimPreviewMode = pyqtSignal()
    TimelinePreviewMode = pyqtSignal()
    SelectionAdded = pyqtSignal(str, str, bool)  # Signal to add a selection
    SelectionRemoved = pyqtSignal(str, str)      # Signal to remove a selection
    SelectionChanged = pyqtSignal()      # Signal after selections have been changed (added/removed)
    SetKeyframeFilter = pyqtSignal(str)     # Signal to only show keyframes for the selected property
    IgnoreUpdates = pyqtSignal(bool, bool)     # Signal to let widgets know to ignore updates (i.e. batch updates)
    WaitCursorSignal = pyqtSignal(bool)
    ThemeChangedSignal = pyqtSignal(object)     # Signal when theme is changed

    # Save window settings on close
    def closeEvent(self, event):
        app = get_app()

        # Prompt user to save (if needed). A headless session never asks:
        # shutdown_headless_tool decides whether to save.
        if app.project.needs_save() and not headless.is_active():
            log.info('Prompt user to save project')
            # Translate object
            _ = app._tr

            # Handle exception
            ret = QMessageBox.question(
                self,
                _("Unsaved Changes"),
                _("Save changes to project before closing?"),
                QMessageBox.Cancel | QMessageBox.No | QMessageBox.Yes)
            if ret == QMessageBox.Yes:
                # Save project
                self.actionSave_trigger()
                event.accept()
            elif ret == QMessageBox.Cancel:
                # Show tutorial again, if any
                if self.tutorial_manager:
                    self.tutorial_manager.re_show_dialog()
                # User canceled prompt - don't quit
                self._restart_for_update = False
                event.ignore()
                return
            else:
                # Don't Save — discard untitled crash recovery so the next
                # clean launch does not resurrect this work.
                if not app.project.current_filepath:
                    self._set_restore_draft_history_key("")
                    if os.path.exists(info.BACKUP_FILE):
                        try:
                            os.unlink(info.BACKUP_FILE)
                        except Exception:
                            log.warning(
                                "Could not delete backup after discard: %s",
                                info.BACKUP_FILE, exc_info=True)

        # If already shutting down, ignore
        # Some versions of Qt fire this CloseEvent() method twice
        if self.shutting_down:
            log.debug("Already shutting down, skipping the closeEvent() method")
            return

        # Call the class implementation directly so closeEvent() remains usable
        # with lightweight duck-typed test doubles that don't bind methods.
        MainWindow._shutdown(self)

    def _shutdown(self):
        """Perform shutdown without prompting (used by closeEvent and app cleanup)."""
        app = get_app()
        if self.shutting_down:
            log.debug("Already shutting down, skipping the shutdown routine")
            return
        self.shutting_down = True

        # Tear down in a helper so the lock file is released no matter what.
        try:
            self._shutdown_sequence(app)
        except Exception:
            log.error("Error while shutting down; releasing the lock file anyway",
                      exc_info=True)
        finally:
            # Leaving the lock file behind makes the *next* launch report a crash
            # that never happened, and sends it through libopenshot_crash_recovery().
            self.destroy_lock_file()

        # If this shutdown was triggered by "Restart to Update", start the
        # installer helper now (after the lock file is gone, so the reopened
        # Zenvi doesn't mistake this clean exit for a crash). It waits for
        # this process to exit before installing, then opens Zenvi again.
        if getattr(self, "_restart_for_update", False):
            self._relaunch_for_update()

    def _shutdown_sequence(self, app):
        """Stop threads and release libopenshot resources. Only called by closeEvent().

        Every step here can raise, and destroy_lock_file() used to be the last
        statement of closeEvent() -- so a single failure anywhere in this sequence
        left the lock file in place and the next launch blamed a phantom crash.
        """
        # Log the exit routine
        log.info('---------------- Shutting down -----------------')

        # A launch arriving now must start its own window rather than hand its
        # files to this one on its way out (it would answer, then vanish).
        try:
            server = getattr(app, "instance_server", None)
            if server is not None:
                server.close()
        except Exception:
            log.debug("Failed to close the single-instance server", exc_info=True)

        # Stop answering external agents first: the MCP discovery file goes
        # away before the editor they would drive starts tearing down.
        try:
            from classes.agent_mcp_server import get_mcp_server
            get_mcp_server().stop()
        except Exception:
            log.debug("Failed to stop the in-app MCP server", exc_info=True)

        # Stop the background updater so a download in flight aborts cleanly
        # instead of writing into a .part file we are about to orphan
        if getattr(self, "_auto_updater", None):
            self._auto_updater.stop()
        # Flush and close UI trace recorder, if enabled
        if getattr(self, "ui_trace_recorder", None):
            self.ui_trace_recorder.close()

        if self.tutorial_manager:
            # Close any tutorial dialogs (if any)
            self.tutorial_manager.hide_dialog()
            self.tutorial_manager.exit_manager()

        # Save settings
        self.save_settings()

        # Track end of session
        track_metric_session(False)

        # Disable video caching
        openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = False

        # An assistant export encodes on its own thread: stop it before
        # libopenshot is torn down under it.
        export_module = sys.modules.get("windows.export")
        if export_module is not None and not export_module.cancel_headless_exports(wait_seconds=60):
            # Not waited for indefinitely: an encoder stuck in one frame would keep the app from ever closing.
            log.warning("An assistant export is still encoding after 60 s; shutting down anyway")

        # Stop AI chat thread early so its wait overlaps with the rest of shutdown
        if getattr(self, "dockAIChat", None):
            self.dockAIChat._stop_all_threads()

        # Stop stock-media search/download threads
        if getattr(self, "dockPexels", None):
            try:
                self.dockPexels._cleanup_threads()
            except Exception:
                pass
        if getattr(self, "dockFreesound", None):
            try:
                self.dockFreesound._cleanup_threads()
            except Exception:
                pass

        # Stop background file indexing workers
        if getattr(self, "files_model", None):
            try:
                self.files_model._stop_active_indexers()
            except Exception:
                pass
            try:
                self.files_model._stop_thumbnail_worker()
            except Exception:
                log.debug("Failed to stop the Project Files thumbnail worker", exc_info=True)

        # Stop minimap geometry worker (closeEvent may not run on app exit)
        if getattr(self, "sliderZoomWidget", None):
            try:
                worker = getattr(self.sliderZoomWidget, "_minimap_worker", None)
                if worker is not None:
                    worker.stop()
                    worker.wait(1000)
            except Exception:
                pass

        # Stop threads
        self.StopSignal.emit()

        # Stop timeline background workers (such as the thumbnail thread) before Qt
        # begins destroying child widgets, to avoid QThread warnings on shutdown.
        # Guarded like its neighbours above: by this point Qt may already have
        # destroyed the TimelineView's C++ half, and getattr() on a dead sip
        # wrapper raises RuntimeError rather than returning the default. That
        # exception used to escape closeEvent and skip everything below —
        # thread shutdown, the lock file, and the chat dock's worker/CLI
        # teardown — aborting the process with "QThread: Destroyed while thread
        # is still running".
        try:
            from qt_api import isdeleted
            timeline_widget = getattr(self, "timeline", None)
            if timeline_widget and getattr(timeline_widget, "thumbnail_manager", None):
                if not isdeleted(timeline_widget.thumbnail_manager):
                    thread = getattr(timeline_widget.thumbnail_manager, "_thread", None)
                    log.info(
                        "Shutdown timeline thumbnail thread running=%s",
                        thread.isRunning() if thread is not None else None,
                    )
                    timeline_widget.thumbnail_manager.shutdown()
        except Exception:
            log.debug("Failed to shut down the timeline thumbnail manager", exc_info=True)

        # Stop thumbnail server thread (if any)
        if self.http_server_thread:
            self.http_server_thread.kill()

        # Stop Optimize Preview transcode workers (if any)
        if getattr(self, "proxy_service", None):
            self.proxy_service.shutdown()

        # Stop generation queue worker thread (if any)
        if getattr(self, "generation_queue", None):
            self.generation_queue.shutdown()

        # Cleanup temporary generation source files
        if getattr(self, "generation_service", None):
            self.generation_service.shutdown()
            self.generation_service.cleanup_temp_files()

        # Stop ZMQ polling thread (if any)
        # Stop background render manager (Phase 5)
        try:
            mgr = getattr(self, "background_render_manager", None)
            if mgr is not None:
                mgr.stop()
                self.background_render_manager = None
        except Exception:
            log.debug("Failed to stop background render manager", exc_info=True)

        # Stop ZMQ polling thread (if any); join so it exits before Qt tears down (reduces Windows RPC_E_DISCONNECTED on exit).
        if app.logger_libopenshot:
            app.logger_libopenshot.kill()
            app.logger_libopenshot.join(timeout=3.0)

        # Process any queued events
        QCoreApplication.processEvents()

        # Stop preview thread (and wait for it to end)
        if self.preview_thread:
            if self.preview_parent and getattr(self.preview_parent, "background", None):
                log.info(
                    "Shutdown preview thread running=%s",
                    self.preview_parent.background.isRunning(),
                )
            self.preview_thread.player.CloseAudioDevice()
            self.preview_thread.kill()
            from qt_api import isdeleted
            if self.videoPreview and not isdeleted(self.videoPreview):
                self.videoPreview.deleteLater()
            self.videoPreview = None
            self.preview_parent.Stop()
            bg = getattr(self.preview_parent, "background", None)
            if bg is not None and bg.isRunning():
                log.warning("Preview thread still running after Stop(); terminating")
                bg.terminate()
                bg.wait(1000)

        # Clean-up Timeline
        if self.timeline_sync and hasattr(self.timeline_sync, 'timeline'):
            # Clear all clips & close all readers
            self.timeline_sync.timeline.Close()
            self.timeline_sync.timeline.Clear()
            self.timeline_sync.timeline = None

    def _set_restore_project_path(self, file_path):
        """Remember which named project to reopen on the next launch.

        Crash cannot flush settings, so this must be written immediately on
        open/save/new — not only on quit. Untitled backups live in
        ``info.BACKUP_FILE`` and must never be stored here.
        """
        from classes import session_restore
        session_restore.set_restore_project_path(get_app().get_settings(), file_path)

    def _set_restore_draft_history_key(self, draft_key):
        """Remember the untitled chat bucket while a crash backup may exist."""
        from classes import session_restore
        session_restore.set_restore_draft_history_key(
            get_app().get_settings(), draft_key
        )

    def _load_blank_project(self):
        """Load a blank project so the timeline has real project data."""
        get_app().project.load("")
        self.actionUndo.setEnabled(False)
        self.actionRedo.setEnabled(False)
        self.actionClearHistory.setEnabled(False)
        self.SetWindowTitle()

    def flush_project_to_disk(self):
        """Overwrite the live .zvn or backup.zvn without a Recovery zip.

        Used after indexing finishes so index_id / summaries hit disk before
        the idle autosave timer. Must not call save_project() — that creates
        a new File → Recovery zip per clip.
        """
        from classes import session_restore
        if headless.is_active():
            # A headless session writes the project only when a tool asks.
            return
        app = get_app()
        if not session_restore.should_flush_after_indexing(
            app.project.needs_save(),
            getattr(app, "_generation_in_progress", False),
        ):
            return
        path, backup_only = session_restore.flush_target(app.project.current_filepath)
        try:
            if backup_only:
                app.project.save(path, backup_only=True)
                log.info("Flushed untitled backup after indexing: %s", path)
                try:
                    chat = getattr(self, "dockAIChat", None)
                    draft_key = getattr(chat, "_draft_history_key", "") or ""
                    if draft_key:
                        self._set_restore_draft_history_key(draft_key)
                except Exception:
                    pass
            else:
                with self.lock:
                    s = app.get_settings()
                    app.updates.save_history(app.project, s.get("history-limit"))
                    app.project.save(path)
                log.info("Flushed project to disk after indexing: %s", path)
        except Exception:
            log.warning("Failed to flush project after indexing", exc_info=True)

    def schedule_flush_project_to_disk(self, delay_ms=1000):
        """Debounce in-place saves when several indexes finish in a burst."""
        timer = getattr(self, "_flush_project_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self.flush_project_to_disk)
            self._flush_project_timer = timer
        timer.start(max(0, int(delay_ms)))

    def _recover_untitled_backup(self):
        """Load backup.zvn as unsaved untitled work after a crash.

        Must not go through ``open_project``: that clears temporary files,
        which deletes the backup before it can be read. Must not emit
        ``projectChanged("")``: that is File → New and wipes the draft chat.
        """
        app = get_app()
        _ = app._tr
        log.info("Recovering untitled backup: %s", info.BACKUP_FILE)
        try:
            app.project.load(info.BACKUP_FILE)
        except Exception:
            log.error("Failed to load untitled backup", exc_info=True)
            self._set_restore_draft_history_key("")
            self._load_blank_project()
            return

        # Keep this untitled so Save still prompts; do not treat backup.zvn
        # as a named project.
        app.project.current_filepath = None
        app.project.has_unsaved_changes = True

        app.updates.load_history(app.project)
        self.refreshFilesSignal.emit()
        self.refreshFrameSignal.emit()
        try:
            self.MaxSizeChanged.emit(self.videoPreview.size())
        except Exception:
            pass
        self.load_recent_menu()
        self.SetWindowTitle()

        draft_key = app.get_settings().get("restore_draft_history_key") or ""
        chat = getattr(self, "dockAIChat", None)
        if chat is not None and draft_key.startswith("draft:"):
            try:
                chat.restore_draft(draft_key)
            except Exception:
                log.warning("Failed to restore untitled draft chat", exc_info=True)

        status = getattr(self, "statusBar", None)
        if status is not None:
            status.showMessage(
                _("Recovered unsaved project from before Zenvi closed."), 8000)

    def recover_backup(self):
        """Restore the previous session, or a crash backup of untitled work."""
        from classes import session_restore
        log.info("recover_backup")

        kind, path = session_restore.choose_restore_target(
            get_app().get_settings(),
            os.path.exists(info.BACKUP_FILE),
        )

        if kind == "untitled_backup":
            self._recover_untitled_backup()
            return

        # Leftover draft key after a clean launch is useless — clear it.
        self._set_restore_draft_history_key("")

        if kind == "named":
            log.info("Restoring previous project: %s", path)
            self.open_project(path)
            return

        if kind == "missing":
            log.info("Previous project is missing: %s", path)
            self._set_restore_project_path("")
            self.remove_recent_project(path)
            self.load_recent_menu()
            status = getattr(self, "statusBar", None)
            if status is not None:
                _ = get_app()._tr
                status.showMessage(
                    _("Project %s is missing (it may have been moved or deleted). "
                      "It has been removed from the Recent Projects menu." % path),
                    5000)

        # Always load a blank project so the timeline gets real project data
        # (layers, fps, etc.). Without this, the JS uses hardcoded defaults.
        self._load_blank_project()

    def create_lock_file(self):
        """Create a lock file"""
        if headless.is_active():
            # The lock (and the scratch clean-up below) is crash detection for
            # the desktop window, which may be running alongside.
            return
        lock_path = os.path.join(info.USER_PATH, ".lock")
        # Check if it already exists
        if os.path.exists(lock_path):
            # Recovery parses libopenshot.log, which a hard crash can leave
            # truncated or binary. It only feeds a metric, so a failure here must
            # never stop the app from launching -- otherwise one crash makes the
            # app permanently unstartable.
            try:
                last_log_line = exceptions.libopenshot_crash_recovery()
            except Exception:
                log.warning("Crash recovery failed to read libopenshot.log", exc_info=True)
                last_log_line = ""
            if last_log_line:
                log.error(f"Unhandled crash detected: {last_log_line}")
            else:
                log.warning(f"Unhandled shutdown detected: No Log Found")
            self.destroy_lock_file()
        else:
            # Normal startup, clear thumbnails
            self.clear_temporary_files()

        # Reset Sentry component (it can be temporarily changed to libopenshot during
        # the call to libopenshot_crash_recovery above)
        sentry.set_tag("component", "zenvi")

        # Write lock file (try a few times if failure)
        lock_value = str(uuid4())
        for attempt in range(5):
            try:
                # Create lock file
                with open(lock_path, 'w') as f:
                    f.write(lock_value)
                log.debug("Wrote value %s to lock file %s", lock_value, lock_path)
                break
            except OSError:
                log.debug("Failed to write lock file (attempt: %d)", attempt, exc_info=1)
                sleep(0.25)

    def destroy_lock_file(self):
        """Destroy the lock file"""
        if headless.is_active():
            return
        lock_path = os.path.join(info.USER_PATH, ".lock")

        # Remove file (try a few times if failure)
        for attempt in range(5):
            try:
                os.remove(lock_path)
                log.debug("Removed lock file {}".format(lock_path))
                break
            except FileNotFoundError:
                break
            except OSError:
                log.debug('Failed to destroy lock file (attempt: %s)' % attempt, exc_info=1)
                sleep(0.25)

    def _relaunch_for_update(self):
        """Hand the update staged by AutoUpdater to the installer helper.

        The helper waits for this process to exit, installs (with a rollback)
        and opens Zenvi again -- the new version, or this one if installing
        failed. Starting a second Zenvi here instead, as this used to, ran it
        alongside this one's teardown while it swapped the app on disk.
        """
        if getattr(sys, "frozen", False):
            try:
                from classes import update_installer
                if update_installer.apply_pending_update(wait_pid=os.getpid(), user_requested=True):
                    log.info("Update helper started; it installs the update once Zenvi has quit")
                    return
                log.warning("No update could be handed to the installer; restarting as is")
            except Exception:
                log.error("Failed to start the update helper; restarting as is", exc_info=True)
        self._relaunch_app()

    def _relaunch_app(self):
        """Start a new Zenvi (nothing to install): this one is quitting."""
        import subprocess

        try:
            if getattr(sys, "frozen", False):
                # Frozen build: re-launch via the bundle's real entry point when
                # we can find one (macOS .app), otherwise fall back to the
                # frozen executable itself.
                bundle = None
                path = os.path.abspath(sys.executable)
                while path and path != os.path.dirname(path):
                    if path.endswith(".app"):
                        bundle = path
                        break
                    path = os.path.dirname(path)

                if bundle and sys.platform == "darwin":
                    subprocess.Popen(["open", "-n", bundle])
                elif os.environ.get("APPIMAGE"):
                    # sys.executable lives in this AppImage's mount, which
                    # disappears when this process exits.
                    subprocess.Popen([os.environ["APPIMAGE"]], start_new_session=True)
                else:
                    subprocess.Popen([sys.executable])
            else:
                # Running from source (e.g. via run.sh)
                subprocess.Popen([sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:])
            log.info("Spawned a new Zenvi instance")
        except Exception:
            log.error("Failed to relaunch Zenvi", exc_info=True)

    def actionNew_trigger(self):

        app = get_app()
        _ = app._tr  # Get translation function

        # Do we have unsaved changes?
        if app.project.needs_save():
            ret = QMessageBox.question(
                self,
                _("Unsaved Changes"),
                _("Save changes to project first?"),
                QMessageBox.Cancel | QMessageBox.No | QMessageBox.Yes)
            if ret == QMessageBox.Yes:
                # Save project
                self.actionSave_trigger()
            elif ret == QMessageBox.Cancel:
                # User canceled prompt
                return

        self.new_project()

    def new_project(self):
        """Start a new empty project: File > New Project after its unsaved-changes prompt.

        Discards the current project data and undo history; callers decide
        about unsaved changes first (the menu asks, the agent tool refuses).
        """
        app = get_app()

        # Stop preview thread
        self.SpeedSignal.emit(0)
        self.PauseSignal.emit()

        # Reset selections
        self.clearSelections()

        # Process all events
        QCoreApplication.processEvents()

        # Clear any previous thumbnails
        self.clear_temporary_files()

        # clear data and start new project
        app.project.load("")
        app.updates.reset()
        self.updateStatusChanged(False, False)

        # Load recent projects again
        self.load_recent_menu()

        # Refresh files views
        self.refreshFilesSignal.emit()
        log.info("New Project created.")

        # Notify listeners that the active project changed.
        try:
            self.projectChanged.emit("")
        except Exception:
            pass

        # Next launch should stay on a blank start screen.
        self._set_restore_project_path("")
        self._set_restore_draft_history_key("")

        # Set Window title
        self.SetWindowTitle()

        # Seek to frame 0
        self.SeekSignal.emit(1)

        # Update max size (for fast previews)
        self.MaxSizeChanged.emit(self.videoPreview.size())

    def actionAnimatedTitle_trigger(self):
        # show dialog
        from windows.animated_title import AnimatedTitle
        if self.open_dialog_page("animated-title", get_app()._tr("Animated Title"), AnimatedTitle):
            return
        win = AnimatedTitle()
        # Run the dialog event loop - blocking interaction on this window during that time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('animated title add confirmed')
        else:
            log.info('animated title add cancelled')

    def actionAnimation_trigger(self):
        # show dialog
        from windows.animation import Animation
        if self.open_dialog_page("animation", get_app()._tr("Animation"), Animation):
            return
        win = Animation()
        # Run the dialog event loop - blocking interaction on this window during that time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('animation confirmed')
        else:
            log.info('animation cancelled')

    def actionTitle_trigger(self):
        # show dialog
        from windows.title_editor import TitleEditor
        if self.open_dialog_page("title-editor", get_app()._tr("Title"), TitleEditor):
            return
        win = TitleEditor()
        # Run the dialog event loop - blocking interaction on this window during that time
        win.exec_()

    def actionEditTitle_trigger(self):
        # Loop through selected files (set 1 selected file if more than 1)
        for f in self.selected_files():
            if f.data.get("path").endswith(".svg"):
                file_path = f.data.get("path")
                file_id = f.id
                break

        if not file_path:
            return

        # show dialog for editing title
        from windows.title_editor import TitleEditor
        if self.open_dialog_page(
                "title-edit:%s" % file_path, get_app()._tr("Edit Title"),
                lambda: TitleEditor(edit_file_path=file_path),
                on_closed=lambda: self.FileUpdated.emit(file_id)):
            return  # the thumbnail refreshes when the tab closes
        win = TitleEditor(edit_file_path=file_path)
        # Run the dialog event loop - blocking interaction on this window during that time
        win.exec_()

        # Update file thumbnail
        self.FileUpdated.emit(file_id)

        # Force update of clips
        for c in Clip.filter(file_id=file_id):
            # update clip
            c.data["reader"]["path"] = file_path
            c.save()

            # Emit thumbnail update signal (to update timeline thumb image)
            self.ThumbnailUpdated.emit(c.id, 1)

        # Update preview
        self.refreshFrameSignal.emit()

    def actionClearAllCache_trigger(self):
        """ Clear all timeline cache - deep clear """
        self.timeline_sync.timeline.ClearAllCache(True)

    def actionDuplicate_trigger(self):
        """Duplicate either the selected file in filesView or the timeline selection."""

        # Check if filesView has focus
        if self.filesView.hasFocus():
            file_path = None

            # Loop through selected files and find the first .svg file
            for f in self.selected_files():
                if f.data.get("path").endswith(".svg"):
                    file_path = f.data.get("path")
                    break

            if not file_path:
                return

            # Show dialog for editing title
            from windows.title_editor import TitleEditor
            win = TitleEditor(edit_file_path=file_path, duplicate=True)
            # Run the dialog event loop (blocking interaction on this window during that time)
            return win.exec_()

        # If filesView doesn't have focus, duplicate timeline selections
        # at the current cursor position
        else:
            # Not copyAll(): a highlighted chat transcript would take that Copy and
            # pasteAll() would paste stale clipboard content.
            self.timeline.Copy_Triggered(MenuCopy.ALL, self.selected_clips, self.selected_transitions, [])
            self.pasteAll()

    def actionClearWaveformData_trigger(self):
        """Clear audio data from current project"""
        from classes.waveform import clear_waveform_data
        clear_waveform_data()
        get_app().window.actionClearWaveformData.setEnabled(False)

    def actionClearHistory_trigger(self):
        """Clear history for current project"""
        project = get_app().project
        project.has_unsaved_changes = True
        get_app().updates.reset()
        log.info('History cleared')

    def actionClearOptimizedFiles_trigger(self):
        """Delete and unlink internal optimized files for the current project"""
        _ = get_app()._tr
        ret = QMessageBox.question(
            self,
            _("Delete Optimized Videos?"),
            _("Delete optimized videos from this project's assets folder?"),
            QMessageBox.No | QMessageBox.Yes,
        )
        if ret != QMessageBox.Yes:
            return
        self.proxy_service.delete_internal_project_proxy_files()

    def _refresh_clear_menu_action_states(self):
        has_internal_optimized = bool(
            getattr(self, "proxy_service", None)
            and self.proxy_service.has_internal_project_proxy_files()
        )
        self.actionClearOptimizedFiles.setEnabled(has_internal_optimized)

    def save_project(self, file_path, raise_errors=False):
        """ Save a project to a file path, and refresh the screen

        With raise_errors the failure is raised to the caller (agent tools)
        instead of being shown in a warning dialog.
        """
        with self.lock:
            app = get_app()
            _ = app._tr  # Get translation function

            previous_filepath = getattr(app.project, "current_filepath", None) or ""

            try:
                from classes import project_lock
                free, holder = project_lock.may_save(file_path)
                if not free:
                    raise RuntimeError(project_lock.in_use_message(file_path, holder)
                                       + " Or save under another name.")

                # Update history in project data
                s = app.get_settings()
                app.updates.save_history(app.project, s.get("history-limit"))

                # Save recovery file
                self.save_recovery(file_path)

                # Save project to file
                app.project.save(file_path)

                log.info("Saved project %s", file_path)

            except Exception as ex:
                log.error("Couldn't save project %s", file_path, exc_info=1)
                if raise_errors:
                    raise
                # Capture the message now: invoke_on_gui may defer _warn to run
                # after this except block exits, and Python auto-deletes the
                # "as ex" binding at that point, which would make a closure
                # over `ex` itself raise instead of showing the dialog.
                error_message = str(ex)

                def _warn():
                    QMessageBox.warning(self, _("Error Saving Project"), error_message)

                invoke_on_gui(_warn, context=self)
                return

            def _after_save():
                self.SetWindowTitle()
                self.load_recent_menu()
                self._set_restore_project_path(file_path)
                self._set_restore_draft_history_key("")
                try:
                    if (file_path or "") != previous_filepath:
                        self.projectChanged.emit(file_path or "")
                except Exception:
                    pass

            invoke_on_gui(_after_save, context=self)

    def save_recovery(self, file_path):
        """Saves the project and manages recovery files based on configured limits."""
        app = get_app()
        s = app.get_settings()
        max_files = s.get("recovery-limit")
        daily_limit = int(max_files * 0.7)
        historical_limit = max_files - daily_limit  # Remaining for previous days

        # The zip snapshots the version this save is about to overwrite. A first
        # save or a Save As to a new path has none yet; opening the archive first
        # left an empty zip that File > Recovery offered as a previous version.
        if not os.path.exists(file_path):
            return

        folder_path, file_name = os.path.split(file_path)
        file_name, file_ext = os.path.splitext(file_name)

        timestamp = int(time())
        recovery_filename = f"{timestamp}-{file_name}.zip"
        recovery_path = os.path.join(info.RECOVERY_PATH, recovery_filename)

        try:
            with zipfile.ZipFile(recovery_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(file_path, os.path.basename(file_path))
            log.debug(f"Zipped recovery file created: {recovery_path}")
            self.manage_recovery_files(daily_limit, historical_limit, file_name)
        except Exception as e:
            log.error(f"Failed to create zipped recovery file {recovery_path}: {e}")
            try:
                os.unlink(recovery_path)
            except OSError:
                pass

    def manage_recovery_files(self, daily_limit, historical_limit, file_name):
        """Ensures recovery files adhere to the configured daily and historical limits."""
        recovery_files = sorted(
            ((f, os.path.getmtime(os.path.join(info.RECOVERY_PATH, f)))
             for f in os.listdir(info.RECOVERY_PATH)
             if f.endswith((".zip",) + info.ALL_PROJECT_EXTS)),
            key=lambda x: x[1],
            reverse=True
        )

        project_recovery_files = [
            (f, mod_time) for f, mod_time in recovery_files
            if f"-{file_name}" in f
        ]

        daily_files = []
        historical_files = set()
        retained_files = set()
        now = datetime.now()

        for f, mod_time in project_recovery_files:
            mod_datetime = datetime.fromtimestamp(mod_time)

            if mod_datetime.date() == now.date() and len(daily_files) < daily_limit:
                daily_files.append(f)
                retained_files.add(f)
            elif mod_datetime.date() < now.date() and len(historical_files) < historical_limit:
                if mod_datetime.date() not in historical_files:
                    historical_files.add(mod_datetime.date())
                    retained_files.add(f)

        for f, _ in project_recovery_files:
            if f not in retained_files:
                file_path = os.path.join(info.RECOVERY_PATH, f)
                try:
                    os.unlink(file_path)
                    log.info(f"Deleted excess recovery file: {file_path}")
                except Exception as e:
                    log.error(f"Failed to delete file {file_path}: {e}")

    def open_project(self, file_path, clear_thumbnails=True, interactive=True):
        """ Open a project from a file path, and refresh the screen

        interactive=False (agent tools): no "Save changes?" prompt (the caller
        already decided), no missing-media dialog (missing files stay listed in
        ``project.last_missing_media``), and a load failure is raised instead of
        shown in a dialog. Returns True when the project was loaded.
        """

        app = get_app()
        settings = app.get_settings()
        # Set default load-project path to this path.
        settings.setDefaultPath(settings.actionType.LOAD, file_path)
        _ = app._tr  # Get translation function

        # First check for empty file_path (probably user cancellation)
        if not file_path:
            # Ignore the request
            return False

        # Stop preview thread
        self.SpeedSignal.emit(0)
        self.PauseSignal.emit()

        # Clear preview selections
        self.videoPreview.clearTransformState()

        # Reset selections
        self.clearSelections()

        # Process all events
        QCoreApplication.processEvents()

        # Do we have unsaved changes?
        if interactive and app.project.needs_save() and headless.is_active():
            # Nobody can answer the prompt, and neither saving nor discarding
            # is safe to guess: keep the current project, as Cancel would.
            # (open_project_tool settles unsaved changes itself: interactive=False.)
            headless.report(
                "did not open %s: the current project has unsaved changes "
                "(save it with save_project_tool first)" % file_path)
            return
        if interactive and app.project.needs_save():
            ret = QMessageBox.question(
                self,
                _("Unsaved Changes"),
                _("Save changes to project first?"),
                QMessageBox.Cancel | QMessageBox.No | QMessageBox.Yes)
            if ret == QMessageBox.Yes:
                # Save project
                self.actionSave_trigger()
            elif ret == QMessageBox.Cancel:
                # User canceled prompt
                return False

        # One session owns a project: two that both save overwrite each other.
        from classes import project_lock
        if file_exists(file_path):
            free, holder = project_lock.claim(file_path)
            if not free:
                message = project_lock.in_use_message(file_path, holder)
                if not interactive:
                    raise RuntimeError(message)
                if headless.is_active():
                    # Nobody can choose, and overwriting the user's work is the
                    # worst guess: leave it to the session that has it open.
                    headless.report("did not open %s: %s" % (file_path, message))
                    return False
                ret = QMessageBox.warning(
                    self, _("Project In Use"), message,
                    QMessageBox.Open | QMessageBox.Cancel, QMessageBox.Cancel)
                if ret != QMessageBox.Open:
                    return False
                project_lock.override(file_path)

        # Set cursor to waiting
        app.setOverrideCursor(QCursor(Qt.WaitCursor))

        previous_project_loading = getattr(self, "_project_loading", False)
        self._project_loading = True
        self._pending_project_open_refresh = False
        lib_settings = openshot.Settings.Instance()
        previous_playback_caching = lib_settings.ENABLE_PLAYBACK_CACHING
        lib_settings.ENABLE_PLAYBACK_CACHING = False
        loaded_project = False
        try:
            if file_exists(file_path):
                # Clear any previous thumbnails
                if clear_thumbnails:
                    self.clear_temporary_files()

                # Load project file
                app.project.load(file_path, clear_thumbnails, interactive=interactive)

                # Set Window title
                self.SetWindowTitle()

                # Reset undo/redo history
                app.updates.load_history(app.project)

                # Refresh files views
                self.refreshFilesSignal.emit()

                # Update max size (for fast previews)
                self.MaxSizeChanged.emit(self.videoPreview.size())

                # Load recent projects again
                self.load_recent_menu()

                log.info("Loaded project {}".format(file_path))

                # Remember this named project for the next launch.
                self._set_restore_project_path(file_path)
                self._set_restore_draft_history_key("")

                # Notify listeners (AI chat dock, etc.) so per-project state
                # can re-bind to the freshly loaded project.
                try:
                    self.projectChanged.emit(file_path or "")
                except Exception:
                    pass
                loaded_project = True
            else:
                log.info("File not found at {}".format(file_path))
                self.statusBar.showMessage(
                    _("Project %s is missing (it may have been moved or deleted). "
                      "It has been removed from the Recent Projects menu." % file_path),
                    5000)
                self.remove_recent_project(file_path)
                self.load_recent_menu()
                if (get_app().get_settings().get("restore_project_path") or "") == os.path.abspath(file_path):
                    self._set_restore_project_path("")

            # Ensure that playhead, preview thread, and cache all agree that
            # Frame 1 is being previewed
            # Queued to the preview thread: Seek clears the player cache under
            # the timeline lock, which froze the GUI while frames decoded.
            self.SeekSignal.emit(1)
            self.movePlayhead(1)
            if loaded_project:
                self._pending_project_open_refresh = True

        except Exception as ex:
            log.error("Couldn't open project %s.", file_path, exc_info=1)
            still_open = app.project.current_filepath
            if still_open != file_path:
                # The lock went to the project that failed to load; the one
                # still open must not be left for another session to take.
                # (A load that fails has already blanked the project: no path.)
                if not still_open or not project_lock.claim(still_open)[0]:
                    project_lock.release()  # at least not the failed project's
            if not interactive:
                app.restoreOverrideCursor()
                raise
            QMessageBox.warning(self, _("Error Opening Project"), str(ex))
        finally:
            self._project_loading = previous_project_loading
            if not loaded_project:
                lib_settings.ENABLE_PLAYBACK_CACHING = previous_playback_caching
            if self._pending_project_open_refresh:
                self._pending_project_open_refresh = False
                QTimer.singleShot(0, lambda: self.refreshFrameSignal.emit())

        # Restore normal cursor
        app.restoreOverrideCursor()
        return loaded_project

    def clear_temporary_files(self):
        """Clear all user thumbnails"""
        if headless.is_active():
            # Shared with a desktop window that may be running alongside --
            # including its untitled work's backup.zvn.
            return
        for temp_dir in [
                info.get_default_path("THUMBNAIL_PATH"),
                info.get_default_path("BLENDER_PATH"),
                info.get_default_path("TITLE_PATH"),
                info.get_default_path("CLIPBOARD_PATH"),
                info.get_default_path("PROXY_PATH"),
                info.get_default_path("COMFYUI_OUTPUT_PATH"),
                ]:
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                    log.info("Cleared temporary files: %s", temp_dir)
                os.mkdir(temp_dir)
            except Exception:
                log.warning("Failed to clear %s", temp_dir, exc_info=1)

            # Clear any backups
            if os.path.exists(info.BACKUP_FILE):
                try:
                    # Remove backup file
                    os.unlink(info.BACKUP_FILE)
                    log.info("Cleared backup: %s", info.BACKUP_FILE)
                except Exception:
                    log.warning("Could not delete backup file %s",
                                info.BACKUP_FILE, exc_info=1)


    def actionOpen_trigger(self):
        app = get_app()
        _ = app._tr
        s = app.get_settings()
        recommended_folder = s.getDefaultPath(s.actionType.LOAD)

        # Do we have unsaved changes?
        if app.project.needs_save():
            ret = QMessageBox.question(
                self,
                _("Unsaved Changes"),
                _("Save changes to project first?"),
                QMessageBox.Cancel | QMessageBox.No | QMessageBox.Yes)
            if ret == QMessageBox.Yes:
                # Save project
                self.actionSave_trigger()
            elif ret == QMessageBox.Cancel:
                # User canceled prompt
                return

        # Open: .zvn primary; .osp / .flow still supported for older projects
        file_path = QFileDialog.getOpenFileName(
            self,
            _("Open Project..."),
            recommended_folder,
            _("Zenvi Project (*.zvn);;Legacy projects (*.osp *.flow)"))[0]

        if file_path:
            # Load project file
            self.OpenProjectSignal.emit(file_path)

    def open_external_paths(self, paths):
        """Come to the front and open what another launch handed over.

        A project goes through OpenProjectSignal -- File > Open's path, with its
        unsaved-changes prompt. Media files are imported into the current
        project, like files given on the command line. No paths: just raise.
        """
        if self._project_loading or QApplication.activeModalWidget() is not None:
            # Reached from a processEvents() inside an open in progress, or
            # from a dialog's own event loop (Export, Preferences, a previous
            # handoff's save prompt): swapping the project out from under it
            # is not safe, so wait until it has closed.
            QTimer.singleShot(250, lambda: self.open_external_paths(paths))
            return
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()
        if not paths:
            return
        from classes.single_instance import split_launch_paths
        log.info("Opening files from another launch: %s", paths)
        project, media = split_launch_paths(paths, info.ALL_PROJECT_EXTS)
        if project:
            self.OpenProjectSignal.emit(project)
        for path in media:
            self.filesView.add_file(path)

    def actionSave_trigger(self):
        app = get_app()
        s = app.get_settings()
        _ = app._tr

        # Get current filepath if any, otherwise ask user
        file_path = app.project.current_filepath
        if not file_path:
            recommended_folder = s.getDefaultPath(s.actionType.SAVE)
            recommended_path = os.path.join(
                recommended_folder,
                _("Untitled Project") + info.PROJECT_EXT
            )
            file_path = QFileDialog.getSaveFileName(
                self,
                _("Save Project..."),
                recommended_path,
                _("Zenvi Project (*.zvn);;Legacy projects (*.osp *.flow)"))[0]

        if file_path:
            s.setDefaultPath(s.actionType.SAVE, file_path)
            # Append .zvn if no recognised project extension (legacy paths kept as-is)
            if not file_path.endswith(info.ALL_PROJECT_EXTS):
                file_path = "%s%s" % (file_path, info.PROJECT_EXT)

            # Save project
            self.save_project(file_path)

    def auto_save_project(self):
        """Auto save the project"""
        app = get_app()
        current_data_version = app.updates.data_version

        # Skip auto-save if a video generation pipeline is in progress.
        # The generation code pauses and resumes this timer, but as a
        # secondary safeguard we also check a flag.
        if getattr(app, '_generation_in_progress', False):
            log.debug("auto_save_project: skipped — generation in progress")
            return

        # Get current filepath (if any)
        file_path = app.project.current_filepath
        if not app.project.needs_save():
            return

        # Skip if no project mutations happened since the last autosave.
        # This avoids rewriting the same backup.osp on every timer tick for
        # untitled/recovered projects that remain "unsaved" by design.
        if current_data_version == self.last_auto_save_data_version:
            return

        if file_path:
            # A real project file exists (keep current path; may be .zvn / .osp / .flow)
            # Save project
            log.info("Auto save project file: %s", file_path)
            threading.Thread(target=self.save_project, args=(file_path,), daemon=True).start()

            # Remove backup file (if any)
            if os.path.exists(info.BACKUP_FILE):
                try:
                    # Delete backup since we just saved the actual project
                    os.unlink(info.BACKUP_FILE)
                    log.info(f"Deleted backup file: {info.BACKUP_FILE}")
                except PermissionError:
                    log.warning(f"Permission denied: {info.BACKUP_FILE}. Unable to delete.")
                except Exception as e:
                    log.error(f"Error deleting file {info.BACKUP_FILE}: {e}", exc_info=True)

        else:
            # No saved project found
            log.info("Creating backup of project file: %s", info.BACKUP_FILE)
            app.project.save(info.BACKUP_FILE, backup_only=True)
            try:
                chat = getattr(self, "dockAIChat", None)
                draft_key = getattr(chat, "_draft_history_key", "") or ""
                if draft_key:
                    self._set_restore_draft_history_key(draft_key)
            except Exception:
                pass

        self.last_auto_save_data_version = current_data_version

    def actionSaveAs_trigger(self):
        app = get_app()
        s = app.get_settings()
        _ = app._tr

        project_file_path = app.project.current_filepath
        if project_file_path:
            recommended_file_name = os.path.basename(project_file_path)
        else:
            recommended_file_name = "%s%s" % (_("Untitled Project"), info.PROJECT_EXT)
        recommended_folder = s.getDefaultPath(s.actionType.SAVE)
        recommended_path = os.path.join(
            recommended_folder,
            recommended_file_name
        )
        file_path = QFileDialog.getSaveFileName(
            self,
            _("Save Project As..."),
            recommended_path,
            _("Zenvi Project (*.zvn);;Legacy projects (*.osp *.flow)"))[0]
        if file_path:
            s.setDefaultPath(s.actionType.SAVE, file_path)
            # Save As always writes the canonical .zvn extension
            file_path = os.path.splitext(file_path)[0] + info.PROJECT_EXT

            # Save new project
            threading.Thread(target=self.save_project, args=(file_path,), daemon=True).start()

    def actionCollectMedia_trigger(self, checked=True):
        """Copy referenced external media into this project's assets folder."""
        app = get_app()
        _ = app._tr
        project = app.project
        if not getattr(project, "current_filepath", None):
            QMessageBox.information(
                self,
                _("Collect Media"),
                _("Save the project first, then collect media into it."),
            )
            return
        import copy
        from classes import info as _info
        from classes.media_collect import copy_media_into_project, repoint_media
        from classes.qt_main_thread import run_off_gui

        # Copying can take minutes: on a worker, against a snapshot. The editor
        # keeps painting but takes no input meanwhile, so the project cannot be
        # edited, closed or swapped under the operation.
        files = copy.deepcopy(project._data.get("files") or [])
        app.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            copied, skipped, errors, moves = run_off_gui(
                copy_media_into_project, files, project.current_filepath, app_root=_info.PATH)
        except Exception as ex:
            # Re-raised here from the worker: report it, do not crash the editor.
            log.error("Collect Media failed", exc_info=1)
            QMessageBox.warning(self, _("Collect Media"), str(ex))
            return
        finally:
            app.restoreOverrideCursor()
        repoint_media(project._data.get("files") or [], project._data.get("clips") or [],
                      moves, keep_original=True)
        if moves:
            project.has_unsaved_changes = True
        QMessageBox.information(
            self,
            _("Collect Media"),
            _("Copied %(copied)d file(s). Skipped %(skipped)d. Errors: %(errors)d.")
            % {"copied": len(copied), "skipped": len(skipped), "errors": len(errors)},
        )

    def actionReclaimMedia_trigger(self, checked=True):
        """Remove asset copies that still have a matching original on disk."""
        app = get_app()
        _ = app._tr
        project = app.project
        if not getattr(project, "current_filepath", None):
            QMessageBox.information(
                self,
                _("Reclaim Space"),
                _("Save the project first."),
            )
            return
        import copy
        from classes.media_collect import commit_reclaim, find_reclaimable_media, repoint_media
        from classes.qt_main_thread import call_on_gui, run_off_gui

        # Full-file hashing, the save and the deletes run on a worker; only the
        # in-memory path rewrite runs on the GUI thread. No input is taken
        # meanwhile (see Collect), so what was hashed is what gets deleted.
        files = copy.deepcopy(project._data.get("files") or [])
        project_path = project.current_filepath

        def _repoint(moves):
            call_on_gui(lambda: repoint_media(
                project._data.get("files") or [], project._data.get("clips") or [], moves))

        def _work():
            moves, kept, errors = find_reclaimable_media(files, project_path)
            # Saved before any copy is deleted, so the file on disk never
            # references removed media (closing with "Don't Save" stays safe).
            removed, commit_errors = commit_reclaim(
                moves, _repoint,
                lambda: self.save_project(project_path, raise_errors=True),
            )
            if commit_errors and not removed:
                kept.extend(dest for _fid, dest, _orig in moves)
            return removed, kept, errors + commit_errors

        app.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            removed, kept, errors = run_off_gui(_work)
        except Exception as ex:
            log.error("Reclaim Space failed", exc_info=1)
            QMessageBox.warning(self, _("Reclaim Space"), str(ex))
            return
        finally:
            app.restoreOverrideCursor()
        QMessageBox.information(
            self,
            _("Reclaim Space"),
            _("Removed %(removed)d duplicate(s). Kept %(kept)d. Errors: %(errors)d.")
            % {"removed": len(removed), "kept": len(kept), "errors": len(errors)},
        )

    def actionImportFiles_trigger(self):
        app = get_app()
        s = app.get_settings()
        _ = app._tr

        recommended_path = s.getDefaultPath(s.actionType.IMPORT)

        def _on_files_selected(qurl_list):
            if not qurl_list:
                return
            app.setOverrideCursor(QCursor(Qt.WaitCursor))
            try:
                self._raise_project_files_dock_if_open()
                self.files_model.process_urls(qurl_list)
                self.refreshFilesSignal.emit()
            finally:
                app.restoreOverrideCursor()

        show_open_file_dialog(self, _("Import Files..."), recommended_path, "", _on_files_selected)

    def _raise_project_files_dock_if_open(self):
        """Select Project Files only when it is already open in the current layout."""
        dock = getattr(self, "dockFiles", None)
        if not dock:
            return
        if self.dockWidgetArea(dock) == Qt.NoDockWidgetArea:
            return
        if not dock.toggleViewAction().isChecked():
            return
        dock.raise_()
        dock.activateWindow()

    def invalidImage(self, filename=None):
        """ Show a popup when an image file can't be loaded """
        if not filename:
            return

        # Translations
        _ = get_app()._tr

        # Show message to user
        QMessageBox.warning(
            self,
            None,
            _("%s is not a valid video, audio, or image file.") % filename,
            QMessageBox.Ok
        )

    def promptImageSequence(self, filename=None):
        """ Ask the user whether to import an image sequence """
        if not filename:
            return False

        # Get translations
        app = get_app()
        _ = app._tr

        # Process the event queue first, since we've been ignoring input
        app.processEvents()

        # Display prompt dialog
        ret = QMessageBox.question(
            self,
            _("Import Image Sequence"),
            _("Would you like to import %s as an image sequence?") % filename,
            QMessageBox.No | QMessageBox.Yes
        )
        return ret == QMessageBox.Yes

    def actionAdd_to_Timeline_trigger(self, checked=False):
        # Loop through selected files
        files = self.selected_files()

        # Bail if nothing's selected
        if not files:
            return

        # Get current position of playhead
        fps = get_app().project.get("fps")
        fps_float = float(fps["num"]) / float(fps["den"])
        pos = (self.preview_thread.player.Position() - 1) / fps_float

        # show window
        from windows.add_to_timeline import AddToTimeline
        win = AddToTimeline(files, pos)
        # Run the dialog event loop - blocking interaction on this window during this time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('confirmed')
        else:
            log.info('canceled')

    def actionExportVideo_trigger(self, checked=True):
        # show window
        from windows.export import Export
        if self.open_dialog_page("export", get_app()._tr("Export"), Export):
            return  # open as a tab; the dialog finishes (and closes its tab) on its own
        win = Export()
        # Run the dialog event loop - blocking interaction on this window during this time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('Export Video add confirmed')
        else:
            log.info('Export Video add cancelled')

    def actionExportEDL_trigger(self, checked=True):
        """Export EDL File"""
        export_edl()

    def actionExportFCPXML_trigger(self, checked=True):
        """Export XML (Final Cut Pro) File"""
        try:
            export_xml()
        except OSError:
            log.error("Final Cut Pro XML export failed", exc_info=1)

    def actionImportEDL_trigger(self, checked=True):
        """Import EDL File"""
        _report_media_left_out(self, import_edl())

    def actionImportFCPXML_trigger(self, checked=True):
        """Import XML (Final Cut Pro) File"""
        _report_media_left_out(self, import_xml())

    def actionUndo_trigger(self, checked=True):
        log.info('actionUndo_trigger')
        # Edit > Undo, the timeline toolbar and Ctrl/Cmd+Z outside the chat all
        # undo the project. While the chat has keyboard focus it claims the key
        # itself (ChatEditShortcutMixin: attachment chips, then page text), so
        # this action never has to route to it.
        get_app().updates.undo()

        # Update the preview
        self.refreshFrameSignal.emit()

    def actionRedo_trigger(self, checked=True):
        log.info('actionRedo_trigger')
        get_app().updates.redo()

        # Update the preview
        self.refreshFrameSignal.emit()

    # ── Pages in the preview area (Settings opens here as a tab, like Cursor's Settings tab) ──────────────────────

    def _install_preview_pages(self):
        """Let the preview area hold more than the preview: a tab strip above a stack, preview first.

        The strip stays hidden until a page is opened, so the preview looks and behaves exactly as before.
        """
        if getattr(self, "previewStack", None) is not None:
            return
        dock = getattr(self, "dockVideo", None)
        contents = dock.widget() if dock is not None else None
        if contents is None:
            return
        try:
            from qt_api import QStackedWidget, QVBoxLayout
            from windows.page_tabs import PageTabs

            host = QWidget(dock)
            host.setObjectName("previewPages")
            layout = QVBoxLayout(host)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
            self.pageTabs = PageTabs(host)
            self.previewStack = QStackedWidget(host)
            layout.addWidget(self.pageTabs)
            layout.addWidget(self.previewStack, 1)
            self.previewStack.addWidget(contents)
            dock.setWidget(host)
            self.pageTabs.add_tab(get_app()._tr("Preview"), closable=False)
            self.pageTabs.set_current(0)  # always shown: the preview has an editor-style tab header, like Cursor's
            self._page_widgets = [contents]
            self._open_pages = {}
            self.pageTabs.currentChanged.connect(self._show_page_index)
            self.pageTabs.closeRequested.connect(self._request_close_index)
        except Exception:
            log.error("Could not set up the preview pages; Settings will open as a dialog", exc_info=True)
            self.previewStack = None

    def preview_pages_ready(self):
        return getattr(self, "previewStack", None) is not None

    def open_page(self, key, title, widget, on_closed=None):
        """Open *widget* as a tab in the preview area (or select it if *key* is already open)."""
        existing = self._open_pages.get(key)
        if existing is not None:
            self._select_page(existing["widget"])
            return existing["widget"]
        self.previewStack.addWidget(widget)
        self._page_widgets.append(widget)
        self.pageTabs.add_tab(title, closable=True)
        self._open_pages[key] = {"widget": widget, "on_closed": on_closed}
        self._select_page(widget)
        self._grow_preview_area(True)
        return widget

    def _grow_preview_area(self, grow):
        """Give an open page most of the height (the timeline shrinks to its minimum) so a whole settings or export
        form is visible, and put the split back when the last page closes."""
        video = getattr(self, "dockVideo", None)
        timeline = getattr(self, "dockTimeline", None)
        if video is None or timeline is None:
            return
        if grow and getattr(self, "_split_before_pages", None) is None:
            if video.isFloating() or timeline.isFloating() or not timeline.isVisible():
                return
            self._split_before_pages = (video.height(), timeline.height())
            keep = max(timeline.minimumSizeHint().height(), tokens_px(150))
            self.resizeDocks([video, timeline], [video.height() + timeline.height() - keep, keep], Qt.Vertical)
        elif not grow and getattr(self, "_split_before_pages", None):
            video_height, timeline_height = self._split_before_pages
            self._split_before_pages = None
            self.resizeDocks([video, timeline], [video_height, timeline_height], Qt.Vertical)

    def close_page(self, widget):
        if widget in self._page_widgets:
            self._close_page_index(self._page_widgets.index(widget))

    def _select_page(self, widget):
        index = self._page_widgets.index(widget)
        self.pageTabs.set_current(index)
        self.previewStack.setCurrentWidget(widget)
        self.pageTabs.setVisible(True)

    def _show_page_index(self, index):
        if 0 <= index < len(self._page_widgets):
            self.previewStack.setCurrentWidget(self._page_widgets[index])

    def _request_close_index(self, index):
        """The tab's close button: a dialog page is rejected the way its Close or Cancel would (it may need to
        stop work first); that ends in the dialog's finished signal, which closes the page."""
        if index <= 0 or index >= len(self._page_widgets):
            return
        widget = self._page_widgets[index]
        dialog = getattr(widget, "_dialog", None) or (widget if hasattr(widget, "reject") else None)
        if dialog is not None:
            dialog.reject()
        if widget in self._page_widgets:  # a dialog that did not finish: close the tab anyway
            self._close_page_index(self._page_widgets.index(widget))

    def open_dialog_page(self, key, title, make_dialog, on_closed=None, on_finished=None):
        """Show an ordinary dialog as a tab in the preview area instead of a popup. False if pages are not available
        (another theme), so the caller opens the dialog the old way."""
        theme = get_app().theme_manager.get_current_theme() if get_app().theme_manager else None
        if not (self.preview_pages_ready() and theme and theme.name in ThemeName.cosmic_names()):
            return False
        existing = self._open_pages.get(key)
        if existing is not None:
            self._select_page(existing["widget"])
            return True
        from qt_api import QFrame, QScrollArea
        dialog = make_dialog()
        dialog.setWindowFlags(Qt.Widget)
        dialog.setSizeGripEnabled(False)
        host = QScrollArea()
        host.setObjectName("dialogPage")
        host.setFrameShape(QFrame.NoFrame)
        host.setWidgetResizable(True)
        host.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        host.setWidget(dialog)
        host._dialog = dialog
        def done(result=0, h=host):
            if on_finished is not None:  # a dialog that hands a value back: read it before the tab goes
                try:
                    on_finished(result)
                except Exception:
                    log.error("A dialog page's finish step failed", exc_info=True)
            self.close_page(h)

        dialog.finished.connect(done)
        self.open_page(key, title, host, on_closed=on_closed)
        dialog.show()
        return True

    def _close_page_index(self, index):
        if index <= 0 or index >= len(self._page_widgets):
            return  # the preview itself is not a page that closes
        widget = self._page_widgets.pop(index)
        key = next((k for k, v in self._open_pages.items() if v["widget"] is widget), None)
        entry = self._open_pages.pop(key, None) if key is not None else None
        self.pageTabs.remove_tab(index)
        self.previewStack.removeWidget(widget)
        widget.hide()
        widget.deleteLater()
        self._select_page(self._page_widgets[min(index - 1, len(self._page_widgets) - 1)])
        if len(self._page_widgets) == 1:
            self._grow_preview_area(False)
        if entry and entry.get("on_closed"):
            entry["on_closed"]()

    def _open_settings_page(self):
        """Settings as a tab in the preview area, like Cursor's Settings tab, instead of a modal popup."""
        existing = self._open_pages.get("settings")
        if existing is not None:
            self._select_page(existing["widget"])
            return
        # Stop preview playback while Settings is open, as the dialog did
        self.SpeedSignal.emit(0)
        self.PauseSignal.emit()
        from windows.preferences import Preferences
        page = Preferences()
        page.embed()
        page.finished.connect(lambda _result=0, p=page: self.close_page(p))
        self.open_page("settings", get_app()._tr("Settings"), page, on_closed=self._settings_page_closed)
        page.show()
        page.focus_search()

    def _settings_page_closed(self):
        get_app().get_settings().save()
        # Chat text size (and any theme change) reach the chat page now, not at the next start
        chat = getattr(self, "dockAIChat", None)
        if chat is not None and getattr(chat, "_chat_web_initial_sync_done", False):
            chat.refresh_theme_colors()

    def actionPreferences_trigger(self, checked=True):
        log.debug("Showing preferences dialog")

        theme = get_app().theme_manager.get_current_theme() if get_app().theme_manager else None
        if self.preview_pages_ready() and theme and theme.name in ThemeName.cosmic_names():
            self._open_settings_page()
            return

        # Stop preview thread
        self.SpeedSignal.emit(0)
        self.PauseSignal.emit()

        get_app().window.WaitCursorSignal.emit(True)
        try:
            # Show dialog
            from windows.preferences import Preferences
            win = Preferences()
        finally:
            get_app().window.WaitCursorSignal.emit(False)
        # Run the dialog event loop - blocking interaction on this window during this time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('Preferences add confirmed')
        else:
            log.info('Preferences add cancelled')

        # Save settings
        s = get_app().get_settings()
        s.save()

        # Chat text size (and any theme change) reach the chat page now, not at the next start
        chat = getattr(self, "dockAIChat", None)
        if chat is not None and getattr(chat, "_chat_web_initial_sync_done", False):
            chat.refresh_theme_colors()

    def actionSignOut_trigger(self, checked=True):
        """Sign out of the Zenvi account and prompt re-login."""
        from qt_api import QMessageBox
        reply = QMessageBox.question(
            self, "Sign Out",
            "Are you sure you want to sign out?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            from classes.auth_manager import AuthManager
            auth = AuthManager.instance()
            auth.clear_session()
            log.info("User signed out — closing app for re-login.")
            QMessageBox.information(
                self, "Signed Out",
                "You have been signed out. The app will now close.\n"
                "Please reopen it to sign in again.")
            self.close()

    def actionFilesShowAll_trigger(self, checked=True):
        self.refreshFilesSignal.emit()

    def actionFilesShowVideo_trigger(self, checked=True):
        self.refreshFilesSignal.emit()

    def actionFilesShowAudio_trigger(self, checked=True):
        self.refreshFilesSignal.emit()

    def actionFilesShowImage_trigger(self, checked=True):
        self.refreshFilesSignal.emit()

    def actionTransitionsShowAll_trigger(self, checked=True):
        self.refreshTransitionsSignal.emit()

    def actionTransitionsShowCommon_trigger(self, checked=True):
        self.refreshTransitionsSignal.emit()

    def actionEffectsShowAll_trigger(self, checked=True):
        self.refreshEffectsSignal.emit()

    def actionEffectsShowVideo_trigger(self, checked=True):
        self.refreshEffectsSignal.emit()

    def actionEffectsShowAudio_trigger(self, checked=True):
        self.refreshEffectsSignal.emit()

    def actionAbout_trigger(self, checked=True):
        """Show about dialog"""
        from windows.about import About

        def make_about():
            about = About()
            about.setObjectName("aboutDialog")
            return about

        if self.open_dialog_page("about", get_app()._tr("About"), make_about):
            return
        win = About()
        win.setObjectName("aboutDialog")
        # Run the dialog event loop - blocking interaction on this window during this time
        win.exec_()

    def actionHelpContents_trigger(self, checked=True):
        url = "https://zenvi.pro/docs"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the User Guide url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def actionReportBug_trigger(self, checked=True):
        url = "mailto:support@zenvi.pro?subject=Zenvi%20Bug%20Report"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the Bug Report url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def actionAskQuestion_trigger(self, checked=True):
        url = "mailto:support@zenvi.pro?subject=Zenvi%20Question"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the Zenvi community url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def actionDiscord_trigger(self, checked=True):
        url = "https://zenvi.pro/docs"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the community url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def actionTranslate_trigger(self, checked=True):
        url = "mailto:support@zenvi.pro?subject=Zenvi%20Translations"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the Translation url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def actionDonate_trigger(self, checked=True):
        url = "https://zenvi.pro/pricing"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the Donate url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def actionUpdate_trigger(self, checked=True):
        _ = get_app()._tr

        # Always show the in-app panel when we know about an update. Opening
        # zenvi.pro/download from the toolbar used to dump signed-in users on
        # the website dashboard with no install path.
        if self.update_status_button.state not in (STATE_HIDDEN,):
            if self._update_panel is None:
                self._update_panel = UpdatePanel(self)
            self._update_panel.sync_from_button(self.update_status_button)
            self._update_panel.show_under(self.update_status_button)
            return

        url = "https://zenvi.pro/download"
        try:
            webbrowser.open(url, new=1)
        except Exception:
            error_msg = f"Unable to open the Download url: {url}"
            QMessageBox.information(self, "Error", error_msg)
            log.error(error_msg, exc_info=1)

    def retry_auto_update(self):
        """Start (or restart) the in-app update download from the update panel."""
        updater = getattr(self, "_auto_updater", None)
        if updater is None:
            log.warning("retry_auto_update: no AutoUpdater instance")
            return
        if not updater.retry():
            # A download is already running; its own progress or failure
            # reaches the pill, so leave the pill as it is.
            log.info("retry_auto_update: download already in progress")
            return
        # Show the click took. The check always follows up with progress, a
        # ready update, or a failure (queued signals, so they land after this).
        version = self.update_status_button.version or ""
        self.update_status_button.set_downloading(version, -1, 0, 0)
        self._ensure_update_button()
        self._sync_update_panel()

    def should_play(self, requested_speed=0):
        """Determine if we should start playback, based on the current frame
        and the total number of frames in our timeline clips. For example,
        if we are at the end of our last clip, and the user clicks play, we
        do not want to start playback."""
        # Get max frame (based on last clip) and current frame.
        timeline_sync = get_app().window.timeline_sync
        if timeline_sync and timeline_sync.timeline:
            last_frame = timeline_sync.GetLastFrame()
            current_frame = self.preview_thread.current_frame
            if current_frame is not None:
                next_frame = current_frame + requested_speed
                return next_frame <= last_frame and next_frame > 0
        return False

    def actionPlay_trigger(self):
        """Toggle play/pause on video preview"""
        player = self.preview_thread.player
        is_actively_playing = (
            player.Mode() == openshot.PLAYBACK_PLAY and
            player.Speed() != 0
        )
        if not is_actively_playing:
            # Start playback
            if self.should_play():
                self.PlaySignal.emit()
        else:
            # Pause playback
            self.PauseSignal.emit()

    def actionPreview_File_trigger(self, checked=True):
        """ Preview the selected media file """
        log.info('actionPreview_File_trigger')

        # Prefer current file, but fall back to selected real files when a generation
        # placeholder row has focus.
        f = self.files_model.current_file()
        if not f:
            selected_files = self.files_model.selected_files()
            if selected_files:
                f = selected_files[0]

        # Bail out if no file selected
        if not f:
            log.info("Couldn't find current file for preview window")
            return

        # show dialog
        from windows.cutting import Cutting
        win = Cutting(f, preview=True)
        win.setObjectName("cutting")
        win.show()

    def movePlayhead(self, position_frames):
        """Update playhead position"""
        # Notify preview thread
        if hasattr(self.timeline, 'movePlayhead'):
            self.timeline.movePlayhead(position_frames)

    def SetPlayheadFollow(self, enable_follow):
        """ Enable / Disable follow mode """
        self.timeline.SetPlayheadFollow(enable_follow)

    def actionFastForward_trigger(self, checked=True):
        """Fast forward the video playback"""
        player = self.preview_thread.player
        requested_speed = player.Speed() + 1
        if requested_speed == 0:
            # If paused, fast forward starting at faster than normal playback speed
            requested_speed = 2

        if player.Mode() != openshot.PLAYBACK_PLAY:
            self.actionPlay_trigger()

        if self.should_play(requested_speed):
            self.SpeedSignal.emit(requested_speed)

    def actionRewind_trigger(self, checked=True):
        """Rewind the video playback"""
        player = self.preview_thread.player
        requested_speed = player.Speed() - 1
        if requested_speed == 0:
            # If paused, rewind starting at normal playback speed (in reverse)
            requested_speed = -1

        if self.should_play(requested_speed):
            if player.Mode() != openshot.PLAYBACK_PLAY:
                self.actionPlay_trigger()
            self.SpeedSignal.emit(requested_speed)

    def actionJumpStart_trigger(self, checked=True):
        log.debug("actionJumpStart_trigger")

        # Get current player speed/direction
        player = self.preview_thread.player
        current_speed = player.Speed()

        min_frame = 1
        if self.preview_thread and self.preview_thread.timeline:
            min_frame = self.preview_thread.timeline.GetMinFrame()

        # Switch speed back to forward (and then pause)
        # This will allow video caching to start working in the forward direction
        self.SpeedSignal.emit(1)
        self.SpeedSignal.emit(0)

        # Seek to the 1st frame
        self.SeekSignal.emit(min_frame)
        QTimer.singleShot(50, self.actionCenterOnPlayhead_trigger)

        # If playing, continue playing
        if current_speed >= 0:
            self.SpeedSignal.emit(current_speed)
        else:
            # If reversing, pause video
            self.PauseSignal.emit()

    def actionJumpEnd_trigger(self, checked=True):
        log.debug("actionJumpEnd_trigger")

        # Determine last frame (based on clips) & seek there
        self.SeekSignal.emit(get_app().window.timeline_sync.GetLastFrame())
        QTimer.singleShot(50, self.actionCenterOnPlayhead_trigger)

    def onPlayCallback(self):
        """Handle when playback is started"""
        # Set icon on Play button
        if self.initialized:
            if get_app().theme_manager:
                theme = get_app().theme_manager.get_current_theme()
                if theme:
                    theme.togglePlayIcon(True)

    def onPauseCallback(self):
        """Handle when playback is paused"""
        # Refresh property window
        self.propertyTableView.select_frame(self.preview_thread.player.Position())

        # Set icon on Pause button
        if self.initialized:
            if get_app().theme_manager:
                theme = get_app().theme_manager.get_current_theme()
                if theme:
                    theme.togglePlayIcon(False)

    def onTrimPreviewMode(self):
        """Pause active playback before entering timeline trim preview."""
        player = getattr(getattr(self, "preview_thread", None), "player", None)
        if not player:
            return
        is_actively_playing = (
            player.Mode() == openshot.PLAYBACK_PLAY and
            player.Speed() != 0
        )
        if is_actively_playing:
            self.PauseSignal.emit()

    @pyqtSlot(int)  # Zenvi's SeekSignal carries only the frame (no preroll flag)
    def _enter_playback_mode(self, _frame=0, _preroll=False):
        """Re-enable video caching when the user seeks or starts playback."""
        openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = True

    @pyqtSlot()
    def _enter_playback_mode_play(self):
        openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = True

    @pyqtSlot(int)
    def _on_scope_frame(self, frame_number):
        """Record the latest frame number and arm the debounce timer."""
        if not any(
            getattr(self, d, None) and getattr(self, d).isVisible()
            for d in ("dockLumaWaveform", "dockHistogram", "dockVectorscope", "dockAudio")
        ):
            return
        self._scope_pending_frame = frame_number
        if not self._scope_timer.isActive():
            self._scope_timer.start()

    @pyqtSlot(int)  # Zenvi's SeekSignal carries only the frame (no preroll flag)
    def _on_scope_seek(self, frame_number, _start_preroll=False):
        """Catch manual seeks (scrubbing, step buttons) that may not emit position_changed."""
        self._on_scope_frame(frame_number)

    def _scope_region_payload(self):
        if not getattr(self, "_scope_region_enabled", False):
            return None
        preview = getattr(self, "videoPreview", None)
        if not preview:
            return None
        return preview.scopeRegionNormalizedRect()

    @pyqtSlot(bool)
    def _on_scope_region_toggled(self, enabled):
        enabled = bool(enabled)
        self._scope_region_enabled = enabled
        preview = getattr(self, "videoPreview", None)
        if preview:
            preview.setScopeRegionEnabled(enabled)
        for content in (
            getattr(self, "waveform_content", None),
            getattr(self, "histogram_content", None),
            getattr(self, "vectorscope_content", None),
        ):
            if content:
                content.set_scope_region_enabled(enabled)
        self._request_scope_refresh()

    @pyqtSlot()
    def _on_scope_region_changed(self):
        if getattr(self, "_scope_region_enabled", False):
            self._request_scope_refresh()

    @pyqtSlot()
    def _clear_scope_region_mode(self):
        if getattr(self, "_scope_region_enabled", False):
            self._on_scope_region_toggled(False)

    def _any_video_scope_dock_open(self):
        for dock_name in ("dockLumaWaveform", "dockHistogram", "dockVectorscope"):
            dock = getattr(self, dock_name, None)
            if dock and dock.toggleViewAction().isChecked():
                return True
        return False

    def _on_video_scope_visibility_changed(self, _visible):
        if not self._any_video_scope_dock_open():
            self._clear_scope_region_mode()

    @pyqtSlot(str, str, bool)
    def _clear_scope_region_on_selection(self, _item_id, _item_type, _clear_existing=False):
        self._clear_scope_region_mode()

    def _run_scope_analysis(self):
        """Dispatch FrameScope analysis to the worker thread (timer-debounced).

        GetFrame is routed via RunScopeSignal so scope work stays off the UI thread.
        """
        frame_number = self._scope_pending_frame
        if frame_number is None:
            return
        wf_vis   = getattr(self, "dockLumaWaveform", None) and self.dockLumaWaveform.isVisible()
        hist_vis = getattr(self, "dockHistogram",    None) and self.dockHistogram.isVisible()
        vec_vis  = getattr(self, "dockVectorscope",  None) and self.dockVectorscope.isVisible()
        aud_vis  = getattr(self, "dockAudio",        None) and self.dockAudio.isVisible()
        need_video = bool(wf_vis or hist_vis or vec_vis)
        need_audio = bool(aud_vis)
        if not (need_video or need_audio):
            return
        self._scope_wf_vis   = wf_vis
        self._scope_hist_vis = hist_vis
        self._scope_vec_vis  = vec_vis
        self._scope_aud_vis  = aud_vis
        waveform_render = None
        if wf_vis and getattr(self, "waveform_content", None):
            waveform_render = self.waveform_content.render_settings()
        vectorscope_render = None
        if vec_vis and getattr(self, "vectorscope_content", None):
            vectorscope_render = self.vectorscope_content.render_settings()
        self.RunScopeSignal.emit(
            frame_number, wf_vis, hist_vis, vec_vis, aud_vis,
            self._scope_region_payload(), waveform_render, vectorscope_render)

    @pyqtSlot(int, dict, dict)
    def _on_scope_ready(self, frame_number, video, audio):
        """Receive FrameScope results from the worker thread and update scope widgets."""
        current_frame = getattr(self, "_scope_pending_frame", None)
        if current_frame is not None and frame_number < current_frame:
            return
        if video and getattr(self, "_scope_wf_vis", False):
            self.waveform_content.update_data(video)
        if video and getattr(self, "_scope_hist_vis", False):
            self.histogram_content.update_data(video)
        if video and getattr(self, "_scope_vec_vis", False):
            self.vectorscope_content.update_data(video)
        if audio and getattr(self, "_scope_aud_vis", False):
            self.audio_meter.update_data(audio)

    def _request_scope_refresh(self):
        """Analyze the current preview frame immediately after scope docks are shown."""
        preview_thread = getattr(self, "preview_thread", None)
        if not preview_thread or not getattr(preview_thread, "player", None):
            return
        try:
            frame_number = int(preview_thread.player.Position())
        except Exception:
            return
        if frame_number <= 0:
            frame_number = 1
        self._on_scope_frame(frame_number)

    def _anchor_and_show_scope_dock(self, dock):
        """Ensure a scope dock lands in the bottom-right group (below Color Wheels)."""
        color_grade_dock = getattr(
            getattr(self, "propertyTableView", None), "color_grade_wheels_dock", None)
        scope_docks = [self.dockLumaWaveform, self.dockHistogram, self.dockVectorscope, self.dockAudio]

        if self.dockWidgetArea(dock) == Qt.NoDockWidgetArea:
            self.addDocks([dock], Qt.RightDockWidgetArea)
            anchored = [d for d in scope_docks if d is not dock
                        and self.dockWidgetArea(d) != Qt.NoDockWidgetArea
                        and d.isVisible()]
            if anchored:
                # Join the existing bottom scope group
                self.tabifyDockWidget(anchored[-1], dock)
            elif (color_grade_dock and
                  self.dockWidgetArea(color_grade_dock) != Qt.NoDockWidgetArea):
                # First scope dock: split Color Wheels so scope lands below it
                self.splitDockWidget(color_grade_dock, dock, Qt.Vertical)
            self.setTabPosition(Qt.RightDockWidgetArea, QTabWidget.North)
        dock.show()
        dock.raise_()
        self._request_scope_refresh()

    def _on_scope_dock_toggled(self, checked, dock):
        """Called when a scope dock's toggle action fires; re-anchor if needed."""
        if checked:
            self._anchor_and_show_scope_dock(dock)

    def show_scope_video_docks(self):
        """Show video scope docks, anchoring to right if needed."""
        self._anchor_and_show_scope_dock(self.dockLumaWaveform)
        self._anchor_and_show_scope_dock(self.dockHistogram)
        self._anchor_and_show_scope_dock(self.dockVectorscope)
        self.dockLumaWaveform.raise_()

    def show_color_grading_docks(self):
        """Show Color Wheels above the video scope docks on the right side."""
        property_view = getattr(self, "propertyTableView", None)
        color_grade_dock = getattr(property_view, "color_grade_wheels_dock", None)
        if color_grade_dock and property_view:
            if hasattr(property_view, "_ensure_color_grade_wheels_dock_attached"):
                property_view._ensure_color_grade_wheels_dock_attached()
            color_grade_dock.show()
            color_grade_dock.raise_()
        self.show_scope_video_docks()

    def show_scope_audio_dock(self):
        """Show Audio Levels dock, anchoring to right if needed."""
        self._anchor_and_show_scope_dock(self.dockAudio)

    def _scope_docks(self):
        """Return docks that display video/audio scope data."""
        return [
            self.dockAudio,
            self.dockHistogram,
            self.dockLumaWaveform,
            self.dockVectorscope,
        ]

    def _scope_dock_names(self):
        """Return object names for all scope docks."""
        return {dock.objectName() for dock in self._scope_docks()}

    def _view_menu_docks(self):
        """Return non-scope docks managed by the View > Docks menu."""
        scope_dock_names = self._scope_dock_names()
        docks = [
            dock for dock in self.getDocks()
            if (dock.objectName() not in scope_dock_names
                and dock.objectName() not in {"dockTimeline", "dockTutorial"}
                and dock.objectName() not in self.HIDDEN_DOCK_OBJECT_NAMES)
        ]
        color_grade_dock = getattr(
            getattr(self, "propertyTableView", None), "color_grade_wheels_dock", None)
        if color_grade_dock and color_grade_dock not in docks:
            docks.append(color_grade_dock)
        return docks

    def _dock_is_open(self, dock):
        """Return True when a dock is attached and visible."""
        return (self.dockWidgetArea(dock) != Qt.NoDockWidgetArea
                and dock.toggleViewAction().isChecked())

    def _add_dock_visibility_actions(
            self, menu, docks, show_text, close_text,
            show_callback=None):
        """Add bulk show/close actions when they are valid for the current dock state."""
        if not docks:
            return

        open_docks = [dock for dock in docks if self._dock_is_open(dock)]
        closed_docks = [dock for dock in docks if dock not in open_docks]
        if not open_docks and not closed_docks:
            return

        menu.addSeparator()
        if closed_docks:
            show_action = QAction(show_text, menu)
            show_action.triggered.connect(
                lambda _=False, _callback=show_callback, _docks=docks:
                _callback() if _callback else self.showDocks(_docks))
            menu.addAction(show_action)
        if open_docks:
            close_action = QAction(close_text, menu)
            close_action.triggered.connect(lambda _=False, _docks=open_docks: self.closeDocks(_docks))
            menu.addAction(close_action)

    def show_all_scope_docks(self):
        """Show all scope docks, anchoring them to the right if needed."""
        for dock in self._scope_docks():
            self._anchor_and_show_scope_dock(dock)
        self.dockLumaWaveform.raise_()

    def actionSaveFrame_trigger(self, checked=True):
        log.info("actionSaveFrame_trigger")

        # Translate object
        app = get_app()
        s = app.get_settings()
        _ = app._tr

        # Prepare to use the status bar
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)

        # Determine path for saved frame - Default export path
        recommended_path = s.getDefaultPath(s.actionType.SAVE)

        framePath = "%s/Frame-%05d.png" % (os.path.basename(recommended_path),
                                           self.preview_thread.current_frame)

        # Ask user to confirm or update framePath
        framePath = QFileDialog.getSaveFileName(self, _("Save Frame..."), framePath, _("Image files (*.png)"))[0]

        if not framePath:
            # No path specified (save frame cancelled)
            self.statusBar.showMessage(_("Save Frame cancelled..."), 5000)
            return
        s.setDefaultPath(s.actionType.SAVE, framePath)

        # Append .png if needed
        if not framePath.endswith(".png"):
            framePath = "%s.png" % framePath

        s.setDefaultPath(s.actionType.EXPORT, framePath)
        if self.save_frame_to_path(framePath, self.preview_thread.current_frame):
            self.statusBar.showMessage(_("Saved Frame to %s" % framePath), 5000)
        else:
            self.statusBar.showMessage(_("Failed to save image to %s" % framePath), 5000)

    def save_frame_to_path(self, framePath, frame_number, image_format="PNG"):
        """Render one timeline frame at full project resolution into an image file.

        image_format is a Qt image format name ("PNG", "JPG"). Returns True when
        the file was written (File > Save Current Frame core).
        """
        app = get_app()
        log.info("Saving frame %s to %s", frame_number, framePath)
        saved = False

        # Pause playback
        self.SpeedSignal.emit(0)
        self.PauseSignal.emit()
        # Temporarily disable playback caching to avoid cache thread races while swapping caches
        lib_settings = openshot.Settings.Instance()
        lib_settings.ENABLE_PLAYBACK_CACHING = False
        try:
            # Save current cache object and create a new CacheMemory object (ignore quality and scale prefs)
            old_cache_object = self.cache_object
            from classes.system_memory import ram_budget_bytes
            new_cache_object = openshot.CacheMemory(
                ram_budget_bytes(app.get_settings().get("cache-limit-mb") * 1024 * 1024))
            self.timeline_sync.timeline.SetCache(new_cache_object)

            # Set MaxSize to full project resolution and clear cache so we get a full resolution frame
            self.timeline_sync.timeline.SetMaxSize(app.project.get("width"), app.project.get("height"))
            # Deep clear to drop any preview-sized frames cached by clips/readers
            self.timeline_sync.timeline.ClearAllCache(True)

            # Check if file exists, if it does, get the lastModified time
            if os.path.exists(framePath):
                framePathTime = QFileInfo(framePath).lastModified()
            else:
                framePathTime = QDateTime()

            # Get and Save the frame
            # (return is void, so we cannot check for success/fail here
            # - must use file modification timestamp)
            openshot.Timeline.GetFrame(
                self.timeline_sync.timeline, int(frame_number)).Save(framePath, 1.0, image_format)
            saved = os.path.exists(framePath) and (QFileInfo(framePath).lastModified() > framePathTime)

            # Reset the MaxSize to match the preview and reset the preview cache
            viewport_rect = self.videoPreview.centeredViewport(self.videoPreview.width(), self.videoPreview.height())
            self.timeline_sync.timeline.SetMaxSize(viewport_rect.width(), viewport_rect.height())
            # Drop the full-res cache entries we created while saving the frame
            self.timeline_sync.timeline.ClearAllCache(True)
            self.cache_object.Clear()
            self.timeline_sync.timeline.SetCache(old_cache_object)
            self.cache_object = old_cache_object
        finally:
            # Restore caching flag
            lib_settings.ENABLE_PLAYBACK_CACHING = True
        return saved

    def renumber_all_layers(self, insert_at=None, stride=1000000):
        """Renumber all of the project's layers to be equidistant (in
        increments of stride), leaving room for future insertion/reordering.
        Inserts a new track, if passed an insert_at index. One undo step
        (see classes.track_ops.renumber_tracks)."""
        return track_ops.renumber_tracks(insert_at=insert_at, stride=stride)

    def show_audio_recording_dock(self, start_time=None, track_number=None):
        """Show the Recording dock, pre-filling context when provided."""
        get_app().setOverrideCursor(QCursor(Qt.WaitCursor))
        QCoreApplication.processEvents()
        try:
            self._ensure_audio_recording_dock_content()
            if self.dockWidgetArea(self.dockAudioRecording) == Qt.NoDockWidgetArea:
                self.addDockWidget(Qt.RightDockWidgetArea, self.dockAudioRecording)
            self.dockAudioRecording.show()
            if hasattr(self, "audio_recording_content"):
                self.audio_recording_content.set_recording_context(start_time, track_number)
            self.dockAudioRecording.raise_()
        finally:
            get_app().restoreOverrideCursor()

    def _ensure_audio_recording_dock_content(self):
        """Create recording controls only when the user opens recording UI."""
        if getattr(self, "audio_recording_content", None):
            return
        self.audio_recording_content = AudioRecordingDockContent(self)
        self.dockAudioRecording.setMinimumWidth(RECORDING_DOCK_MIN_WIDTH)
        self.dockAudioRecording.setWidget(self.audio_recording_content)

    def _on_audio_recording_visibility_changed(self, visible):
        """Ensure restored Recording View docks are populated when shown."""
        if visible:
            self._ensure_audio_recording_dock_content()
            self.audio_recording_content.activate_if_visible()
        elif getattr(self, "audio_recording_content", None):
            self.audio_recording_content.deactivate_if_hidden()

    def _anchor_and_show_properties_dock(self):
        """Reattach Properties when needed without replacing a view's layout."""
        files_dock = getattr(self, "dockFiles", None)
        props_dock = getattr(self, "dockProperties", None)
        if not props_dock:
            return

        needs_anchor = (
            props_dock.isFloating()
            or self.dockWidgetArea(props_dock) == Qt.NoDockWidgetArea
        )
        if props_dock.isFloating():
            props_dock.setFloating(False)
        if self.dockWidgetArea(props_dock) == Qt.NoDockWidgetArea:
            target_area = (
                self.dockWidgetArea(files_dock)
                if files_dock and self.dockWidgetArea(files_dock) != Qt.NoDockWidgetArea
                else Qt.LeftDockWidgetArea
            )
            self.addDockWidget(target_area, props_dock)

        if (needs_anchor
                and files_dock
                and self.dockWidgetArea(files_dock) != Qt.NoDockWidgetArea):
            if props_dock not in self.tabifiedDockWidgets(files_dock):
                self.tabifyDockWidget(files_dock, props_dock)
            self.setTabPosition(self.dockWidgetArea(files_dock), QTabWidget.North)

        props_dock.show()
        props_dock.raise_()
        self.style_dock_widgets()

    def _on_properties_dock_toggled(self, checked):
        """Re-anchor Properties when it is toggled back on after a view switch."""
        if checked:
            self._anchor_and_show_properties_dock()

    def _track_numbers(self):
        try:
            tracks = get_app().project.get("layers") or []
            return sorted(
                int(track.get("number", 0))
                for track in tracks
                if int(track.get("number", 0) or 0) > 0
            )
        except Exception:
            return []

    def _create_track(self, number):
        number = int(number)
        track = Track()
        track.data = {"number": number, "y": 0, "label": "", "lock": False}
        track.save()
        return number

    def create_track_below(self, layer_number=None):
        """Create a track below layer_number, or below the bottom track."""
        numbers = self._track_numbers()
        if not numbers:
            return self._create_track(1000000)

        if layer_number is not None:
            try:
                layer_number = int(layer_number)
            except (TypeError, ValueError):
                layer_number = None
        if layer_number in numbers:
            index = numbers.index(layer_number)
            if index > 0:
                return numbers[index - 1]

        bottom = numbers[0]
        if bottom > 2:
            return self._create_track(max(1, int(round(bottom / 2.0))))

        self.renumber_all_layers(insert_at=0)
        numbers = self._track_numbers()
        return numbers[0] if numbers else 1000000

    def track_stack_from(self, layer_number, count):
        """Return count tracks starting at layer_number and continuing downward."""
        try:
            count = int(count)
        except (TypeError, ValueError):
            count = 0
        if count <= 0:
            return []

        try:
            layer_number = int(layer_number)
        except (TypeError, ValueError):
            layer_number = None

        numbers = self._track_numbers()
        if layer_number is None or layer_number <= 0:
            layer_number = numbers[-1] if numbers else self.create_track_below()
        elif layer_number not in numbers:
            self.ensure_tracks_for_layers([layer_number])

        tracks = [layer_number]
        current = layer_number
        while len(tracks) < count:
            current = self.create_track_below(current)
            if current in tracks:
                break
            tracks.append(current)
        return tracks

    def ensure_tracks_for_layers(self, layers):
        """Create any missing positive track numbers needed by upcoming inserts."""
        existing = set(self._track_numbers())
        created = []
        for layer in sorted(set(layers or [])):
            try:
                layer = int(layer)
            except (TypeError, ValueError):
                continue
            if layer <= 0 or layer in existing:
                continue
            self._create_track(layer)
            existing.add(layer)
            created.append(layer)
        return created

    def actionAddTrack_trigger(self, checked=True):
        log.info("actionAddTrack_trigger")
        # New track above every existing track
        track_ops.insert_track("top")

    def _selected_track_layer(self):
        """Layer number of the track the Track menu was opened on, or None."""
        selected_layer_id = self.selected_tracks[0] if self.selected_tracks else None
        existing_track = Track.get(id=selected_layer_id) if selected_layer_id else None
        if not existing_track:
            # Log error and fail silently
            log.error('No track object found with id: %s', selected_layer_id)
            return None
        return int(existing_track.data["number"])

    def actionAddTrackAbove_trigger(self, checked=True):
        selected_layer_num = self._selected_track_layer()
        if selected_layer_num is None:
            return
        log.info("adding track above %s", selected_layer_num)
        # Midpoint of the gap above (renumbers every track if it is too small)
        track_ops.insert_track("above", selected_layer_num)

    def actionAddTrackBelow_trigger(self, checked=True):
        selected_layer_num = self._selected_track_layer()
        if selected_layer_num is None:
            return
        log.info("adding track below %s", selected_layer_num)
        # Midpoint of the gap below (renumbers every track if it is too small)
        track_ops.insert_track("below", selected_layer_num)

    def actionSnappingTool_trigger(self, checked=True):
        log.info("actionSnappingTool_trigger")
        _ = get_app()._tr

        # Enable / Disable snapping mode
        self.timeline.SetSnappingMode(self.actionSnappingTool.isChecked())
        if self.actionSnappingTool.isChecked():
            self.actionSnappingTool.setText(_("Disable Snapping"))
            self.actionSnappingTool.setToolTip(_("Disable Snapping"))
        else:
            self.actionSnappingTool.setText(_("Enable Snapping"))
            self.actionSnappingTool.setToolTip(_("Enable Snapping"))

    def actionRazorTool_trigger(self, checked=True):
        """Toggle razor tool on and off"""
        log.info('actionRazorTool_trigger')
        _ = get_app()._tr

        # Enable / Disable razor mode
        self.timeline.SetRazorMode(checked)
        if self.actionRazorTool.isChecked():
            self.actionRazorTool.setText(_("Disable Razor"))
            self.actionRazorTool.setToolTip(_("Disable Razor"))
        else:
            self.actionRazorTool.setText(_("Enable Razor"))
            self.actionRazorTool.setToolTip(_("Enable Razor"))

    def actionTimingTool_trigger(self, checked=True):
        """Toggle timing tool on and off"""
        log.info('actionTimingTool_trigger')
        _ = get_app()._tr

        # Enable / Disable timing mode
        self.timeline.SetTimingMode(checked)
        if self.actionTimingTool.isChecked():
            self.actionTimingTool.setText(_("Disable Timing"))
            self.actionTimingTool.setToolTip(_("Disable Timing"))
        else:
            self.actionTimingTool.setText(_("Enable Timing"))
            self.actionTimingTool.setToolTip(_("Enable Timing"))

    def actionAddMarker_trigger(self, checked=True):
        log.info("actionAddMarker_trigger")

        # Get player object
        player = self.preview_thread.player

        # Calculate frames per second
        fps = get_app().project.get("fps")
        fps_float = float(fps["num"]) / float(fps["den"])

        # Calculate position in seconds
        position = (player.Position() - 1) / fps_float

        # Add a (default blue) marker at the playhead
        track_ops.add_marker(position)
        self.timeline.setFocus(Qt.OtherFocusReason)

    def findAllMarkerPositions(self):
        """Build and return a list of all seekable locations for the currently-selected timeline elements"""
        last_frame = None
        if not self.selected_clips + self.selected_transitions + self.selected_effects:
            last_frame = get_app().window.timeline_sync.GetLastFrame()
        return track_ops.navigation_positions(
            self.selected_clips, self.selected_transitions, self.selected_effects, last_frame)

    def _seek_to_marker(self, direction):
        """Seek to the previous (direction < 0) or next marker / edge / keyframe."""
        fps = get_app().project.get("fps")
        fps_float = float(fps["num"]) / float(fps["den"])
        current_position = (self.preview_thread.current_frame - 1) / fps_float
        closest_position = track_ops.adjacent_position(
            self.findAllMarkerPositions(), current_position, direction)

        # Seek to marker position (if any)
        if closest_position is not None:
            frame_to_seek = track_ops.seconds_to_seek_frame(
                closest_position, get_app().window.timeline_sync.GetLastFrame())
            self.SeekSignal.emit(frame_to_seek)

            # Keep properties in sync with the seek target. Avoid forcing
            # refreshFrameSignal here: it can queue a stale seek to the old
            # player position and overwrite this navigation jump.
            get_app().window.propertyTableView.select_frame(frame_to_seek)
        self.timeline.setFocus(Qt.OtherFocusReason)

    def actionPreviousMarker_trigger(self, checked=True):
        log.info("actionPreviousMarker_trigger")
        self._seek_to_marker(-1)

    def actionNextMarker_trigger(self, checked=True):
        log.info("actionNextMarker_trigger")
        self._seek_to_marker(1)

    def actionCenterOnPlayhead_trigger(self, checked=True):
        """ Center the timeline on the current playhead position """
        self.timeline.centerOnPlayhead()

    def step_frames(self, delta):
        """Pause and move the playhead by *delta* frames (the frame-step keys); returns the target frame."""
        player = get_app().window.preview_thread.player
        frame_num = max(1, player.Position() + int(delta))

        # Seek to the frame, paused
        get_app().window.PauseSignal.emit()
        get_app().window.SpeedSignal.emit(0)
        get_app().window.previewFrameSignal.emit(frame_num)

        # Notify properties dialog
        get_app().window.propertyTableView.select_frame(frame_num)
        return frame_num

    def handleSeekPreviousFrame(self):
        """Handle previous-frame keypress"""
        self.step_frames(-1)

    def handleSeekNextFrame(self):
        """Handle next-frame keypress"""
        self.step_frames(1)

    def handlePlayPauseToggleSignal(self):
        """Handle play-pause-toggle keypress"""
        player = get_app().window.preview_thread.player
        frame_num = player.Position()

        # Toggle Play/Pause
        get_app().window.actionPlay_trigger()

        # Notify properties dialog
        get_app().window.propertyTableView.select_frame(frame_num)

    def getShortcutByName(self, setting_name):
        """Get a list of key sequences from the setting name."""
        s = get_app().get_settings()
        shortcut_value = s.get(setting_name)
        if shortcut_value:
            # Split the setting value by the pipe '|' delimiter for multiple shortcuts
            shortcut_parts = shortcut_value.split('|')

            # Create a list of QKeySequence objects from the parts
            return [QKeySequence(part.strip()) for part in shortcut_parts if part.strip()]
        return []

    def getAllKeyboardShortcuts(self):
        """ Get a key sequence back from the setting name """
        keyboard_shortcuts = []
        all_settings = get_app().get_settings()._data
        for setting in all_settings:
            if setting.get('category') == 'Keyboard' and setting.get('type') == 'text':
                keyboard_shortcuts.append(setting)
        return keyboard_shortcuts

    def initShortcuts(self):
        """Initialize / update QShortcuts for the main window actions."""

        # Store all QShortcuts so they don't go out of scope
        if not hasattr(self, 'shortcuts'):
            self.shortcuts = []

        # Clear previous QShortcuts
        for shortcut in self.shortcuts:
            shortcut.setParent(None)  # Remove shortcuts by clearing parent
        self.shortcuts.clear()

        # Set to track all key sequences and prevent duplication
        used_shortcuts = set()

        # Automatically create shortcuts that follow the pattern self.SHORTCUTNAME
        for shortcut in self.getAllKeyboardShortcuts():
            method_name = shortcut.get('setting')

            # Get list of key sequences (divided by | delimiter)
            shortcut_sequences = self.getShortcutByName(method_name)

            # Remove any trailing numbers from the method name (i.e., strip suffix for alternates)
            base_method_name = re.sub(r'\d+$', '', method_name)

            # Apply the shortcuts to the corresponding QAction or method
            if hasattr(self, base_method_name):
                obj = getattr(self, base_method_name)

                key_sequences = [QKeySequence(seq) for seq in shortcut_sequences if seq]  # Create QKeySequence list

                if isinstance(obj, QAction):
                    # Handle QAction with multiple key sequences using setShortcuts()
                    obj.setShortcuts(key_sequences)
                else:
                    # If it's a method, create QShortcuts for each key sequence
                    for key_seq_obj in key_sequences:
                        if key_seq_obj not in used_shortcuts:  # Avoid assigning duplicate shortcuts
                            qshortcut = QShortcut(key_seq_obj, self, activated=obj, context=Qt.WindowShortcut)
                            self.shortcuts.append(qshortcut)  # Keep reference to avoid garbage collection
                            used_shortcuts.add(key_seq_obj)  # Track the shortcut as used
                        else:
                            log.warning(f"Duplicate shortcut {key_seq_obj.toString()} detected for {base_method_name}. Skipping.")
            else:
                log.warning(f"Shortcut {base_method_name} does not have a matching method or QAction.")

        # Log shortcut initialization completion
        log.debug("Shortcuts initialized or updated.")

    def actionProfileDefault_trigger(self, profile=None):
        # Set default profile in settings
        s = get_app().get_settings()
        if profile:
            s.set("default-profile", profile.info.description)
            log.info(f"Setting default profile to '{profile.info.description}'")

    def actionProfileEdit_trigger(self, profile=None, duplicate=False, delete=False, parent=None):
        # Show profile edit dialog
        from windows.profile_edit import EditProfileDialog
        log.debug("Showing profile edit dialog")

        # get translations
        _ = get_app()._tr

        if profile and delete and parent:
            # Delete profile (no dialog)
            error_title = _("Profile Error")
            error_message = _("You can not delete the <b>current</b> or <b>default</b> profile.")
            if os.path.exists(profile.path):
                if (profile.info.description.strip() == get_app().project.get(['profile']).strip() or
                    profile.info.description.strip() == get_app().get_settings().get('default-profile').strip()):
                    QMessageBox.warning(parent, error_title, error_message)
                    return

                log.info(f"Removing custom profile: {profile.path}")
                os.unlink(profile.path)
            parent.profiles_model.remove_row(profile)
        else:
            # Show edit dialog
            win = EditProfileDialog(profile, duplicate)
            result = win.exec_()
            if result == QDialog.Accepted:
                profile = win.profile
                if parent:
                    # Update model and refresh view
                    parent.profiles_model.update_or_insert_row(profile)
                    parent.refresh_view(parent.parent.txtProfileFilter.text())
                else:
                    # Choose the edited profile
                    self.actionProfile_trigger(profile)

    def actionProfile_trigger(self, profile=None):
        # Disable video caching
        openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = False

        # Show Profile dialog (if profile not passed)
        if not profile:
            # Show dialog
            from windows.profile import Profile
            log.debug("Showing profile dialog")

            # Get current project profile description
            current_project_profile_desc = get_app().project.get(['profile'])

            holder = {}

            def make_profile_dialog():
                holder["win"] = Profile(current_project_profile_desc)
                return holder["win"]

            def profile_chosen(result):
                chosen = getattr(holder.get("win"), "selected_profile", None)
                if result == QDialog.Accepted and chosen:
                    from classes.project_profile import record_from_openshot_profile
                    self.apply_project_profile(record_from_openshot_profile(chosen))
                # Enable video caching again, whichever way the tab was closed
                openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = True

            if self.open_dialog_page("profile", get_app()._tr("Choose Profile"), make_profile_dialog,
                                     on_finished=profile_chosen):
                return  # the choice is applied when its tab finishes

            win = Profile(current_project_profile_desc)
            result = win.exec_()
            profile = win.selected_profile
        else:
            # Profile passed in already
            result = QDialog.Accepted

        # Update profile (if changed)
        if result == QDialog.Accepted and profile:
            from classes.project_profile import record_from_openshot_profile
            self.apply_project_profile(record_from_openshot_profile(profile))

        # Enable video caching
        openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = True

    def apply_project_profile(self, record, before_seek=None):
        """Switch the project to a profile record (classes.project_profile) as one undo step.

        Shared by the Choose Profile dialog and the agent tools. Joins the
        caller's transaction; *before_seek* runs inside it, after the profile
        keys changed (the tools reframe clips there). Returns whether the
        profile changed.
        """
        from classes.project_profile import apply_profile_values
        from classes.updates import nested_transaction

        # Clear any selections before changing the project profile
        # to prevent invalid selection state from causing crashes
        self.clearSelections()

        # Seek to the same location afterwards, adjusted for the new frame rate
        current_fps = get_app().project.get("fps") or {"num": 30, "den": 1}
        current_fps_float = float(current_fps["num"]) / float(current_fps["den"])
        fps_factor = (float(record["fps_num"]) / float(record["fps_den"])) / current_fps_float
        adjusted_frame = max(1, round(self.preview_thread.current_frame * fps_factor))

        with nested_transaction(get_app().updates):
            changed = apply_profile_values(record)
            if before_seek:
                before_seek()

        self.SeekSignal.emit(adjusted_frame)

        # Refresh frame (since size of preview might have changed)
        QTimer.singleShot(500, lambda: self.refreshFrameSignal.emit())
        QTimer.singleShot(500, functools.partial(self.MaxSizeChanged.emit,
                                                 self.videoPreview.size()))
        return changed

    def actionSplitFile_trigger(self):
        log.debug("actionSplitFile_trigger")

        # Loop through selected files (set 1 selected file if more than 1)
        f = self.files_model.current_file()

        # Bail out if no file selected
        if not f:
            log.warn("Split file action failed, couldn't find current file")
            return

        # show dialog
        from windows.cutting import Cutting
        win = Cutting(f)
        win.setObjectName("cutting")
        # Run the dialog event loop - blocking interaction on this window during that time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('Cutting Finished')
        else:
            log.info('Cutting Cancelled')

    def _optimized_preview_files_for_action(self):
        files = []
        for file_obj in (self.selected_files() or []):
            if not file_obj:
                continue
            data = getattr(file_obj, "data", {}) or {}
            if str(data.get("media_type", "") or "").strip().lower() == "video":
                files.append(file_obj)
        if files:
            return files

        target_ids = [str(file_id or "") for file_id in getattr(self, "_optimized_preview_target_file_ids", []) if str(file_id or "")]
        if not target_ids:
            return []
        return [
            file_obj for file_obj in (File.get(id=file_id) for file_id in target_ids)
            if file_obj and str((getattr(file_obj, "data", {}) or {}).get("media_type", "") or "").strip().lower() == "video"
        ]

    def _optimized_preview_file_for_cancel_action(self):
        file_id = self.current_file_id()
        if file_id:
            file_obj = File.get(id=file_id)
            data = getattr(file_obj, "data", {}) or {}
            if file_obj and str(data.get("media_type", "") or "").strip().lower() == "video":
                return file_obj

        files = self._optimized_preview_files_for_action()
        return files[0] if files else None

    def actionOptimizedPreviewCreate_trigger(self, checked=True):
        files = self._optimized_preview_files_for_action()
        log.debug("actionOptimizedPreviewCreate_trigger files=%s", [getattr(f, "id", None) for f in files])
        self.proxy_service.create_for_files(files)

    def actionOptimizedPreviewUseExisting_trigger(self, checked=True):
        files = self._optimized_preview_files_for_action()
        log.debug("actionOptimizedPreviewUseExisting_trigger files=%s", [getattr(f, "id", None) for f in files])
        self.proxy_service.use_existing_for_files(files)

    def actionOptimizedPreviewRemove_trigger(self, checked=True):
        files = self._optimized_preview_files_for_action()
        log.debug("actionOptimizedPreviewRemove_trigger files=%s", [getattr(f, "id", None) for f in files])
        self.proxy_service.remove_for_files(files)

    def actionOptimizedPreviewCancel_trigger(self, checked=True):
        file_obj = self._optimized_preview_file_for_cancel_action()
        log.debug("actionOptimizedPreviewCancel_trigger file=%s", getattr(file_obj, "id", None))
        if file_obj:
            self.proxy_service.cancel_for_files([file_obj])

    def actionOptimizedPreviewDeleteAndUnlink_trigger(self, checked=True):
        files = self._optimized_preview_files_for_action()
        log.debug("actionOptimizedPreviewDeleteAndUnlink_trigger files=%s", [getattr(f, "id", None) for f in files])
        self.proxy_service.delete_and_unlink_for_files(files)

    def _refresh_optimized_preview_action_states(self):
        populate_optimized_preview_menu(self, self.optimizedPreviewMenu)
    def comfy_ui_url(self):
        return self.generation_service.comfy_ui_url()

    def is_comfy_available(self, force=False):
        return self.generation_service.is_comfy_available(force=force)

    def refresh_comfy_availability_async(self, timeout=0.5, callback=None):
        return self.generation_service.refresh_comfy_availability_async(timeout=timeout, callback=callback)

    def can_open_generate_dialog(self):
        return self.generation_service.can_open_generate_dialog()

    def active_generation_job_for_file(self, file_id):
        if not getattr(self, "generation_queue", None):
            return None
        return self.generation_queue.get_active_job_for_file(file_id)

    def cancel_generation_job(self, job_id):
        if not job_id:
            log.debug("MainWindow cancel_generation_job ignored; empty job_id")
            return
        log.debug("MainWindow cancel_generation_job requested job=%s", str(job_id))
        if self.generation_queue.cancel_job(job_id):
            log.debug("MainWindow cancel_generation_job accepted job=%s", str(job_id))
            self.statusBar.showMessage("Generation canceled", 3000)
        else:
            log.debug("MainWindow cancel_generation_job rejected job=%s", str(job_id))

    def actionCancelGenerationJob_trigger(self, checked=True):
        file_id = self.current_file_id()
        if not file_id:
            return
        active_job = self.active_generation_job_for_file(file_id)
        if active_job:
            self.cancel_generation_job(active_job.get("id"))

    def actionGenerate_trigger(self, checked=True):
        self.generation_service.action_generate_trigger(checked=checked)

    def _on_generation_job_finished(self, job_id, status):
        self.generation_service.on_generation_job_finished(job_id, status)

    def actionRemove_from_Project_trigger(self):
        log.debug("actionRemove_from_Project_trigger")

        from classes.project_files import remove_files_from_project

        # Transaction id to group all deletes together
        get_app().updates.transaction_id = str(uuid.uuid4())
        try:
            # Cancel the files' jobs, delete their clips, then the files
            remove_files_from_project(self.selected_files())
        finally:
            # Clear transaction id
            get_app().updates.transaction_id = None

        # Refresh preview
        get_app().window.refreshFrameSignal.emit()

    def actionRemoveClip_trigger(self, checked=True, refresh=True):
        log.debug('actionRemoveClip_trigger')

        locked_tracks = [l.get("number") for l in get_app().project.get('layers') if l.get("lock", False)]
        created_transaction = False
        if not get_app().updates.transaction_id:
            get_app().updates.transaction_id = str(uuid.uuid4())
            created_transaction = True

        try:
            # Loop through selected clips
            for clip_id in json.loads(json.dumps(self.selected_clips)):
                # Find matching file
                clips = Clip.filter(id=clip_id)
                clips = list(filter(lambda x: x.data.get("layer") not in locked_tracks, clips))
                for c in clips:
                    # Clear selected clips
                    self.removeSelection(clip_id, "clip")
                    self.emit_selection_signal()
                    self.show_property_timeout()

                    # Remove clip
                    c.delete()
        finally:
            if created_transaction:
                get_app().updates.transaction_id = None

        # A deleted clip may still be referenced by the preview widget's
        # transform state (e.g. it was the selected/transforming clip) —
        # its native object is gone, so clear the cached reference before
        # the next mouseMoveEvent/paintEvent can dereference it.
        self.videoPreview.clearTransformState()

        # Refresh preview
        if refresh:
            get_app().window.refreshFrameSignal.emit()

    def actionRippleDelete(self):
        log.debug('actionRippleDelete_trigger')

        locked_tracks = [l.get("number") for l in get_app().project.get('layers') if l.get("lock", False)]

        # Set transaction id (if not already set; an in-flight one is joined and kept)
        from contextlib import ExitStack
        from classes.updates import nested_transaction
        transaction = ExitStack()
        transaction.enter_context(nested_transaction(get_app().updates))

        # Emit signal to ignore updates (start ignoring updates)
        get_app().window.IgnoreUpdates.emit(True, True)

        try:
            # Loop through each selected clip, delete it, and ripple the remaining clips on the same layer
            for clip_id in json.loads(json.dumps(self.selected_clips)):
                clips = Clip.filter(id=clip_id)
                clips = list(filter(lambda x: x.data.get("layer") not in locked_tracks, clips))
                for c in clips:
                    start_position = float(c.data["position"])
                    duration = float(c.data["end"]) - float(c.data["start"])

                    self.removeSelection(c.id, "clip")
                    self.emit_selection_signal()
                    self.show_property_timeout()
                    c.delete()

                    # After deleting, ripple the remaining clips on the same layer
                    self.ripple_delete_gap(start_position, c.data["layer"], duration)

            # Loop through each selected transition, delete it, and ripple the remaining transitions on the same layer
            for transition_id in json.loads(json.dumps(self.selected_transitions)):
                transitions = Transition.filter(id=transition_id)
                transitions = list(filter(lambda x: x.data.get("layer") not in locked_tracks, transitions))
                for t in transitions:
                    start_position = float(t.data["position"])
                    duration = float(t.data["end"]) - float(t.data["start"])

                    self.removeSelection(t.id, "transition")
                    self.emit_selection_signal()
                    self.show_property_timeout()
                    t.delete()

                    # After deleting, ripple the remaining transitions on the same layer
                    self.ripple_delete_gap(start_position, t.data["layer"], duration)

        finally:
            # A deleted clip may still be referenced by the preview widget's
            # transform state; its native object is gone, so clear the
            # cached reference before the next mouseMoveEvent/paintEvent can
            # dereference it.
            self.videoPreview.clearTransformState()

            # Emit signal to resume updates (stop ignoring updates)
            get_app().window.IgnoreUpdates.emit(False, True)

            # Clear transaction id
            transaction.close()

            # Refresh preview
            get_app().window.refreshFrameSignal.emit()

    def ripple_delete_gap(self, ripple_start, layer, total_gap):
        """Remove the ripple gap and adjust subsequent items on the same layer.

        Items overlapping the removed one (a crossfade partner) stop where it
        began instead of being pushed before it (or to a negative position).
        """
        from classes.timeline_ops import close_gap_at
        close_gap_at(layer, ripple_start, total_gap)

    def actionRippleSelect(self):
        """Selects ALL clips or transitions to the right of the current selected item"""
        for clip_id in self.selected_clips:
            self.timeline.addRippleSelection(clip_id, "clip")
        for tran_id in self.selected_transitions:
            self.timeline.addRippleSelection(tran_id, "transition")

    def actionRippleSliceKeepLeft(self):
        """Slice and keep the left side of a clip/transition, and then ripple the position change to the right."""
        self.slice_clips(MenuSlice.KEEP_LEFT, selected_only=True, ripple=True)

    def actionRippleSliceKeepRight(self):
        """Slice and keep the right side of a clip/transition, and then ripple the position change to the right."""
        self.slice_clips(MenuSlice.KEEP_RIGHT, selected_only=True, ripple=True)

    def actionProperties_trigger(self):
        log.debug('actionProperties_trigger')

        # Show properties dock
        if (not self.dockProperties.isVisible()
                or self.dockProperties.isFloating()
                or self.dockWidgetArea(self.dockProperties) == Qt.NoDockWidgetArea):
            self._anchor_and_show_properties_dock()

    def actionRemoveEffect_trigger(self):
        log.debug('actionRemoveEffect_trigger')

        # Loop through selected clips
        for effect_id in json.loads(json.dumps(self.selected_effects)):
            log.info("effect id: %s" % effect_id)

            # Find matching file
            clips = Clip.filter()
            found_effect = None
            for c in clips:
                found_effect = False
                log.info("c.data[effects]: %s" % c.data["effects"])

                for effect in c.data["effects"]:
                    if effect["id"] == effect_id:
                        found_effect = effect
                        break

                if found_effect:
                    # Remove found effect from clip data and save clip
                    c.data["effects"].remove(found_effect)

                    # Remove unneeded attributes from JSON
                    c.data.pop("reader")

                    # Save clip
                    c.save()

                    # Clear selected effects
                    self.removeSelection(effect_id, "effect")

        # Refresh preview
        self.refreshFrameSignal.emit()

    def actionRemoveTransition_trigger(self, checked=True, refresh=True):
        log.debug('actionRemoveTransition_trigger')

        locked_tracks = [l.get("number")
                         for l in get_app().project.get('layers')
                         if l.get("lock", False)]
        created_transaction = False
        if not get_app().updates.transaction_id:
            get_app().updates.transaction_id = str(uuid.uuid4())
            created_transaction = True

        try:
            # Loop through selected clips
            for tran_id in json.loads(json.dumps(self.selected_transitions)):
                # Find matching file
                transitions = Transition.filter(id=tran_id)
                transitions = list(filter(lambda x: x.data.get("layer") not in locked_tracks, transitions))
                for t in transitions:
                    # Clear selected clips
                    self.removeSelection(tran_id, "transition")
                    self.emit_selection_signal()
                    self.show_property_timeout()

                    # Remove transition
                    t.delete()
        finally:
            if created_transaction:
                get_app().updates.transaction_id = None

        # Refresh preview
        if refresh:
            self.refreshFrameSignal.emit()

    def deselect_removed_item(self, item_id, item_type):
        """Drop a clip/transition that is about to be deleted from the selection.

        Updates the properties view and transform handles right away, so nothing
        keeps a reference to the deleted object.
        """
        self.removeSelection(item_id, item_type)
        self.emit_selection_signal()
        self.show_property_timeout()

    def actionRemoveTrack_trigger(self):
        log.debug('actionRemoveTrack_trigger')

        # Get translation function
        _ = get_app()._tr

        track_id = self.selected_tracks[0]
        max_track_number = len(get_app().project.get("layers"))

        # Don't allow user to delete final track
        if max_track_number == 1:
            # Show error and do nothing
            QMessageBox.warning(self, _("Error Removing Track"), _("You must keep at least 1 track"))
            return

        # Remove the track with its clips and transitions (one undo step)
        track_ops.remove_track(track_id, on_item_removed=self.deselect_removed_item)

        # Clear selected track
        self.selected_tracks = []

        # Refresh preview
        self.refreshFrameSignal.emit()

    def actionLockTrack_trigger(self):
        """Callback for locking a track"""
        log.debug('actionLockTrack_trigger')
        track_ops.set_track_lock(self.selected_tracks[0], True)

    def actionUnlockTrack_trigger(self):
        """Callback for unlocking a track"""
        log.info('actionUnlockTrack_trigger')
        track_ops.set_track_lock(self.selected_tracks[0], False)

    def actionRenameTrack_trigger(self):
        """Callback for renaming track"""
        log.info('actionRenameTrack_trigger')

        # Get translation function
        _ = get_app()._tr

        # Get details of track
        track_id = self.selected_tracks[0]
        selected_track = Track.get(id=track_id)

        # Find display track number
        all_tracks = get_app().project.get("layers")
        display_count = len(all_tracks)
        for track in reversed(sorted(all_tracks, key=lambda x: x['number'])):
            if track.get("id") == track_id:
                break
            display_count -= 1

        track_name = selected_track.data["label"] or _("Track %s") % display_count

        text, ok = QInputDialog.getText(self, _('Rename Track'), _('Track Name:'), text=track_name)
        if ok:
            # Update track
            track_ops.rename_track(track_id, text)

    def actionRemoveMarker_trigger(self):
        log.info('actionRemoveMarker_trigger')
        track_ops.remove_markers(list(self.selected_markers))

    def actionZoomToTimeline(self):
        self.sliderZoomWidget.zoomToTimeline()

    def actionTimelineZoomIn_trigger(self):
        self.sliderZoomWidget.zoomIn()

    def actionTimelineZoomOut_trigger(self):
        self.sliderZoomWidget.zoomOut()

    def actionFullscreen_trigger(self):
        # Toggle fullscreen state (current state mask XOR WindowFullScreen)
        self.setWindowState(self.windowState() ^ Qt.WindowFullScreen)

    def actionFile_Properties_trigger(self):
        log.info("Show file properties")

        # Get current selected file (corresponding to menu, if possible)
        f = self.files_model.current_file()
        if not f:
            log.warning("Couldn't find current file for properties window")
            return

        # show dialog
        from windows.file_properties import FileProperties
        if self.open_dialog_page("file-properties:%s" % f.id, get_app()._tr("File Properties"), lambda: FileProperties(f)):
            return
        win = FileProperties(f)
        # Run the dialog event loop - blocking interaction on this window during that time
        result = win.exec_()
        if result == QDialog.Accepted:
            log.info('File Properties Finished')
        else:
            log.info('File Properties Cancelled')

    def actionExportFiles_trigger(self):
        from windows.export_clips import clipExportWindow
        f = self.selected_files()
        if self.open_dialog_page("export-clips", get_app()._tr("Export Clips"), lambda: clipExportWindow(export_clips_arg=f)):
            return
        exp = clipExportWindow(export_clips_arg=f)
        try:
            exp.exec_()
        except:
            log.info("Error in export clips dialog")

    def actionDetailsView_trigger(self):
        log.info("Switch to Details View")

        # Get settings
        app = get_app()
        s = app.get_settings()

        # Files
        if app.context_menu_object == "files":
            s.set("file_view", "details")
            self.stockSearchView.hide()
            self.filesView = self.filesTreeView
            self.filesView.show()
            self.filesTreeView.refresh_view()

        # Transitions
        elif app.context_menu_object == "transitions":
            s.set("transitions_view", "details")
            self.transitionsListView.hide()
            self.transitionsView = self.transitionsTreeView
            self.transitionsView.show()
            self.transitionsTreeView.refresh_columns()

        # Effects
        elif app.context_menu_object == "effects":
            s.set("effects_view", "details")
            self.effectsListView.hide()
            self.effectsView = self.effectsTreeView
            self.effectsView.show()
            self.effectsTreeView.refresh_columns()

    def actionThumbnailView_trigger(self):
        log.info("Switch to Thumbnail View")

        # Get settings
        app = get_app()
        s = app.get_settings()

        # Files
        if app.context_menu_object == "files":
            s.set("file_view", "thumbnail")
            self.filesTreeView.hide()
            self.filesView = self.filesListView
            self.stockSearchView.show()
            self.filesListView.show()

        # Transitions
        elif app.context_menu_object == "transitions":
            s.set("transitions_view", "thumbnail")
            self.transitionsTreeView.hide()
            self.transitionsView = self.transitionsListView
            self.transitionsView.show()

        # Effects
        elif app.context_menu_object == "effects":
            s.set("effects_view", "thumbnail")
            self.effectsTreeView.hide()
            self.effectsView = self.effectsListView
            self.effectsView.show()

    def resize_contents(self):
        if self.filesView == self.filesTreeView:
            self.filesTreeView.resize_contents()

    def removeDocks(self):
        """ Remove all dockable widgets on main screen """
        for dock in self.getDocks():
            if self.dockWidgetArea(dock) != Qt.NoDockWidgetArea:
                self.removeDockWidget(dock)

    def addDocks(self, docks, area):
        """ Add all dockable widgets to the same dock area on the main screen """
        for dock in docks:
            self.addDockWidget(area, dock)

    def floatDocks(self, is_floating):
        """ Float or Un-Float all dockable widgets above main screen """
        for dock in self.getDocks():
            if self.dockWidgetArea(dock) != Qt.NoDockWidgetArea:
                dock.setFloating(is_floating)

    def showDocks(self, docks):
        """ Show all dockable widgets on the main screen """
        property_view = getattr(self, "propertyTableView", None)
        color_grade_dock = getattr(property_view, "color_grade_wheels_dock", None)
        for dock in docks:
            if dock is getattr(self, "dockAudioRecording", None):
                self._ensure_audio_recording_dock_content()
            if dock is color_grade_dock and hasattr(property_view, "_ensure_color_grade_wheels_dock_attached"):
                property_view._ensure_color_grade_wheels_dock_attached()
            if self.dockWidgetArea(dock) != Qt.NoDockWidgetArea:
                # Only show correctly docked widgets
                dock.show()

    def closeDocks(self, docks):
        """Close dockable widgets."""
        for dock in docks:
            if self._dock_is_open(dock):
                dock.hide()

    # Docks hidden from the View > Docks menu (by objectName). These remain
    # functional and are shown programmatically (e.g. when directors run), but
    # are not user-toggleable from the menu.
    HIDDEN_DOCK_OBJECT_NAMES = {
        "director_panel_dock",       # Directors
        "director_plan_review_dock", # Director Plan Review
        "thinkingDock",              # Director Thinking
        "dockPlanGraph",             # Plan Graph
        "PexelsDock",                # Pexels Stock Videos
        "FreesoundDock",             # Freesound Music & SFX
    }

    def addViewDocksMenu(self):
        """Insert dynamic Custom Views, Docks, and Scopes submenus into the View menu."""
        _ = get_app()._tr
        self.custom_views_menu = QMenu(_("My Views"), self.menuView)
        separator_after_views = self.menuWindow.menuAction()
        color_view_index = self.menuView.actions().index(self.actionColor_Grade_View)
        for action in self.menuView.actions()[color_view_index + 1:]:
            if action.isSeparator():
                separator_after_views = action
                break
        mic_icon = QIcon(os.path.join(info.PATH, "themes/cosmic/images/tool-microphone.svg"))
        self.actionAudio_Recording_View = QAction(mic_icon, _("Recording View"), self.menuView)
        self.actionAudio_Recording_View.setObjectName("actionAudio_Recording_View")
        self.actionAudio_Recording_View.setShortcut(QKeySequence("Alt+Shift+3"))
        self.actionAudio_Recording_View.triggered.connect(self.actionAudio_Recording_View_trigger)
        self.menuView.insertAction(separator_after_views, self.actionAudio_Recording_View)
        self.menuView.insertSeparator(separator_after_views)
        self.menuView.insertMenu(separator_after_views, self.custom_views_menu)
        self.custom_views_menu.aboutToShow.connect(self._rebuild_custom_views_menu)
        self.docks_menu = QMenu(_("Docks"), self.menuView)
        self.menuView.insertMenu(self.menuWindow.menuAction(), self.docks_menu)
        self.docks_menu.aboutToShow.connect(self._rebuild_docks_menu)
        self.scopes_menu = QMenu(_("Scopes"), self.menuView)
        self.menuView.insertMenu(self.menuWindow.menuAction(), self.scopes_menu)
        self.scopes_menu.aboutToShow.connect(self._rebuild_scopes_menu)

    def _custom_views(self):
        """Return saved custom views from settings."""
        views = get_app().get_settings().get("custom_views") or []
        if not isinstance(views, list):
            return []
        valid_views = []
        for view in views:
            if not isinstance(view, dict):
                continue
            if not view.get("id") or not view.get("name") or not view.get("state"):
                continue
            valid_views.append(view)
        return valid_views

    def _set_custom_views(self, views):
        """Persist the custom view list."""
        s = get_app().get_settings()
        s.set("custom_views", views)
        if hasattr(s, "save"):
            s.save()

    def _active_custom_view_id(self):
        return (
            getattr(self, "_active_custom_view_id_value", "")
            or get_app().get_settings().get("active_custom_view")
            or ""
        )

    def _set_active_custom_view_id(self, view_id):
        self._active_custom_view_id_value = view_id or ""
        s = get_app().get_settings()
        s.set("active_custom_view", self._active_custom_view_id_value)
        if self._active_custom_view_id_value:
            s.set("active_builtin_view", "")
        if hasattr(s, "save"):
            s.save()

    def _active_custom_view(self):
        active_id = self._active_custom_view_id()
        for view in self._custom_views():
            if view.get("id") == active_id:
                return view
        return None

    def _current_custom_view_data(self, view_id, name):
        """Capture the current dock layout as a custom view."""
        dock = getattr(self, "dockTimeline", None)
        hidden = [
            d.objectName() for d in self.getDocks()
            if self.dockWidgetArea(d) == Qt.NoDockWidgetArea
        ]
        return {
            "id": view_id,
            "name": name,
            "state": qt_types.bytes_to_str(self.saveState()),
            "hidden_docks": hidden,
            "timeline_height": dock.height() if dock else 0,
        }

    def _rebuild_custom_views_menu(self):
        """Repopulate the Custom Views menu."""
        self.custom_views_menu.clear()
        _ = get_app()._tr
        views = sorted(self._custom_views(), key=lambda view: view.get("name", "").lower())
        active_id = self._active_custom_view_id()

        if views:
            view_group = QActionGroup(self.custom_views_menu)
            for view in views:
                action = QAction(view.get("name", ""), self.custom_views_menu)
                is_active = view.get("id") == active_id
                action.setCheckable(True)
                action.setChecked(is_active)
                action.triggered.connect(
                    functools.partial(self.apply_custom_view, view.get("id")))
                view_group.addAction(action)
                self.custom_views_menu.addAction(action)
            self.custom_views_menu.addSeparator()

        active_view = self._active_custom_view()
        if active_view:
            update_action = QAction(
                _('Update "%s"') % active_view.get("name", ""),
                self.custom_views_menu)
            update_action.triggered.connect(self.update_active_custom_view)
            self.custom_views_menu.addAction(update_action)

            delete_action = QAction(
                _('Delete "%s"') % active_view.get("name", ""),
                self.custom_views_menu)
            delete_action.triggered.connect(self.delete_active_custom_view)
            self.custom_views_menu.addAction(delete_action)
            self.custom_views_menu.addSeparator()

        save_as_action = QAction(_("Save Current View As..."), self.custom_views_menu)
        save_as_action.triggered.connect(self.save_current_view_as)
        self.custom_views_menu.addAction(save_as_action)

    def _rebuild_docks_menu(self):
        """Repopulate the Docks menu so late-created docks (e.g. Color Wheels) are included."""
        self.docks_menu.clear()
        docks = sorted(self._view_menu_docks(), key=lambda d: d.windowTitle())
        for dock in docks:
            action = dock.toggleViewAction()
            action.setEnabled(True)
            self.docks_menu.addAction(action)
        # Zenvi: dock every floating panel back in (classes/docking.py)
        self.docks_menu.addSeparator()
        self.docks_menu.addAction(self.actionDock_All)

    def _rebuild_scopes_menu(self):
        """Repopulate the Scopes menu with scope docks and scope recovery actions."""
        self.scopes_menu.clear()
        _ = get_app()._tr
        docks = sorted(self._scope_docks(), key=lambda d: d.windowTitle())
        for dock in docks:
            action = dock.toggleViewAction()
            action.setEnabled(True)
            self.scopes_menu.addAction(action)
        self._add_dock_visibility_actions(
            self.scopes_menu, docks, _("Show All Scopes"), _("Close All Scopes"),
            show_callback=self.show_all_scope_docks)

    def createPopupMenu(self):
        """Override Qt's right-click context menu to include all closable docks."""
        menu = QMenu(self)
        for dock in sorted(self.getDocks(), key=lambda d: d.windowTitle()):
            if dock.objectName() in {"dockTimeline", "dockTutorial"}:
                continue
            if dock.objectName() in self.HIDDEN_DOCK_OBJECT_NAMES:
                continue
            action = dock.toggleViewAction()
            action.setEnabled(True)
            menu.addAction(action)
        menu.addSeparator()
        menu.addAction(self.actionView_Toolbar)
        return menu

    def _restore_hidden_docks(self, hidden_names):
        """Remove docks hidden by a saved layout."""
        if not hidden_names:
            return
        name_to_dock = {d.objectName(): d for d in self.getDocks()}
        for name in hidden_names:
            dock = name_to_dock.get(name)
            if dock:
                self.removeDockWidget(dock)

    def _prepare_docks_for_state_restore(self):
        """Attach removed docks so restoreState can place them."""
        for dock in self.getDocks():
            if self.dockWidgetArea(dock) == Qt.NoDockWidgetArea:
                self.addDockWidget(Qt.TopDockWidgetArea, dock)

    def apply_custom_view(self, view_id, checked=True):
        """Apply a saved custom view by id."""
        view = None
        for custom_view in self._custom_views():
            if custom_view.get("id") == view_id:
                view = custom_view
                break
        if not view:
            return

        self._prepare_docks_for_state_restore()
        self.restoreState(qt_types.str_to_bytes(view.get("state", "")))
        self._restore_hidden_docks(view.get("hidden_docks") or [])
        timeline_height = view.get("timeline_height")
        if timeline_height:
            try:
                self.saved_timeline_height = int(timeline_height)
            except (TypeError, ValueError):
                self.saved_timeline_height = None
            self._apply_saved_timeline_height()
        self._set_active_custom_view_id(view_id)
        QCoreApplication.processEvents()
        self.style_dock_widgets()

    def save_current_view_as(self):
        """Prompt for a name and save the current layout as a custom view."""
        _ = get_app()._tr
        name, ok = QInputDialog.getText(
            self,
            _("Save Current View"),
            _("View Name:"))
        if not ok:
            return
        name = name.strip()
        if not name:
            return

        views = self._custom_views()
        if any(view.get("name", "").lower() == name.lower() for view in views):
            QMessageBox.warning(
                self,
                _("Custom View Exists"),
                _('A custom view named "%s" already exists.') % name)
            return

        view_id = str(uuid.uuid4())
        views.append(self._current_custom_view_data(view_id, name))
        self._set_custom_views(views)
        self._set_active_custom_view_id(view_id)

    def update_active_custom_view(self):
        """Overwrite the active custom view with the current layout."""
        active_view = self._active_custom_view()
        if not active_view:
            return
        views = self._custom_views()
        updated = self._current_custom_view_data(
            active_view.get("id"),
            active_view.get("name", ""))
        views = [
            updated if view.get("id") == active_view.get("id") else view
            for view in views
        ]
        self._set_custom_views(views)

    def delete_active_custom_view(self):
        """Delete the active custom view after confirmation."""
        active_view = self._active_custom_view()
        if not active_view:
            return

        _ = get_app()._tr
        name = active_view.get("name", "")
        ret = QMessageBox.question(
            self,
            _("Delete Custom View"),
            _('Delete "%s"?') % name,
            QMessageBox.No | QMessageBox.Yes,
            QMessageBox.No)
        if ret != QMessageBox.Yes:
            return

        views = [
            view for view in self._custom_views()
            if view.get("id") != active_view.get("id")
        ]
        self._set_custom_views(views)
        self._set_active_custom_view_id("")

    def actionSimple_View_trigger(self):
        """ Switch to the default / simple view  """
        self._set_active_custom_view_id("")
        self._set_active_builtin_view("simple")
        self.removeDocks()

        # Add Docks
        self.addDocks([
            self.dockFiles,
            self.dockTransitions,
            self.dockEffects,
            self.dockEmojis,
            self.dockVideo,
            ], Qt.TopDockWidgetArea)

        self.floatDocks(False)
        self.tabifyDockWidget(self.dockFiles, self.dockTransitions)
        self.tabifyDockWidget(self.dockTransitions, self.dockEffects)
        self.tabifyDockWidget(self.dockEffects, self.dockEmojis)
        self.showDocks([
            self.dockFiles,
            self.dockTransitions,
            self.dockEffects,
            self.dockEmojis,
            self.dockVideo,
        ])

        self.restoreState(qt_types.str_to_bytes(_DEFAULT_WINDOW_STATE))
        self._apply_default_ai_chat_dock()
        QCoreApplication.processEvents()

    def _active_builtin_view(self):
        """Return the built-in view whose critical layout should survive restart."""
        value = get_app().get_settings().get("active_builtin_view") or ""
        return value if value in {"simple", "color", "recording"} else ""

    def _set_active_builtin_view(self, view_id):
        """Persist the selected built-in view independently from custom views."""
        value = view_id if view_id in {"simple", "color", "recording"} else ""
        s = get_app().get_settings()
        s.set("active_builtin_view", value)
        if value:
            self._active_custom_view_id_value = ""
            s.set("active_custom_view", "")
        if hasattr(s, "save"):
            s.save()

    def actionColor_Grade_View_trigger(self):
        """Switch to a color grading focused view."""
        self._set_active_custom_view_id("")
        self._set_active_builtin_view("color")
        self.removeDocks()

        color_grade_dock = getattr(getattr(self, "propertyTableView", None), "color_grade_wheels_dock", None)

        self.addDocks([self.dockProperties], Qt.LeftDockWidgetArea)
        self.addDocks([self.dockVideo], Qt.TopDockWidgetArea)
        # Right side: Color Wheels top, scope docks tabified below.
        # Order matters: split FIRST, then tabify so the bottom group stays intact.
        if color_grade_dock:
            self.addDocks([color_grade_dock], Qt.RightDockWidgetArea)
        self.addDocks([self.dockLumaWaveform], Qt.RightDockWidgetArea)
        if color_grade_dock:
            self.splitDockWidget(color_grade_dock, self.dockLumaWaveform, Qt.Vertical)
        self.addDocks([self.dockHistogram], Qt.RightDockWidgetArea)
        self.addDocks([self.dockVectorscope], Qt.RightDockWidgetArea)
        self.tabifyDockWidget(self.dockLumaWaveform, self.dockHistogram)
        self.tabifyDockWidget(self.dockHistogram, self.dockVectorscope)
        self.splitDockWidget(self.dockVideo, self.dockTimeline, Qt.Vertical)
        self.setTabPosition(Qt.RightDockWidgetArea, QTabWidget.North)

        self.floatDocks(False)

        docks_to_show = [
            self.dockProperties,
            self.dockVideo,
            self.dockTimeline,
            self.dockLumaWaveform,
            self.dockHistogram,
            self.dockVectorscope,
        ]
        if color_grade_dock:
            docks_to_show.append(color_grade_dock)

        self.showDocks(docks_to_show)
        QCoreApplication.processEvents()
        if color_grade_dock:
            color_grade_dock.raise_()
        self.dockLumaWaveform.raise_()
        self.style_dock_widgets()

        # Defer size adjustment so Qt has finished its layout pass first.
        # Give Color Wheels ~75% of the right column height, scope tab ~25%.
        if color_grade_dock:
            def _resize_right_column():
                available = self.height()
                scope_h = max(120, available // 4)
                wheels_h = available - scope_h
                self.resizeDocks(
                    [color_grade_dock, self.dockLumaWaveform],
                    [wheels_h, scope_h],
                    Qt.Vertical,
                )
            QTimer.singleShot(0, _resize_right_column)

    def actionDock_All_trigger(self):
        """ Dock all floating panels back into the main window """
        self.redock_all_widgets()

    def actionAudio_Recording_View_trigger(self):
        """Switch to a recording focused view."""
        self._set_active_custom_view_id("")
        self._set_active_builtin_view("recording")
        self._ensure_audio_recording_dock_content()
        self.removeDocks()

        self.addDocks([self.dockFiles, self.dockProperties], Qt.LeftDockWidgetArea)
        self.addDocks([self.dockVideo], Qt.TopDockWidgetArea)
        self.addDocks([self.dockAudioRecording], Qt.RightDockWidgetArea)
        self.tabifyDockWidget(self.dockFiles, self.dockProperties)
        self.dockProperties.hide()
        self.splitDockWidget(self.dockVideo, self.dockTimeline, Qt.Vertical)
        self.setTabPosition(Qt.RightDockWidgetArea, QTabWidget.North)
        self.setTabPosition(Qt.LeftDockWidgetArea, QTabWidget.North)

        self.floatDocks(False)
        self.showDocks([
            self.dockFiles,
            self.dockVideo,
            self.dockTimeline,
            self.dockAudioRecording,
        ])
        self.dockAudioRecording.raise_()
        self.style_dock_widgets()
        QCoreApplication.processEvents()
        self._schedule_tab_order_update()

    def _current_timeline_seconds(self):
        """Return the current playhead position in seconds."""
        try:
            fps = get_app().project.get("fps")
            fps_float = float(fps["num"]) / float(fps["den"])
            return max(0.0, float(self.preview_thread.current_frame - 1) / fps_float)
        except Exception:
            return 0.0

    def actionTutorial_trigger(self):
        """ Show tutorial again """
        s = get_app().get_settings()

        # Clear tutorial settings
        s.set("tutorial_enabled", True)
        s.set("tutorial_ids", "")

        # Show first tutorial dialog again
        if self.tutorial_manager:
            self.tutorial_manager.exit_manager()
            self.tutorial_manager = TutorialManager(self)
            self.tutorial_manager.process_visibility()


    def _set_status_project_info(self, name, profile, unsaved):
        """Right-hand status bar text: project name, an unsaved dot, and the profile (resolution and fps).

        Driven by SetWindowTitle, which already runs on every project, profile and save-state change, so the
        status bar needs no timer and no polling. Themes that hide the status bar are unaffected.
        """
        status = getattr(self, "statusBar", None)
        if status is None:
            return
        label = getattr(self, "_status_project_label", None)
        if label is None:
            from qt_api import QLabel
            label = QLabel(status)
            label.setObjectName("statusProjectInfo")
            status.addPermanentWidget(label)
            self._status_project_label = label
        label.setText("%s%s   \u00b7   %s" % (name, " \u2022" if unsaved else "", profile))

    def set_status_credits(self, balance):
        """Credits left, at the right of the status bar (they used to sit in the chat header)."""
        status = getattr(self, "statusBar", None)
        if status is None:
            return
        label = getattr(self, "_status_credits_label", None)
        if label is None:
            from qt_api import QLabel
            label = QLabel(status)
            label.setObjectName("statusCreditsInfo")
            status.insertPermanentWidget(0, label)
            self._status_credits_label = label
        label.setVisible(balance is not None and balance >= 0)
        label.setText("%s credits" % balance if balance is not None and balance >= 0 else "")

    def SetWindowTitle(self, profile=None):
        """ Set the window title based on a variety of factors """

        # Get translation function
        app = get_app()
        _ = app._tr

        if not profile:
            profile = app.project.get("profile")

        def _apply():
            # Determine if the project needs saving (has any unsaved changes)
            save_indicator = ""
            if app.project.needs_save():
                save_indicator = "*"
                self.actionSave.setEnabled(True)
            else:
                self.actionSave.setEnabled(False)

            # Is this a saved project?
            if not app.project.current_filepath:
                title = "%s %s [%s] - %s" % (
                    save_indicator, _("Untitled Project"), profile, info.PRODUCT_NAME)
            else:
                filename = os.path.basename(app.project.current_filepath)
                filename = os.path.splitext(filename)[0]
                title = "%s %s [%s] - %s" % (
                    save_indicator, filename, profile, info.PRODUCT_NAME)
            self.setWindowTitle(title)
            self._set_status_project_info(
                _("Untitled Project") if not app.project.current_filepath else filename,
                profile, bool(save_indicator))

        # Preview/save threads also call this; QAction.setEnabled must stay on the GUI thread.
        invoke_on_gui(_apply, context=self)

    # Update undo and redo buttons enabled/disabled to available changes
    def updateStatusChanged(self, undo_status, redo_status):
        def _apply():
            self.actionUndo.setEnabled(undo_status)
            self.actionRedo.setEnabled(redo_status)
            self.actionClearHistory.setEnabled(undo_status | redo_status)
            self.SetWindowTitle()

        invoke_on_gui(_apply, context=self)

    def addSelection(self, item_id, item_type, clear_existing=False):
        """Add an item to the selection list.

        When ``clear_existing`` is True and ``item_id`` is provided, any
        existing selections of **all** types are cleared before adding the new
        item. If ``item_id`` is empty, selections matching ``item_type`` are
        removed instead. This keeps the method focused on simply managing the
        selection list without extra special-casing.
        """
        if clear_existing:
            if item_id or not item_type:
                # Replace the entire selection list
                self.selected_items = []
            else:
                # Remove selections of the specified type only
                self.selected_items = [s for s in self.selected_items if s["type"] != item_type]

        if item_id:
            exists = any(
                s for s in self.selected_items if s["id"] == item_id and s["type"] == item_type
            )
            if not exists:
                self.selected_items.append({"id": item_id, "type": item_type})

            # Change selected item in properties view
            self.show_property_timer.start()

        # Notify UI that selection has potentially changed
        self.selection_timer.start()

    # Remove from the selected items
    def removeSelection(self, item_id, item_type):
        # Remove existing selection (if any)
        if item_id:
            found = False
            for sel in list(self.selected_items):
                if sel["id"] == item_id and sel["type"] == item_type:
                    self.selected_items.remove(sel)
                    found = True
                    break
            if not found:
                for sel in list(self.selected_items):
                    if sel["id"] == item_id:
                        self.selected_items.remove(sel)
                        break

        # Move selection to next selected clip (if any)
        self.show_property_id = ""
        self.show_property_type = ""
        if self.selected_items:
            self.show_property_id = self.selected_items[0]["id"]
            self.show_property_type = self.selected_items[0]["type"]

        # Change selected item
        self.show_property_timer.start()
        self.selection_timer.start()

    def emit_selection_signal(self):
        """Emit a signal for selection changed. Callback for selection timer."""
        if not self.selected_items:
            # Clear properties view (if no other items are selected)
            if self.propertyTableView:
                self.propertyTableView.loadProperties.emit([])

        # Notify UI that selection has been potentially changed
        self.SelectionChanged.emit()

        # Update transform handles based on current selection
        if get_app().get_settings().get("auto-transform"):
            self.TransformSignal.emit(self.selected_clips)

            emitted_transform = False
            for sel in self.selected_items:
                if sel["type"] == "effect":
                    effect = Effect.get(id=sel["id"])
                    if effect and (
                        effect.data.get("has_tracked_object")
                        or effect.data.get("class_name") in ("Bars", "Blur", "Caption", "Crop", "Pixelate")
                        or all(prop in effect.data for prop in ("left", "top", "right", "bottom"))
                    ):
                        clip_id = effect.parent['id']
                        self.KeyFrameTransformSignal.emit(sel["id"], clip_id)
                        emitted_transform = True

            if not emitted_transform:
                self.KeyFrameTransformSignal.emit("", "")

    def selected_files(self):
        """ Return a list of File objects for the Project Files dock's selection """
        return self.files_model.selected_files()

    def selected_file_ids(self):
        """ Return a list of File IDs for the Project Files dock's selection """
        return self.files_model.selected_file_ids()

    def selected_ids(self, item_type):
        """Return list of selected ids matching item_type"""
        return [s["id"] for s in self.selected_items if s["type"] == item_type]

    @property
    def selected_clips(self):
        return self.selected_ids("clip")

    @property
    def selected_transitions(self):
        return self.selected_ids("transition")

    @property
    def selected_effects(self):
        return self.selected_ids("effect")

    def current_file(self):
        """ Return the Project Files dock's currently-active item as a File object """
        return self.files_model.current_file()

    def current_file_id(self):
        """ Return the ID of the Project Files dock's currently-active item """
        return self.files_model.current_file_id()

    # Update window settings in setting store
    def save_settings(self):
        s = get_app().get_settings()

        # Save window state and geometry (saves toolbar and dock locations)
        s.set('window_state_v2', qt_types.bytes_to_str(self.saveState()))
        s.set('window_geometry_v2', qt_types.bytes_to_str(self.saveGeometry()))
        # Qt's saveState() does not capture docks removed via removeDockWidget(); save them explicitly.
        hidden = [d.objectName() for d in self.getDocks()
                  if self.dockWidgetArea(d) == Qt.NoDockWidgetArea]
        s.set('hidden_docks', hidden)
        dock = getattr(self, "dockTimeline", None)
        if dock:
            before = getattr(self, "_split_before_pages", None)  # a page is open: keep the real height, not the squeezed one
            s.set('timeline_height', before[1] if before else dock.height())
        dock = getattr(self, "dockVideo", None)
        if dock:
            s.set('video_dock_width', dock.width())

    # Get window settings from setting store
    def load_settings(self):
        s = get_app().get_settings()
        from qt_api import QT_API

        # Window state and geometry (also toolbar, dock locations and frozen UI state)
        if s.get('window_geometry_v2'):
            self.saved_geometry = qt_types.str_to_bytes(s.get('window_geometry_v2'))
        if s.get('window_state_v2'):
            self.saved_state = qt_types.str_to_bytes(s.get('window_state_v2'))
        self.saved_timeline_height = self._positive_int(s.get('timeline_height'))
        self.saved_video_dock_width = self._positive_int(s.get('video_dock_width'))

        # Load Recent Projects
        self.load_recent_menu()

        # The method restoreState restores the visibility of the toolBar,
        # but does not set the correct flag in the actionView_Toolbar.
        self.actionView_Toolbar.setChecked(self.toolBar.isVisibleTo(self))

    def load_recent_menu(self):
        """ Clear and load the list of recent menu items """
        s = get_app().get_settings()
        _ = get_app()._tr  # Get translation function

        # Get list of recent projects
        recent_projects = s.get("recent_projects")
        normalized_projects = []
        seen_projects = set()

        for file_path in recent_projects:
            normalized_path = normalized_local_path(file_path)
            comparable_path = comparable_local_path(normalized_path)
            if not normalized_path or comparable_path in seen_projects:
                continue
            seen_projects.add(comparable_path)
            normalized_projects.append(normalized_path)

        if normalized_projects != recent_projects:
            s.set("recent_projects", normalized_projects)
            s.save()
        recent_projects = normalized_projects

        # Add Recent Projects menu (after Open File)
        if not self.recent_menu:
            # Create a new recent menu
            self.recent_menu = self.menuFile.addMenu(
                QIcon.fromTheme("document-open-recent"),
                _("Recent Projects"))
            self.menuFile.insertMenu(self.actionRecentProjects, self.recent_menu)
        else:
            # Remove all actions individually instead of clear() — PySide6's
            # clear() can delete QActions owned by other parents (e.g. actionClearRecents),
            # crashing the next load_recent_menu call with "C++ object already deleted".
            for _action in list(self.recent_menu.actions()):
                self.recent_menu.removeAction(_action)

        # Add recent projects to menu
        # Show just a placeholder menu, if we have no recent projects list
        if not recent_projects:
            self.recent_menu.addAction(_("No Recent Projects")).setDisabled(True)
            return

        for file_path in reversed(recent_projects):
            # Add each recent project
            native_path = native_display_path(file_path)
            new_action = self.recent_menu.addAction(native_path)
            new_action.setToolTip(native_path)
            new_action.triggered.connect(functools.partial(self.recent_project_clicked, file_path))

        # Add 'Clear Recent Projects' menu to bottom of list
        self.recent_menu.addSeparator()
        self.recent_menu.addAction(self.actionClearRecents)
        try:
            self.actionClearRecents.triggered.disconnect(self.clear_recents_clicked)
        except TypeError:
            pass
        self.actionClearRecents.triggered.connect(self.clear_recents_clicked)

        # Build recovery menu as well
        self.load_restore_menu()

        # Collect / reclaim media (storage tools)
        if not getattr(self, "_media_storage_actions_added", False):
            self.menuFile.addSeparator()
            collect_action = self.menuFile.addAction(_("Collect Media into Project..."))
            collect_action.triggered.connect(self.actionCollectMedia_trigger)
            reclaim_action = self.menuFile.addAction(_("Reclaim Duplicate Media..."))
            reclaim_action.triggered.connect(self.actionReclaimMedia_trigger)
            self._media_storage_actions_added = True

    def time_ago_string(self, timestamp):
        """ Returns a friendly time difference string for the given timestamp. """
        _ = get_app()._tr

        SECONDS_IN_MINUTE = 60
        SECONDS_IN_HOUR = SECONDS_IN_MINUTE * 60
        SECONDS_IN_DAY = SECONDS_IN_HOUR * 24
        SECONDS_IN_WEEK = SECONDS_IN_DAY * 7
        SECONDS_IN_MONTH = SECONDS_IN_WEEK * 4
        SECONDS_IN_YEAR = SECONDS_IN_MONTH * 12

        delta = datetime.now() - datetime.fromtimestamp(timestamp)
        seconds = delta.total_seconds()

        if seconds < SECONDS_IN_MINUTE:
            return _("{} seconds ago").format(int(seconds))
        elif seconds < SECONDS_IN_HOUR:
            minutes = seconds // SECONDS_IN_MINUTE
            return _("{} minutes ago").format(int(minutes))
        elif seconds < SECONDS_IN_DAY:
            hours = seconds // SECONDS_IN_HOUR
            return _("{} hours ago").format(int(hours))
        elif seconds < SECONDS_IN_WEEK:
            days = seconds // SECONDS_IN_DAY
            return _("{} days ago").format(int(days))
        elif seconds < SECONDS_IN_MONTH:
            weeks = seconds // SECONDS_IN_WEEK
            return _("{} weeks ago").format(int(weeks))
        elif seconds < SECONDS_IN_YEAR:
            months = seconds // SECONDS_IN_MONTH
            return _("{} months ago").format(int(months))
        else:
            years = seconds // SECONDS_IN_YEAR
            return _("{} years ago").format(int(years))

    def load_restore_menu(self):
        """ Clear and load the list of restore version menu items """
        _ = get_app()._tr

        # Add Restore Previous Version menu (after Open File)
        if not self.restore_menu:
            # Create a new restore menu
            self.restore_menu = self.menuFile.addMenu(QIcon.fromTheme("edit-undo"), _("Recovery"))
            self.restore_menu.aboutToShow.connect(self.populate_restore_menu)
            self.menuFile.insertMenu(self.actionRecoveryProjects, self.restore_menu)

    def populate_restore_menu(self):
        """Clear and re-Add the restore project menu items as needed"""
        app = get_app()
        _ = get_app()._tr
        current_filepath = app.project.current_filepath if app.project else None

        # Clear the existing children
        self.restore_menu.clear()

        # Get a list of recovery files matching the current project (latest first)
        from classes.project_recovery import recovery_files_for
        recovery_files = recovery_files_for(current_filepath)

        # Show just a placeholder menu, if we have no recovery files
        if not recovery_files:
            self.restore_menu.addAction(_("No Previous Versions Available")).setDisabled(True)
            return

        for timestamp, file_path in recovery_files:
            friendly_time = self.time_ago_string(timestamp)
            full_datetime = datetime.fromtimestamp(timestamp).strftime('%b %d, %H:%M')

            # Add each recovery file with a tooltip
            new_action = self.restore_menu.addAction(f"{friendly_time} ({full_datetime})")
            new_action.triggered.connect(functools.partial(self.restore_version_clicked, file_path))

    def restore_version_clicked(self, file_path):
        """Restore a previous project file from the recovery folder"""
        app = get_app()
        current_filepath = app.project.current_filepath if app.project else None
        try:
            self.restore_recovery_file(file_path)
            # Open the recovered project
            self.OpenProjectSignal.emit(current_filepath)
        except Exception as ex:
            log.error(f"Error recovering project from `{file_path}` to `{current_filepath}`: {ex}", exc_info=True)

    def restore_recovery_file(self, file_path):
        """Put a recovery copy in place of the current project file (File > Recovery core).

        The current file is first kept as ``<name>-<timestamp>-backup.zvn`` next
        to it. Does not reopen the project; raises on failure. Returns
        (restored_project_path, backup_path_or_None).
        """
        with self.lock:
            app = get_app()
            current_filepath = app.project.current_filepath if app.project else None
            if not current_filepath:
                raise ValueError("the project has never been saved, so it has no recovery versions")

            # Rename the original project file
            recovered_filename = (
                os.path.splitext(os.path.basename(current_filepath))[0]
                + f"-{int(time())}-backup{info.PROJECT_EXT}"
            )
            recovered_filepath = os.path.join(os.path.dirname(current_filepath), recovered_filename)
            backup_path = None
            if os.path.exists(current_filepath):
                shutil.move(current_filepath, recovered_filepath)
                backup_path = recovered_filepath
                log.info(f"Backup current project to: {recovered_filepath}")

            try:
                # Unzip if the selected recovery file is a .zip file
                if file_path.endswith(".zip"):
                    with zipfile.ZipFile(file_path, 'r') as zipf:
                        extracted_files = zipf.namelist()
                        if len(extracted_files) != 1:
                            raise ValueError("Unexpected number of files in recovery zip.")
                        # Extract over top original project file
                        with zipf.open(extracted_files[0]) as src, open(current_filepath, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                else:
                    # Replace the original project file with the recovery file
                    shutil.copyfile(file_path, current_filepath)
            except Exception:
                # Put the original back rather than leave no project file behind
                if backup_path and not os.path.exists(current_filepath):
                    shutil.move(backup_path, current_filepath)
                raise
            log.info(f"Recovery file `{file_path}` restored to: `{current_filepath}`")
            return current_filepath, backup_path

    def remove_recent_project(self, file_path):
        """Remove a project from the Recent menu if Zenvi can't find it"""
        s = get_app().get_settings()
        recent_projects = s.get("recent_projects")
        file_key = comparable_local_path(file_path)
        recent_projects = [
            existing_path for existing_path in recent_projects
            if comparable_local_path(existing_path) != file_key
        ]
        s.set("recent_projects", recent_projects)
        s.save()

    def recent_project_clicked(self, file_path):
        """ Load a recent project when clicked """
        self.OpenProjectSignal.emit(file_path)

    def clear_recents_clicked(self):
        """Clear all recent projects"""
        s = get_app().get_settings()
        s.set("recent_projects", [])
        s.save()

        # Reload recent project list
        self.load_recent_menu()

    def setup_toolbars(self):
        _ = get_app()._tr  # Get translation function

        # Logout action — icon-only, lives on the main toolbar beside Save/Export.
        # Themes pick this up by name (see themes/*/theme.py toolbar settings).
        from classes.ui_util import get_icon
        _logout_icon = get_icon("system-log-out")
        if not _logout_icon or _logout_icon.isNull():
            # Fallback: bundled icon (works on Linux, macOS, Windows)
            _logout_icon = QIcon(os.path.join(info.IMAGES_PATH, "logout.svg"))
        self.actionLogout = QAction(_logout_icon, _("Log Out"), self)
        self.actionLogout.setObjectName("actionLogout")
        self.actionLogout.setToolTip(_("Log Out"))
        self.actionLogout.triggered.connect(self.logout_clicked)

        # Start undo and redo actions disabled
        self.actionUndo.setEnabled(False)
        self.actionRedo.setEnabled(False)

        # Build files toolbar (hidden – actions remain available via context menu)
        self.filesToolbar = QToolBar("Files Toolbar")
        self.filesToolbar.setObjectName("filesToolbar")
        self.filesActionGroup = QActionGroup(self)
        self.filesActionGroup.setExclusive(True)
        self.filesActionGroup.addAction(self.actionFilesShowAll)
        self.filesActionGroup.addAction(self.actionFilesShowVideo)
        self.filesActionGroup.addAction(self.actionFilesShowAudio)
        self.filesActionGroup.addAction(self.actionFilesShowImage)
        self.actionFilesShowAll.setChecked(True)
        # Search bar pinned to the top of the Files panel. Typing filters the
        # Project Files list live (by name/tag, wired in FilesListView) and, after a
        # short debounce, searches stock footage + music (see _on_files_search).
        self.filesToolbar.setMovable(False)
        self.filesToolbar.setFloatable(False)
        self.filesToolbar.setStyleSheet(
            "QToolBar { border: none; background: transparent; padding: 4px 2px; }")
        self.filesFilter = QLineEdit()
        self.filesFilter.setObjectName("filesFilter")
        self.filesFilter.setPlaceholderText(_("Search files, footage & music…"))
        self.filesFilter.setClearButtonEnabled(True)
        self.filesToolbar.addWidget(self.filesFilter)
        self.tabFiles.layout().insertWidget(0, self.filesToolbar)
        # Debounce stock searches so we don't hit the network on every keystroke.
        self._stock_search_timer = QTimer(self)
        self._stock_search_timer.setSingleShot(True)
        self._stock_search_timer.timeout.connect(self._on_files_search)
        self.filesFilter.returnPressed.connect(self._on_files_search)
        self.filesFilter.textChanged.connect(self._on_files_filter_changed)

        # Add transitions toolbar
        self.transitionsToolbar = QToolBar("Transitions Toolbar")
        self.transitionsToolbar.setObjectName("transitionsToolbar")
        self.transitionsActionGroup = QActionGroup(self)
        self.transitionsActionGroup.setExclusive(True)
        self.transitionsActionGroup.addAction(self.actionTransitionsShowAll)
        self.transitionsActionGroup.addAction(self.actionTransitionsShowCommon)
        self.actionTransitionsShowAll.setChecked(True)
        self.transitionsToolbar.addAction(self.actionTransitionsShowAll)
        self.transitionsToolbar.addAction(self.actionTransitionsShowCommon)
        self.transitionsFilter = QLineEdit(self.transitionsToolbar)
        self.transitionsFilter.setObjectName("transitionsFilter")
        self.transitionsFilter.setPlaceholderText(_("Filter"))
        self.transitionsFilter.setClearButtonEnabled(True)
        self.transitionsToolbar.addWidget(self.transitionsFilter)
        self.tabTransitions.layout().addWidget(self.transitionsToolbar)

        # Add effects toolbar
        self.effectsToolbar = QToolBar("Effects Toolbar")
        self.effectsToolbar.setObjectName("effectsToolbar")
        self.effectsFilter = QLineEdit()
        self.effectsActionGroup = QActionGroup(self)
        self.effectsActionGroup.setExclusive(True)
        self.effectsActionGroup.addAction(self.actionEffectsShowAll)
        self.effectsActionGroup.addAction(self.actionEffectsShowVideo)
        self.effectsActionGroup.addAction(self.actionEffectsShowAudio)
        self.actionEffectsShowAll.setChecked(True)
        self.effectsToolbar.addAction(self.actionEffectsShowAll)
        self.effectsToolbar.addAction(self.actionEffectsShowVideo)
        self.effectsToolbar.addAction(self.actionEffectsShowAudio)
        self.effectsFilter.setObjectName("effectsFilter")
        self.effectsFilter.setPlaceholderText(_("Filter"))
        self.effectsFilter.setClearButtonEnabled(True)
        self.effectsToolbar.addWidget(self.effectsFilter)
        self.tabEffects.layout().addWidget(self.effectsToolbar)

        # Add emojis toolbar
        self.emojisToolbar = QToolBar("Emojis Toolbar")
        self.emojisToolbar.setObjectName("emojisToolbar")
        self.emojiFilterGroup = QComboBox()
        self.emojisFilter = QLineEdit()
        self.emojisFilter.setObjectName("emojisFilter")
        self.emojisFilter.setPlaceholderText(_("Filter"))
        self.emojisFilter.setClearButtonEnabled(True)
        self.emojisToolbar.addWidget(self.emojiFilterGroup)
        self.emojisToolbar.addWidget(self.emojisFilter)
        self.tabEmojis.layout().addWidget(self.emojisToolbar)

        # Add Video Preview toolbar
        self.videoToolbar = QToolBar("Video Toolbar")
        self.videoToolbar.setObjectName("videoToolbar")
        self.tabVideo.layout().addWidget(self.videoToolbar)

        # Add Timeline toolbar
        self.timelineToolbar = QToolBar("Timeline Toolbar", self)
        self.timelineToolbar.setObjectName("timelineToolbar")

        # Captions dock: HyperFrames caption styles for the selected clip
        from windows.views.captions_dock import CaptionsDock
        self.captionsDock = CaptionsDock(self)
        self.tabCaptions.layout().addWidget(self.captionsDock)

        # Get project's initial zoom value
        initial_scale = float(get_app().project.get("scale") or 15.0)

        # Setup Zoom Slider widget
        from windows.views.zoom_slider import ZoomSlider
        self.sliderZoomWidget = ZoomSlider(self)
        self.sliderZoomWidget.setMinimumHeight(20)
        self.sliderZoomWidget.setZoomFactor(initial_scale)

        # add zoom widgets
        self.timelineToolbar.addWidget(self.sliderZoomWidget)

        # Add timeline toolbar to web frame
        self.frameWeb.addWidget(self.timelineToolbar)

    def zenvi_session_ended(self):
        """The auth server rejected the stored sign-in (it was revoked or expired).

        Explains and waits for a click before opening the browser, and keeps
        the editor open if the user would rather sign in later.
        """
        if getattr(self, "_session_ended_prompt_open", False) or self.shutting_down:
            return
        self._session_ended_prompt_open = True
        try:
            from windows.login_window import LoginWindow
            login_dlg = LoginWindow(
                parent=None,
                auto_open_browser=False,
                message="Your Zenvi sign-in has ended",
            )
            if login_dlg.exec_() == LoginWindow.Accepted and getattr(self, "dockAIChat", None):
                self.dockAIChat.refresh_credits_for_account()
        finally:
            self._session_ended_prompt_open = False

    def logout_clicked(self, checked=False):
        """Sign the current user out of their Zenvi account."""
        reply = QMessageBox.question(
            self,
            "Log Out",
            "Are you sure you want to log out?",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if reply != QMessageBox.Yes:
            return

        from classes.auth_manager import AuthManager
        AuthManager.instance().clear_session()

        # Hide main window and re-show login dialog. The browser opens only
        # when asked: it may still be signed in to the account just left.
        self.hide()
        from windows.login_window import LoginWindow
        login_dlg = LoginWindow(parent=None, auto_open_browser=False,
                                message="You're signed out of Zenvi")
        result = login_dlg.exec_()
        if result == LoginWindow.Accepted:
            self.show()
            info.schedule_application_icon(self)
            if getattr(self, "dockAIChat", None):
                self.dockAIChat.refresh_credits_for_account()
        else:
            self.close()

    def clearSelections(self):
        """Clear all selection containers and reset preview transforms"""
        # Reset any active transform state on the video preview. This prevents
        # the preview widget from holding references to libopenshot objects that
        # may become invalid after timeline changes.
        if hasattr(self, "videoPreview") and self.videoPreview:
            self.videoPreview.clearTransformState()

        self.selected_items = []
        self.selected_markers = []
        self.selected_tracks = []

        # Clear selection in properties view
        if self.propertyTableView:
            self.propertyTableView.loadProperties.emit([])

        # Notify UI that selection has been potentially changed
        self.selection_timer.start()

    def verifySelections(self):
        """Clear any invalid selections"""
        for sel in list(self.selected_items):
            if sel["type"] == "clip" and not Clip.get(id=sel["id"]):
                self.removeSelection(sel["id"], "clip")
            elif sel["type"] == "transition" and not Transition.get(id=sel["id"]):
                self.removeSelection(sel["id"], "transition")
            elif sel["type"] == "effect" and not Effect.get(id=sel["id"]):
                self.removeSelection(sel["id"], "effect")

    def _ensure_update_button(self):
        """Place the update pill on the main toolbar exactly once.

        The Cosmic theme adds this same widget instance declaratively via
        set_toolbar_buttons(); other themes never rebuild the toolbar, so it is
        added here instead. Calling this repeatedly — or after a theme switch
        has cleared the toolbar — is safe."""
        button = self.update_status_button

        for action in self.toolBar.actions():
            if isinstance(action, QWidgetAction) and action.defaultWidget() is button:
                action.setVisible(True)
                button.setVisible(True)
                return

        # Not on the toolbar yet — push it to the far right behind a spacer
        spacer = QWidget(self)
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.toolBar.addWidget(spacer)
        self.toolBar.addWidget(button).setVisible(True)
        button.setVisible(True)

    def _sync_update_panel(self):
        """Keep an open update popup in step with the toolbar pill."""
        if self._update_panel and self._update_panel.isVisible():
            self._update_panel.sync_from_button(self.update_status_button)

    def foundCurrentVersion(self, version):
        """Handle the callback for detecting the latest released version."""
        if version and is_version_newer(version, info.VERSION):
            # A download already running, finished, or failed is further along
            # than bare "available" — never regress the pill (failed used to
            # get overwritten and send people to the website).
            if self.update_status_button.state not in (
                    STATE_DOWNLOADING, STATE_READY, STATE_FAILED):
                self.update_status_button.set_available(version)
                self._ensure_update_button()

        # Initialize sentry exception tracing (now that we know the current version)
        from classes import sentry
        sentry.init_tracing()
        # sdk.init() reinstalls Sentry's excepthook on top of crash_handler;
        # wrap it again so we stay outermost (same as launch.py after tracing).
        try:
            from classes import crash_handler
            crash_handler.install()
        except Exception:
            pass

    def updateDownloadProgress(self, version, percent, downloaded, total):
        """Handle live download progress from the background auto-updater."""
        self.update_status_button.set_downloading(version, percent, downloaded, total)
        self._ensure_update_button()
        self._sync_update_panel()

    def updateDownloaded(self, version):
        """Handle the callback when a new version has been downloaded and staged.
        The update will be applied automatically on the next app launch."""
        if not version or not is_version_newer(version, info.VERSION):
            return

        # The manifest carries the size, so a session that finds an update
        # staged by a previous run can still report how large it is
        manifest = get_update_manifest() or {}
        from classes import update_installer
        self.update_status_button.set_ready(
            version, manifest.get("size", 0), note=update_installer.last_failure(version))
        self._ensure_update_button()
        self._sync_update_panel()

    def updateFailed(self, version, reason):
        """Handle a failed background download — offer a manual download instead."""
        log.warning("Auto-update download failed for %s: %s", version, reason)
        self.update_status_button.set_failed(version, reason)
        self._ensure_update_button()
        self._sync_update_panel()

    def handleSeek(self, frame, _start_preroll=True):
        """ Always update the property view when we seek to a new position """
        # Notify properties dialog
        if self.propertyTableView:
            self.propertyTableView.select_frame(frame)

    def _on_plan_execute_requested(self, plan_id):
        """Execute plan from Plan dock."""
        log.info("Plan execute requested: %s", plan_id)
        try:
            if hasattr(self, 'dockAIChat'):
                model_id = ""
                if hasattr(self.dockAIChat, 'model_combo') and self.dockAIChat.model_combo:
                    model_id = self.dockAIChat.model_combo.currentData() or ""
                self.dockAIChat._execute_plan(plan_id, model_id)
        except Exception as e:
            log.error("Plan execute handling failed: %s", e, exc_info=True)

    def _on_plan_edit_requested(self):
        """Open Plan mode to revise a blocked plan."""
        try:
            if hasattr(self, 'dockAIChat'):
                self.dockAIChat._edit_plan_in_planning_mode()
        except Exception as e:
            log.error("Plan edit handling failed: %s", e, exc_info=True)

    def moveEvent(self, event):
        """ Move tutorial dialogs also (if any)"""
        QMainWindow.moveEvent(self, event)
        if self.tutorial_manager:
            self.tutorial_manager.re_position_dialog()

    def resizeEvent(self, event):
        QMainWindow.resizeEvent(self, event)
        if self.tutorial_manager:
            self.tutorial_manager.re_position_dialog()

    def showEvent(self, event):
        """ Have any child windows follow main-window state """
        QMainWindow.showEvent(self, event)
        if not getattr(self, "_zenvi_icon_on_show", False):
            info.schedule_application_icon(self)
            self._zenvi_icon_on_show = True
        for child in self.getDocks():
            if child.isFloating() and child.isEnabled():
                child.raise_()
                child.show()
        if (self.saved_geometry or self.saved_state) and not self._restored_saved_window:
            # Delay the restore until after the window is shown so layouts are settled.
            QTimer.singleShot(0, self._restore_saved_window)

    def hideEvent(self, event):
        """ Have any child windows hide with main window """
        QMainWindow.hideEvent(self, event)
        for child in self.getDocks():
            if child.isFloating() and child.isVisible():
                child.hide()

    def _restore_saved_window(self):
        """Apply saved geometry/state after the first show event."""
        if self._restored_saved_window:
            return
        self._restored_saved_window = True
        self._capture_missing_dock_size_fallbacks()
        if self.saved_geometry:
            self.restoreGeometry(self.saved_geometry)
        if self.saved_state:
            self._restore_state_and_timeline()

    def _is_default_window_state(self):
        """True when the saved layout matches the shipped Simple View blob."""
        if not self.saved_state:
            return True
        return self.saved_state == qt_types.str_to_bytes(_DEFAULT_WINDOW_STATE)

    def _dock_plan_with_media_tabs(self, hidden_names=()):
        """Keep the Plan panel as one more vertical tab beside the media (Files, Transitions, Effects, Emojis).

        Saved layouts remember it on the right, so this runs after every restore. It leaves the panel alone when the
        user closed it, floated it, or already has it in that tab group, and Files stays the open tab.
        """
        plan = getattr(self, "dockPlan", None)
        files = getattr(self, "dockFiles", None)
        if plan is None or files is None or "dockPlan" in (hidden_names or ()) or plan.isFloating():
            return
        try:
            if self.dockWidgetArea(files) == Qt.NoDockWidgetArea or plan in self.tabifiedDockWidgets(files):
                return
            self.tabifyDockWidget(files, plan)
            plan.show()
            files.raise_()
        except Exception:
            # Layout polish must never stop the app from opening; the Plan panel just stays where it was
            log.error("Could not dock the Plan panel with the media tabs", exc_info=True)

    # One key per region, like Cursor's sidebar / panel / chat toggles. They are kept apart from the configurable
    # keyboard settings (initShortcuts rebuilds those); none of these keys is used by any default shortcut.
    PANEL_SHORTCUTS = (
        ("Ctrl+B", "media"),       # the left tab group: Files, Transitions, Effects, Emojis, Plan
        ("Ctrl+Alt+B", "chat"),    # the chat
        ("Ctrl+Alt+J", "timeline"),
    )

    # Two whole-window arrangements, like Cursor's Editor / Agents switch: the human edits with everything
    # showing, or the assistant drives and only the preview and the chat stay.
    LAYOUT_PRESETS = {
        "editor": {"media": True, "chat": True, "timeline": True},
        "agent": {"media": False, "chat": True, "timeline": False},
    }
    PRESET_SHORTCUTS = (("Ctrl+Alt+1", "editor"), ("Ctrl+Alt+2", "agent"))

    def _install_panel_shortcuts(self):
        """Create the collapse/expand shortcuts once the docks exist."""
        if getattr(self, "_panel_shortcuts", None):
            return
        self._panel_shortcuts = []
        for key, region in self.PANEL_SHORTCUTS:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.WindowShortcut)
            shortcut.activated.connect(lambda region=region: self.toggle_panel(region))
            self._panel_shortcuts.append(shortcut)
        for key, preset in self.PRESET_SHORTCUTS:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.WindowShortcut)
            shortcut.activated.connect(lambda preset=preset: self.apply_layout_preset(preset))
            self._panel_shortcuts.append(shortcut)

    def _panel_docks(self, region):
        """The docks that make up one collapsible region."""
        if region == "media":
            files = getattr(self, "dockFiles", None)
            if files is None:
                return []
            return [files] + list(self.tabifiedDockWidgets(files))
        dock = getattr(self, {"chat": "dockAIChat", "timeline": "dockTimeline"}.get(region, ""), None)
        return [dock] if dock is not None else []

    def toggle_panel(self, region):
        """Collapse a region if any of it is showing; bring back what was showing if it is all hidden."""
        docks = self._panel_docks(region)
        if not docks:
            return
        memory = self.__dict__.setdefault("_collapsed_panels", {})
        sizes = self.__dict__.setdefault("_collapsed_sizes", {})
        showing = [dock for dock in docks if dock.isVisible()]
        vertical = region == "timeline"
        if showing:
            memory[region] = showing
            # A hidden dock gives its space away; remember it so the panel comes back the size it was
            sizes[region] = showing[0].height() if vertical else showing[0].width()
            for dock in showing:
                dock.hide()
        else:
            for dock in memory.get(region) or docks[:1]:
                dock.show()
            docks[0].raise_()
            size = sizes.get(region)
            if size:
                self.resizeDocks([docks[0]], [size], Qt.Vertical if vertical else Qt.Horizontal)

    def apply_layout_preset(self, name):
        """Show or hide each region to match a preset, using the same toggle (and memory) as the single keys."""
        wanted = self.LAYOUT_PRESETS.get(name)
        if not wanted:
            return
        for region, show in wanted.items():
            docks = self._panel_docks(region)
            if docks and any(dock.isVisible() for dock in docks) != show:
                self.toggle_panel(region)

    def _apply_default_ai_chat_dock(self):
        """Show Zenvi Assistant docked on the right (default layout)."""
        if not getattr(self, "dockAIChat", None):
            return
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockAIChat)
        self.dockAIChat.show()
        self.resizeDocks([self.dockAIChat], [360], Qt.Horizontal)

    def _restore_state_and_timeline(self):
        """Restore saved dock state and then apply stable logical dock sizes."""
        if self.saved_state:
            self.restoreState(self.saved_state)
        # Re-apply removed-dock state that Qt's saveState/restoreState doesn't preserve.
        hidden_names = get_app().get_settings().get('hidden_docks') or []
        self._restore_hidden_docks(hidden_names)
        self._apply_saved_dock_sizes()
        if self._is_first_launch or self._is_default_window_state():
            self._apply_default_ai_chat_dock()
        self._dock_plan_with_media_tabs(hidden_names)
        self._install_panel_shortcuts()
        # Panels restored as floating need their dockable title bar back
        self.style_dock_widgets()
        if self._active_builtin_view() == "recording":
            QTimer.singleShot(250, self._repair_recording_view_split)

    def _repair_recording_view_split(self):
        """Restore Recording View's adjustable Video/Timeline vertical split."""
        if self._active_builtin_view() != "recording":
            return
        video_dock = getattr(self, "dockVideo", None)
        timeline_dock = getattr(self, "dockTimeline", None)
        if not video_dock or not timeline_dock:
            return
        if video_dock.isFloating():
            video_dock.setFloating(False)
        if timeline_dock.isFloating():
            timeline_dock.setFloating(False)
        if self.dockWidgetArea(video_dock) == Qt.NoDockWidgetArea:
            self.addDockWidget(Qt.TopDockWidgetArea, video_dock)
        if self.dockWidgetArea(timeline_dock) == Qt.NoDockWidgetArea:
            self.addDockWidget(Qt.BottomDockWidgetArea, timeline_dock)
        self.splitDockWidget(video_dock, timeline_dock, Qt.Vertical)
        video_dock.show()
        timeline_dock.show()
        self._apply_saved_timeline_height()
        self.style_dock_widgets()

    def _capture_missing_dock_size_fallbacks(self):
        """Use the initial shown layout as a fallback for newly introduced dock sizes."""
        video_dock = getattr(self, "dockVideo", None)
        if (video_dock
                and not getattr(self, "saved_video_dock_width", None)
                and video_dock.width() > 0):
            self.saved_video_dock_width = video_dock.width()

    @staticmethod
    def _positive_int(value):
        """Return value as a positive int, or None."""
        try:
            value = int(value)
        except (TypeError, ValueError):
            return None
        return value if value > 0 else None

    def _force_dock_extent_once(self, dock, size, orientation):
        """Force one saved logical dock splitter extent, then restore flexibility."""
        if not dock:
            return
        size = self._positive_int(size)
        if not size:
            return
        if orientation == Qt.Horizontal:
            size = min(size, max(160, int(self.width() * 0.85)))
            current = dock.width()
            old_min = dock.minimumWidth()
            old_max = dock.maximumWidth()
            set_fixed = dock.setFixedWidth
            restore = lambda: (dock.setMinimumWidth(old_min), dock.setMaximumWidth(old_max))
        else:
            size = min(size, max(100, int(self.height() * 0.85)))
            current = dock.height()
            old_min = dock.minimumHeight()
            old_max = dock.maximumHeight()
            set_fixed = dock.setFixedHeight
            restore = lambda: (dock.setMinimumHeight(old_min), dock.setMaximumHeight(old_max))
        if current != size:
            # Startup forces a dock again before its queued restore has run. Only the
            # first call saw the real limits; a second restore would pin the dock.
            pending = vars(self).setdefault("_pending_dock_extent_restores", {})
            key = (dock, orientation)
            if key not in pending:
                pending[key] = restore
                QTimer.singleShot(0, lambda: pending.pop(key)())
            set_fixed(size)

    def _apply_saved_dock_sizes(self):
        """Apply saved logical sizes for docks Qt state commonly drifts."""
        self._force_dock_extent_once(
            getattr(self, "dockTimeline", None),
            self.saved_timeline_height,
            Qt.Vertical)
        self._force_dock_extent_once(
            getattr(self, "dockVideo", None),
            self.saved_video_dock_width,
            Qt.Horizontal)

    def _apply_saved_timeline_height(self):
        """Apply the saved timeline dock height."""
        self._force_dock_extent_once(
            getattr(self, "dockTimeline", None),
            self.saved_timeline_height,
            Qt.Vertical)

    def show_property_timeout(self):
        """Callback for show property timer"""

        # Emit load properties signal with current selection list
        self.propertyTableView.loadProperties.emit(list(self.selected_items))


    def _maybe_auto_detect_hw_decode(self, settings_store):
        """Probe HW decode once libopenshot is ready; never during settings.load()."""
        try:
            from classes.export_acceleration.hw_decode import (
                maybe_auto_detect_hardware_decoder,
            )

            detected = maybe_auto_detect_hardware_decoder(settings_store)
            if detected is not None:
                settings_store.save()
                log.info("Hardware decode auto-detect persisted: %s", detected)
        except Exception:
            log.warning("Hardware decode auto-detect failed", exc_info=True)

    def _start_background_render_manager(self, settings_store):
        """Start Phase 5 idle-time cache warming (and optional disk index)."""
        self.background_render_manager = None
        try:
            from classes.export_acceleration.background_render import BackgroundRenderManager

            warm = bool(settings_store.get("backgroundCacheWarming"))
            disk = bool(settings_store.get("backgroundDiskRenders"))
            if not warm and not disk:
                return

            def _busy():
                # Yield while exporting or while the user is actively seeking.
                if getattr(self, "shutting_down", False):
                    return True
                try:
                    mode = getattr(getattr(self, "preview_thread", None), "player", None)
                    if mode is not None and hasattr(mode, "Mode"):
                        import openshot as _os

                        if mode.Mode() == _os.PLAYBACK_PLAY:
                            return True
                except Exception:
                    pass
                return False

            mgr = BackgroundRenderManager(
                get_timeline=lambda: getattr(getattr(self, "timeline_sync", None), "timeline", None),
                get_project_data=lambda: dict(get_app().project._data)
                if get_app() and get_app().project
                else {},
                is_user_busy=_busy,
                enabled_warm=warm,
                enabled_disk=disk,
            )
            mgr.start()
            self.background_render_manager = mgr
        except Exception:
            log.debug("Background render manager not started", exc_info=True)

    def InitCacheSettings(self):
        """Set the correct cache settings for the timeline"""
        # Load user settings
        s = get_app().get_settings()
        log.info("InitCacheSettings")
        log.info("cache-mode: %s" % s.get("cache-mode"))
        log.info("cache-limit-mb: %s" % s.get("cache-limit-mb"))
        log.info("cache-ahead-percent: %s" % s.get("cache-ahead-percent"))
        log.info("cache-preroll-min-frames: %s" % s.get("cache-preroll-min-frames"))
        log.info("cache-preroll-max-frames: %s" % s.get("cache-preroll-max-frames"))
        log.info("cache-max-frames: %s" % s.get("cache-max-frames"))

        # Set preview cache settings
        lib_settings = openshot.Settings.Instance()
        lib_settings.VIDEO_CACHE_PERCENT_AHEAD = s.get("cache-ahead-percent")
        lib_settings.VIDEO_CACHE_MIN_PREROLL_FRAMES = s.get("cache-preroll-min-frames")
        lib_settings.VIDEO_CACHE_MAX_PREROLL_FRAMES = s.get("cache-preroll-max-frames")
        lib_settings.VIDEO_CACHE_MAX_FRAMES = s.get("cache-max-frames")

        # Get MB limit of cache (and convert to bytes)
        cache_limit = s.get("cache-limit-mb") * 1024 * 1024  # Convert MB to Bytes

        # Clear old cache
        new_cache_object = None
        if s.get("cache-mode") == "CacheMemory":
            # Create CacheMemory object, and set on timeline
            from classes.system_memory import ram_budget_bytes
            cache_limit = ram_budget_bytes(cache_limit)  # 768 MB is a tenth of an 8 GB laptop
            log.info("Creating CacheMemory object with %s byte limit" % cache_limit)
            new_cache_object = openshot.CacheMemory(cache_limit)
            self.timeline_sync.timeline.SetCache(new_cache_object)

        elif s.get("cache-mode") == "CacheDisk":
            # Create CacheDisk object, and set on timeline
            log.info("Creating CacheDisk object with %s byte limit at %s" % (
                cache_limit, info.PREVIEW_CACHE_PATH))
            image_format = s.get("cache-image-format")
            image_quality = s.get("cache-quality")
            image_scale = s.get("cache-scale")
            new_cache_object = openshot.CacheDisk(
                info.PREVIEW_CACHE_PATH,
                image_format,
                image_quality,
                image_scale,
                cache_limit,
                )
            self.timeline_sync.timeline.SetCache(new_cache_object)

        # Clear old cache before it goes out of scope
        if self.cache_object:
            self.cache_object.Clear()
        # Update cache reference, so it doesn't go out of scope
        self.cache_object = new_cache_object

    def initModels(self):
        """Set up model/view classes for MainWindow"""
        s = get_app().get_settings()

        # Setup files tree and list view (both share a model)
        self.files_model = FilesModel(
            proxy_service=getattr(self, "proxy_service", None),
            generation_queue=getattr(self, "generation_queue", None),
        )
        self.filesTreeView = FilesTreeView(self.files_model)
        self.filesListView = FilesListView(self.files_model)
        self.files_model.update_model()
        # Footage indexed before (or with the other search model) is embedded again in the background.
        self.projectChanged.connect(self.files_model.requeue_unsearchable)

        # Unified media browser: the project-files card view (filesListView) is
        # embedded together with stock footage + music in a single scroll area, so
        # everything scrolls as one. Details view (filesTreeView) stays a separate
        # widget, shown only in details mode.
        from windows.views.stock_search_view import StockSearchView
        self.stockSearchView = StockSearchView(self)
        self.stockSearchView.set_files_view(self.filesListView)
        self.tabFiles.layout().insertWidget(-1, self.filesTreeView)
        self.tabFiles.layout().insertWidget(-1, self.stockSearchView)

        if s.get("file_view") == "details":
            self.filesView = self.filesTreeView
            self.stockSearchView.hide()
            self.filesTreeView.show()
        else:
            self.filesView = self.filesListView
            self.filesTreeView.hide()
            self.stockSearchView.show()
        self.filesView.setFocus()
        if self.filesView == self.filesTreeView:
            self.filesTreeView.refresh_view()

        # Setup transitions tree and list views
        self.transition_model = TransitionsModel()
        self.transitionsTreeView = TransitionsTreeView(self.transition_model)
        self.transitionsListView = TransitionsListView(self.transition_model)
        self.transition_model.update_model()
        self.tabTransitions.layout().insertWidget(-1, self.transitionsTreeView)
        self.tabTransitions.layout().insertWidget(-1, self.transitionsListView)
        if s.get("transitions_view") == "details":
            self.transitionsView = self.transitionsTreeView
            self.transitionsListView.hide()
        else:
            self.transitionsView = self.transitionsListView
            self.transitionsTreeView.hide()
        # Show our currently-enabled transitions view
        self.transitionsView.show()
        self.transitionsView.setFocus()
        if self.transitionsView == self.transitionsTreeView:
            self.transitionsTreeView.refresh_columns()

        # Setup effects tree
        self.effects_model = EffectsModel()
        self.effectsTreeView = EffectsTreeView(self.effects_model)
        self.effectsListView = EffectsListView(self.effects_model)
        self.effects_model.update_model()
        self.tabEffects.layout().insertWidget(-1, self.effectsTreeView)
        self.tabEffects.layout().insertWidget(-1, self.effectsListView)
        if s.get("effects_view") == "details":
            self.effectsView = self.effectsTreeView
            self.effectsListView.hide()
        else:
            self.effectsView = self.effectsListView
            self.effectsTreeView.hide()
        # Show our currently-enabled effects view
        self.effectsView.show()
        self.effectsView.setFocus()
        if self.effectsView == self.effectsTreeView:
            self.effectsTreeView.refresh_columns()

        # Setup emojis view
        self.emojis_model = EmojisModel()
        self.emojis_model.update_model()
        self.emojiListView = EmojisListView(self.emojis_model)
        self.tabEmojis.layout().addWidget(self.emojiListView)

    def _on_files_search(self):
        """Run the stock footage + music search for the current query."""
        if not hasattr(self, "stockSearchView"):
            return
        self._stock_search_timer.stop()  # Enter must not let the pending debounce re-send it
        text = self.filesFilter.text().strip()
        if len(text) >= 3:
            self.stockSearchView.run_search(text)
        else:
            self.stockSearchView.clear_stock()

    def _on_files_filter_changed(self, text):
        """Live local filtering is handled by FilesListView; here we debounce the
        stock search so it fires as the user types (not only on Enter)."""
        if not hasattr(self, "stockSearchView"):
            return
        if len(text.strip()) >= 3:
            self._stock_search_timer.start(700)
        else:
            self._stock_search_timer.stop()
            self.stockSearchView.clear_stock()
    def _init_generation_actions(self):
        _ = get_app()._tr
        self.actionGenerate = QAction(_("Generate with ComfyUI..."), self)
        self.actionGenerate.setObjectName("actionGenerate")
        sparkle_icon_path = os.path.join(info.PATH, "themes", "cosmic", "images", "tool-generate-sparkle.svg")
        self.actionGenerate.setIcon(QIcon(sparkle_icon_path))
        self.actionGenerate.setShortcut(QKeySequence("Ctrl+G"))
        self.actionGenerate.setShortcutContext(Qt.ApplicationShortcut)
        self.actionGenerate.triggered.connect(self.actionGenerate_trigger)

        self.actionCancelGenerationJob = QAction(_("Cancel Job"), self)
        self.actionCancelGenerationJob.setObjectName("actionCancelGenerationJob")
        self.actionCancelGenerationJob.triggered.connect(self.actionCancelGenerationJob_trigger)

    def _init_ai_tools_menu(self):
        """Top-level "AI Tools" menu for the optional local ComfyUI integration.

        Deliberately separate from Zenvi's assistant / plan docks (View > Docks):
        this menu only exposes ComfyUI generation templates and is rebuilt each
        time it opens, from the current Project Files selection.
        """
        _ = get_app()._tr
        self.menuAITools = QMenu(_("AI Tools"), self.menuBar())
        self.menuAITools.setObjectName("menuAITools")
        self.menuBar().insertMenu(self.menuHelp.menuAction(), self.menuAITools)
        # Built lazily: the Project Files model and ComfyUI status do not exist yet.
        self.menuAITools.aboutToShow.connect(self._populate_ai_tools_menu)

    def _populate_ai_tools_menu(self):
        from windows.views.ai_tools_menu import add_ai_tools_menu

        _ = get_app()._tr
        menu = self.menuAITools
        menu.clear()
        menu.addAction(self.actionGenerate)
        if getattr(self, "files_model", None) is not None:
            self.actionGenerate.setEnabled(self.can_open_generate_dialog())
        menu.addSeparator()

        service = getattr(self, "generation_service", None)
        if service is None or not service.is_comfy_configured():
            status_action = menu.addAction(_("ComfyUI is not configured (optional)"))
            status_action.setEnabled(False)
        elif not self.is_comfy_available(force=False):
            status_action = menu.addAction(_("ComfyUI server is not reachable"))
            status_action.setEnabled(False)
            retry_action = menu.addAction(_("Check ComfyUI Connection"))
            retry_action.triggered.connect(
                lambda checked=False: self.refresh_comfy_availability_async(timeout=2.0))
        else:
            # "Create with AI" (no source) and, for a single selected file, "Enhance with AI"
            add_ai_tools_menu(self, menu, source_file=None)
            selected = self.selected_files()
            if len(selected) == 1 and selected[0]:
                add_ai_tools_menu(self, menu, source_file=selected[0])

        menu.addSeparator()
        settings_action = menu.addAction(_("ComfyUI Settings..."))
        settings_action.triggered.connect(lambda checked=False: self.actionPreferences.trigger())

        # The engine bridge runtime (Node + zenvi CLI): its status is read by the dialog, off this thread.
        menu.addSeparator()
        engine_action = menu.addAction(_("Zenvi Engine Tools..."))
        engine_action.triggered.connect(lambda checked=False: self.show_engine_runtime_dialog())

    def show_engine_runtime_dialog(self):
        from windows.engine_runtime_dialog import show_engine_runtime_dialog
        show_engine_runtime_dialog(self)

    def _init_ui_trace_recorder(self):
        """Enable env-configured UI trace recording for automated test capture."""
        try:
            from classes.ui_trace_recorder import UiTraceRecorder
            recorder = UiTraceRecorder(self)
            if recorder.enabled:
                self.ui_trace_recorder = recorder
        except Exception:
            log.error("Failed to initialize UI trace recorder", exc_info=1)

    def _init_proxy_actions(self):
        """Create the Optimize Preview actions and the Preview > Optimize menu."""
        _ = get_app()._tr
        self.actionOptimizedPreviewCreate = QAction(_("Optimize Video"), self)
        self.actionOptimizedPreviewCreate.setObjectName("actionOptimizedPreviewCreate")
        self.actionOptimizedPreviewCreate.triggered.connect(self.actionOptimizedPreviewCreate_trigger)

        self.actionOptimizedPreviewUseExisting = QAction(_("Link to Existing..."), self)
        self.actionOptimizedPreviewUseExisting.setObjectName("actionOptimizedPreviewUseExisting")
        self.actionOptimizedPreviewUseExisting.triggered.connect(self.actionOptimizedPreviewUseExisting_trigger)

        self.actionOptimizedPreviewRemove = QAction(_("Unlink"), self)
        self.actionOptimizedPreviewRemove.setObjectName("actionOptimizedPreviewRemove")
        self.actionOptimizedPreviewRemove.triggered.connect(self.actionOptimizedPreviewRemove_trigger)

        self.actionOptimizedPreviewCancel = QAction(_("Cancel"), self)
        self.actionOptimizedPreviewCancel.setObjectName("actionOptimizedPreviewCancel")
        self.actionOptimizedPreviewCancel.triggered.connect(self.actionOptimizedPreviewCancel_trigger)

        self.actionOptimizedPreviewDeleteAndUnlink = QAction(_("Delete && Unlink"), self)
        self.actionOptimizedPreviewDeleteAndUnlink.setObjectName("actionOptimizedPreviewDeleteAndUnlink")
        self.actionOptimizedPreviewDeleteAndUnlink.triggered.connect(self.actionOptimizedPreviewDeleteAndUnlink_trigger)

        preview_menu = getattr(self, "menuPreview", None)
        if preview_menu is None:
            preview_menu = QMenu(_("Preview"), self)
            preview_menu.setObjectName("menuPreview")
            if hasattr(self, "menuHelp") and self.menuHelp:
                self.menubar.insertMenu(self.menuHelp.menuAction(), preview_menu)
            else:
                self.menubar.addMenu(preview_menu)
            self.menuPreview = preview_menu

        self.optimizedPreviewMenu = preview_menu.addMenu(_("Optimize"))
        self.optimizedPreviewMenu.setIcon(optimized_preview_icon("ready"))
        self.optimizedPreviewMenu.aboutToShow.connect(self._refresh_optimized_preview_action_states)
        if getattr(self, "menuClear", None):
            self.menuClear.aboutToShow.connect(self._refresh_clear_menu_action_states)

    def actionInsertKeyframe(self):
        log.debug("actionInsertKeyframe")
        if self.selected_clips or self.selected_transitions:
            self.InsertKeyframe.emit()

    def seekPreviousFrame(self):
        """Handle previous-frame keypress"""
        # Ignore certain focused widgets
        get_app().window.SeekPreviousFrame.emit()

    def seekNextFrame(self):
        """Handle next-frame keypress"""
        get_app().window.SeekNextFrame.emit()

    def playToggle(self):
        """Handle play-pause-toggle keypress"""
        get_app().window.PlayPauseToggleSignal.emit()

    def deleteItem(self):
        """Remove the current selected clip / transition or file from the project."""
        # Set transaction id
        tid = str(uuid.uuid4())
        get_app().updates.transaction_id = tid
        try:
            # If the filesView has focus, remove the item from the project
            if self.filesView.hasFocus():
                self.actionRemove_from_Project_trigger()
            else:
                # Prioritize deleting selected keyframes before deleting clips.
                keyframes_deleted = False
                timeline_widget = getattr(self, "timeline", None)
                if timeline_widget and hasattr(timeline_widget, "delete_selected_keyframes"):
                    try:
                        keyframes_deleted = bool(timeline_widget.delete_selected_keyframes())
                    except Exception:
                        keyframes_deleted = False
                if keyframes_deleted:
                    self.refreshFrameSignal.emit()
                    return
                # Otherwise, proceed with the normal timeline delete behavior
                self.actionRemoveClip_trigger(refresh=False)
                self.actionRemoveTransition_trigger(refresh=False)
                self.refreshFrameSignal.emit()
        finally:
            get_app().updates.transaction_id = None

    def slice_clips(self, slice_type, selected_only=False, ripple=False):
        """Helper function for slicing clips and transitions at the playhead position."""
        # Get framerate and calculate the playhead position
        fps = get_app().project.get("fps")
        fps_float = float(fps["num"]) / float(fps["den"])
        playhead_position = float(self.preview_thread.current_frame - 1) / fps_float

        # Get intersecting clips and transitions at the playhead position
        intersecting_clips = Clip.filter(intersect=playhead_position)
        intersecting_trans = Transition.filter(intersect=playhead_position)

        if intersecting_clips or intersecting_trans:
            if selected_only:
                # Filter clips and transitions by selected ones
                clip_ids = [c.id for c in intersecting_clips if c.id in self.selected_clips]
                trans_ids = [t.id for t in intersecting_trans if t.id in self.selected_transitions]
            else:
                # Get all intersecting clip and transition IDs
                clip_ids = [c.id for c in intersecting_clips]
                trans_ids = [t.id for t in intersecting_trans]

            # Trigger the slice action with the appropriate slice type
            self.timeline.Slice_Triggered(slice_type, clip_ids, trans_ids, playhead_position, ripple)

    def sliceAllKeepBothSides(self):
        """Handler for slicing all clips and keeping both sides at the playhead position."""
        self.slice_clips(MenuSlice.KEEP_BOTH)

    def sliceAllKeepLeftSide(self):
        """Handler for slicing all clips and keeping the left side at the playhead position."""
        self.slice_clips(MenuSlice.KEEP_LEFT)

    def sliceAllKeepRightSide(self):
        """Handler for slicing all clips and keeping the right side at the playhead position."""
        self.slice_clips(MenuSlice.KEEP_RIGHT)

    def sliceSelectedKeepBothSides(self):
        """Handler for slicing selected clips and keeping both sides at the playhead position."""
        self.slice_clips(MenuSlice.KEEP_BOTH, selected_only=True)

    def sliceSelectedKeepLeftSide(self):
        """Handler for slicing selected clips and keeping the left side at the playhead position."""
        self.slice_clips(MenuSlice.KEEP_LEFT, selected_only=True)

    def sliceSelectedKeepRightSide(self):
        """Handler for slicing selected clips and keeping the right side at the playhead position."""
        self.slice_clips(MenuSlice.KEEP_RIGHT, selected_only=True)

    def _dispatch_chat_edit_action(self, name: str) -> bool:
        """If the assistant chat owns focus, send Copy/Cut/Paste/SelectAll there."""
        from windows.chat_web_view import dispatch_chat_edit_action

        chat = getattr(self, "dockAIChat", None)
        view = getattr(chat, "_chat_view", None) if chat is not None else None
        under_mouse = bool(view is not None and view.underMouse())
        timeline_has_selection = bool(getattr(self, "selected_clips", None) or getattr(self, "selected_transitions", None))
        return dispatch_chat_edit_action(
            chat, name, QApplication.focusWidget(), under_mouse, timeline_has_selection
        )

    def selectAll(self):
        """Select all clips and transitions"""
        if self._dispatch_chat_edit_action("selectAll"):
            return
        # Check if filesView has focus
        if self.filesView.hasFocus():
            # Select all files
            self.filesView.selectAll()
        else:
            # Select all clips / transitions
            self.timeline.SelectAll()

    def selectNone(self):
        """Clear all selections for clips and transitions"""
        self.timeline.ClearAllSelections()

    def copyAll(self):
        """Handle Copy QShortcut (selected clips / transitions)"""
        if self._dispatch_chat_edit_action("copy"):
            return
        self.timeline.Copy_Triggered(MenuCopy.ALL, self.selected_clips, self.selected_transitions, [])

    def cutAll(self):
        """Copy and remove the currently selected clip/transition"""
        if self._dispatch_chat_edit_action("cut"):
            return
        # Not copyAll(): it would hand a highlighted chat transcript the Copy and
        # leave the clips deleted without ever reaching the clipboard.
        self.timeline.Copy_Triggered(MenuCopy.ALL, self.selected_clips, self.selected_transitions, [])
        self.deleteItem()

    def pasteAll(self):
        """Handle Paste QShortcut (at timeline position, same track as original clip)"""
        from windows.chat_web_view import (
            chat_owns_clipboard_keys,
            try_attach_clipboard_media,
        )

        chat = getattr(self, "dockAIChat", None)
        view = getattr(chat, "_chat_view", None) if chat is not None else None
        under_mouse = bool(view is not None and view.underMouse())
        if chat_owns_clipboard_keys(chat, QApplication.focusWidget(), under_mouse):
            if try_attach_clipboard_media(chat):
                return
            # Text-only (or no usable media): paste into the chat textarea.
            if self._dispatch_chat_edit_action("paste"):
                return
            return

        clipboard = get_app().clipboard()
        mime_data = clipboard.mimeData() if clipboard else None
        copied_object = ClipboardManager.from_mime(mime_data) if mime_data else None

        if mime_data and not mime_data.hasFormat("application/x-zenvi-generic"):
            if self.import_files_from_clipboard(mime_data):
                return

        paste_clip_ids = self.selected_clips
        paste_tran_ids = self.selected_transitions
        if isinstance(copied_object, (Clip, Transition)):
            paste_clip_ids = []
            paste_tran_ids = []
        elif isinstance(copied_object, list) and copied_object and all(
            isinstance(obj, (Clip, Transition)) for obj in copied_object
        ):
            paste_clip_ids = []
            paste_tran_ids = []

        self.timeline.context_menu_cursor_position = None
        self.timeline.Paste_Triggered(MenuCopy.PASTE, paste_clip_ids, paste_tran_ids)

    def clipboard_contains_media(self, mime_data=None):
        """Check if clipboard contains media files or supported media data."""
        clipboard = None
        if mime_data is None:
            clipboard = get_app().clipboard()
            if not clipboard:
                return False
            mime_data = clipboard.mimeData()

        if not mime_data:
            return False

        urls, has_binary = self._collect_clipboard_media_urls(mime_data, create_files=False)
        return bool(urls or has_binary)

    def _collect_clipboard_media_urls(self, mime_data, create_files):
        """Return a list of QUrls for media items contained in the clipboard."""
        urls = []
        seen_paths = set()

        if mime_data.hasUrls():
            for url in mime_data.urls():
                if url.isLocalFile():
                    path = url.toLocalFile()
                    if path and os.path.exists(path) and path not in seen_paths:
                        urls.append(url)
                        seen_paths.add(path)

        if mime_data.hasText():
            text = mime_data.text()
            if text:
                for part in re.split(r'[\r\n]+', text):
                    part = part.strip()
                    if not part:
                        continue

                    url = None
                    if part.startswith("file://"):
                        temp_url = QUrl(part)
                        if temp_url.isLocalFile():
                            url = temp_url
                    elif os.path.exists(part):
                        url = QUrl.fromLocalFile(part)

                    if url:
                        path = url.toLocalFile()
                        if path and os.path.exists(path) and path not in seen_paths:
                            urls.append(url)
                            seen_paths.add(path)

        if urls:
            return urls, False

        has_binary = False

        for fmt in mime_data.formats():
            fmt_str = str(fmt)
            lower_fmt = fmt_str.lower()
            # image/*, video/*, audio/*, plus Qt's Windows clipboard image carrier
            if lower_fmt.startswith(("image/", "video/", "audio/")) or lower_fmt in (
                "application/x-qt-image",
                "application/x-qt-windows-mime;value=\"png\"",
            ):
                data = mime_data.data(fmt_str)
                if data and not data.isEmpty():
                    has_binary = True
                    if create_files:
                        ext = self._extension_for_mime(lower_fmt)
                        if lower_fmt.startswith("application/x-qt"):
                            ext = "png"
                        path = self._write_clipboard_bytes(bytes(data), ext)
                        if path:
                            url = QUrl.fromLocalFile(path)
                            urls.append(url)
                            seen_paths.add(path)
                            break
                    else:
                        break

        clipboard = get_app().clipboard()
        if not urls and create_files and mime_data.hasImage():
            image = clipboard.image() if clipboard else None
            if (image is None or image.isNull()) and hasattr(mime_data, "imageData"):
                try:
                    image = mime_data.imageData()
                except Exception:
                    image = None
            if image and not image.isNull():
                path = self._write_clipboard_image(image)
                if path:
                    urls.append(QUrl.fromLocalFile(path))
                    has_binary = True
        elif not has_binary and mime_data.hasImage():
            image = clipboard.image() if clipboard else None
            if (image is None or image.isNull()) and hasattr(mime_data, "imageData"):
                try:
                    image = mime_data.imageData()
                except Exception:
                    image = None
            has_binary = bool(image and not image.isNull())

        return urls, has_binary

    def _extension_for_mime(self, mime_type):
        """Return an appropriate file extension for a mime-type."""
        subtype = mime_type.split('/')[-1]
        subtype = subtype.split(';')[0]
        subtype = subtype.split('+')[0]
        mapping = {
            "jpeg": "jpg",
            "x-icon": "ico",
            "x-matroska": "mkv",
            "quicktime": "mov",
            "x-msvideo": "avi",
            "x-wav": "wav",
        }
        return mapping.get(subtype, subtype or "bin")

    def _write_clipboard_bytes(self, data_bytes, extension):
        """Persist clipboard bytes to a file and return its path."""
        if not data_bytes:
            return None

        dest_dir = info.CLIPBOARD_PATH
        os.makedirs(dest_dir, exist_ok=True)

        filename = "clipboard-{}-{}.{}".format(
            datetime.now().strftime("%Y%m%d-%H%M%S"),
            uuid.uuid4().hex[:6],
            extension or "bin",
        )
        filepath = os.path.join(dest_dir, filename)

        try:
            with open(filepath, "wb") as handle:
                handle.write(data_bytes)
        except OSError:
            log.warning("Failed to write clipboard media to %s", filepath, exc_info=1)
            return None

        return filepath

    def _write_clipboard_image(self, image):
        """Persist a clipboard image to disk and return the new path."""
        dest_dir = info.CLIPBOARD_PATH
        os.makedirs(dest_dir, exist_ok=True)

        filename = "clipboard-{}-{}.png".format(
            datetime.now().strftime("%Y%m%d-%H%M%S"),
            uuid.uuid4().hex[:6],
        )
        filepath = os.path.join(dest_dir, filename)

        if image.save(filepath):
            return filepath

        log.warning("Failed to save clipboard image to %s", filepath)
        return None

    def import_files_from_clipboard(self, mime_data=None):
        """Import any media files or data currently stored on the clipboard."""
        clipboard = None
        if mime_data is None:
            clipboard = get_app().clipboard()
            if not clipboard:
                return False
            mime_data = clipboard.mimeData()

        if not mime_data:
            return False

        urls, _ = self._collect_clipboard_media_urls(mime_data, create_files=True)
        if not urls:
            return False

        try:
            get_app().setOverrideCursor(QCursor(Qt.WaitCursor))
            self.files_model.process_urls(urls)
        finally:
            get_app().restoreOverrideCursor()

        return True

    def nudgeLeft(self):
        """Nudge the selected clips to the left"""
        self.timeline.Nudge_Triggered(-1, self.selected_clips, self.selected_transitions)

    def nudgeLeftBig(self):
        """Nudge the selected clip/transition to the left (5 pixels)"""
        self.timeline.Nudge_Triggered(-5, self.selected_clips, self.selected_transitions)

    def nudgeRight(self):
        """Nudge the selected clips to the right"""
        self.timeline.Nudge_Triggered(1, self.selected_clips, self.selected_transitions)

    def nudgeRightBig(self):
        """Nudge the selected clip/transition to the right (5 pixels)"""
        self.timeline.Nudge_Triggered(5, self.selected_clips, self.selected_transitions)

    def eventFilter(self, obj, event):
        """Filter out specific QActions/QShortcuts when certain docks have focus."""

        if (isinstance(obj, QTabBar)
                and event.type() == QEvent.MouseButtonRelease
                and event.button() == Qt.MiddleButton):
            if self._close_dock_tab_from_middle_click(obj, event):
                return True

        # List of QAction names to ignore when non-timeline dock widgets have focus
        ignored_actions = [
            "seekPreviousFrame",
            "seekNextFrame",
            "playToggle",
            "actionRewind",
            "actionFastForward",
            "actionRazorTool",
            "actionAddMarker",
            "actionSnappingTool",
            "actionTimingTool",
            "actionJumpStart",
            "actionJumpEnd",
            "actionRippleSliceKeepLeft",
            "actionRippleSliceKeepRight"
        ]

        # Check if event type is a shortcut override (keyboard shortcut triggered)
        if event.type() == QEvent.ShortcutOverride:
            focused_widget = self.focusWidget()
            if self._blocks_timeline_shortcuts(focused_widget):
                for action_name in ignored_actions:
                    try:
                        sequences = get_app().window.getShortcutByName(action_name)
                        for sequence in sequences:
                            if (sequence == QKeySequence(event.modifiers() | event.key())):
                                event.accept()
                                return True
                    except KeyError:
                        pass

                return super(MainWindow, self).eventFilter(obj, event)

            # If any of these dock widgets have focus, we want to block specific actions
            if self.emojiListView.hasFocus() or self.filesView.hasFocus() or \
                self.transitionsView.hasFocus() or self.effectsView.hasFocus():

                # Check for each QAction name in the ignored_actions list
                for action_name in ignored_actions:
                    try:
                        # Get the shortcut key sequence
                        sequences = get_app().window.getShortcutByName(action_name)
                        for sequence in sequences:
                            if hasattr(event, "keyCombination"):
                                event_sequence = QKeySequence(event.keyCombination())
                            else:
                                event_sequence = QKeySequence(event.modifiers() | event.key())
                            if sequence == event_sequence:
                                event.accept()
                                return True

                    except KeyError:
                        pass

            # Special handling for propertyTableView with playToggle shortcut
            # Let SPACE propagate to the property table for dropdown/edit activation
            elif self.propertyTableView.hasFocus() and event.key() == get_app().window.getShortcutByName("playToggle"):
                return False

        # Allow all other events to propagate normally
        return super(MainWindow, self).eventFilter(obj, event)

    def _close_dock_tab_from_middle_click(self, tab_bar, event):
        """Close a dock when its tabified dock tab is middle-clicked."""
        tab_index = tab_bar.tabAt(event.pos())
        if tab_index < 0:
            return False

        tabified_docks = [
            dock
            for dock in self.getDocks()
            if dock.isVisible() and self.tabifiedDockWidgets(dock)
        ]
        if not tabified_docks:
            return False

        tab_title = tab_bar.tabText(tab_index)
        tab_titles = {tab_bar.tabText(index) for index in range(tab_bar.count())}
        dock_titles = {dock.windowTitle() for dock in tabified_docks}
        if len(tab_titles & dock_titles) < 2:
            return False

        for dock in tabified_docks:
            if (dock.windowTitle() == tab_title
                    and dock.objectName() != "dockTutorial"
                    and dock.features() & QDockWidget.DockWidgetClosable):
                dock.close()
                event.accept()
                return True
        return False

    def _blocks_timeline_shortcuts(self, widget):
        """Return True when focus should block timeline shortcuts like seek/play."""
        if widget is None:
            return False

        if hasattr(self, "propertyTableView") and self.propertyTableView:
            if widget is self.propertyTableView or self.propertyTableView.isAncestorOf(widget):
                return False

        if isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox)):
            return True

        if isinstance(widget, (QAbstractButton, QTabBar)):
            return True

        menubar = self.menuBar()
        if menubar and (widget is menubar or menubar.isAncestorOf(widget)):
            return True

        toolbars = [
            getattr(self, "toolBar", None),
            getattr(self, "timelineToolbar", None),
            getattr(self, "videoToolbar", None),
            getattr(self, "filesToolbar", None),
            getattr(self, "transitionsToolbar", None),
            getattr(self, "effectsToolbar", None),
            getattr(self, "emojisToolbar", None),
        ]
        for toolbar in toolbars:
            if toolbar and toolbar.isAncestorOf(widget):
                return True

        return False

    def ignore_updates_callback(self, ignore, show_wait=True):
        """Ignore updates callback - used to stop updating this widget during batch updates"""
        if ignore and not self.ignore_updates:
            if show_wait:
                self._acquire_wait_cursor()
            openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = False
            get_app().processEvents()
        elif not ignore and self.ignore_updates:
            if show_wait:
                self._release_wait_cursor()
            openshot.Settings.Instance().ENABLE_PLAYBACK_CACHING = True

        if not ignore:
            if getattr(self, "_trim_refresh_pending", False):
                self.ignore_updates = ignore
                return
            self.refreshFrameSignal.emit()
            self.propertyTableView.select_frame(self.preview_thread.player.Position())

        # Keep track of ignore / not ignore
        self.ignore_updates = ignore

    def _acquire_wait_cursor(self):
        """Push a wait cursor request on the GUI thread."""
        app = get_app()
        app.setOverrideCursor(QCursor(Qt.WaitCursor))
        self._wait_cursor_requests += 1

    def _release_wait_cursor(self):
        """Release a wait cursor request on the GUI thread."""
        app = get_app()
        if self._wait_cursor_requests:
            if app.overrideCursor():
                app.restoreOverrideCursor()
            self._wait_cursor_requests -= 1
            return
        if app.overrideCursor():
            app.restoreOverrideCursor()

    def handle_wait_cursor_signal(self, enabled):
        """Handle cross-thread wait cursor requests safely on the GUI thread."""
        if enabled:
            self._acquire_wait_cursor()
        else:
            self._release_wait_cursor()

    def style_dock_widgets(self, theme_changed=False):
        """Apply the title bar each dock widget should have for its current state.

        Docked panels follow the theme. Floating panels get a Qt-drawn title bar
        on Windows/Linux, so they can be dragged (or double-clicked) back into
        the main window — see classes/docking.py.
        """
        theme = None
        if get_app().theme_manager:
            theme = get_app().theme_manager.get_current_theme()
        is_cosmic = bool(theme and theme.name in ThemeName.cosmic_names())

        if theme_changed:
            # A theme switch invalidates every cached title-bar kind, so each
            # dock gets rebuilt (upstream #6016 behaviour, via classes/docking.py)
            for dw in self.getDocks():
                dw.setProperty("zenvi_titlebar_kind", None)

        self.apply_dock_titlebars(is_cosmic)

        # Set tab drawBase property
        self.set_tab_drawbase()

    def _schedule_dock_style_update(self, *_args, theme_changed=False, delay=150):
        """Defer dock titlebar restyling until dock/layout churn has settled."""
        if not hasattr(self, "_dock_style_timer"):
            self._dock_style_timer = QTimer(self)
            self._dock_style_timer.setSingleShot(True)
            self._dock_style_timer.timeout.connect(self._apply_scheduled_dock_style_update)
            self._dock_style_theme_changed = False
        if theme_changed:
            self._dock_style_theme_changed = True
        self._dock_style_timer.start(delay)

    def _apply_scheduled_dock_style_update(self):
        if QApplication.mouseButtons() & Qt.LeftButton:
            self._dock_style_timer.start(50)
            return
        theme_changed = bool(getattr(self, "_dock_style_theme_changed", False))
        self._dock_style_theme_changed = False
        self.style_dock_widgets(theme_changed=theme_changed)

    def _schedule_tab_order_update(self):
        if not hasattr(self, "_tab_order_timer"):
            self._tab_order_timer = QTimer(self)
            self._tab_order_timer.setSingleShot(True)
            self._tab_order_timer.timeout.connect(self._apply_tab_order_and_connect_dock_tabs)
        self._tab_order_timer.start(50)

    def _apply_tab_order_and_connect_dock_tabs(self):
        """Apply tab order and connect dock tab bar signals."""
        tabstops.apply_auto_tab_order(self, include_hidden=True, include_disabled=True)
        self._connect_dock_tab_bar_signals()

    def _connect_dock_tab_bar_signals(self):
        """Connect currentChanged signals on dock tab bars to update tab order."""
        if not hasattr(self, "_connected_dock_tab_bars"):
            self._connected_dock_tab_bars = set()

        dock_titles = {dock.windowTitle() for dock in self.getDocks()}

        for tab_bar in self.findChildren(QTabBar):
            if tab_bar in self._connected_dock_tab_bars:
                continue
            if tab_bar.count() == 0:
                continue
            # Check if this tab bar contains dock titles
            tabs = tabstops.tab_titles(tab_bar)
            if any(title in dock_titles for title in tabs):
                tab_bar.currentChanged.connect(self._schedule_tab_order_update)
                self._connected_dock_tab_bars.add(tab_bar)

    def _mark_dock_interaction_active(self, *_args):
        """Suppress expensive preview/cache churn while docks are being rearranged."""
        self._dock_interaction_active = True
        if not hasattr(self, "_dock_interaction_timer"):
            self._dock_interaction_timer = QTimer(self)
            self._dock_interaction_timer.setSingleShot(True)
            self._dock_interaction_timer.timeout.connect(self._finish_dock_interaction)
        self._dock_interaction_timer.start(250)

    def _finish_dock_interaction(self):
        self._dock_interaction_active = False
        self._finish_pending_preview_resize()

    def _finish_pending_preview_resize(self):
        """Apply a preview resize deferred until the main window is initialized."""
        if getattr(self, "shutting_down", False):
            self._pending_preview_size = None
            return
        if not getattr(self, "initialized", False):
            QTimer.singleShot(50, self._finish_pending_preview_resize)
            return
        pending_size = getattr(self, "_pending_preview_size", None)
        self._pending_preview_size = None
        if pending_size is not None:
            self.MaxSizeChanged.emit(pending_size)

    def set_tab_drawbase(self):
        """Set the drawBase property on all QTabBar objects. This draws a line
        under the tabs, and is not required on all themes."""
        # Get theme tab property
        if get_app().theme_manager:
            theme = get_app().theme_manager.get_current_theme()
            if not theme:
                log.warning("No theme loaded yet. Skip setting TabBar drawBase property.")
                return
            # Each theme can optionally include this property
            draw_base = theme.get_int("QTabBar", "qproperty-drawBase")

            # Loop through all QTabBar objects
            tab_bars = self.findChildren(QTabBar)
            for tab_bar in tab_bars:
                if not tab_bar.property("_openshot_middle_click_filter"):
                    tab_bar.installEventFilter(self)
                    tab_bar.setProperty("_openshot_middle_click_filter", True)
                if draw_base is None:
                    tab_bar.setProperty("drawBase", True)
                else:
                    tab_bar.setProperty("drawBase", draw_base)

    def __init__(self, *args):

        # Create main window base class
        super().__init__(*args)
        self.initialized = False
        self.shutting_down = False
        self._restart_for_update = False
        self.lock = threading.Lock()
        self.installEventFilter(self)
        self._project_loading = False
        self._pending_project_open_refresh = False
        self._pending_preview_size = None
        self.ui_trace_recorder = None
        self.last_auto_save_data_version = -1

        # set window on app for reference during initialization of children
        app = get_app()
        app.window = self
        _ = app._tr

        # Initialize a few things needed to exist
        self.http_server_thread = None
        self.preview_thread = None
        self.timeline_sync = None

        # Last dock area of each dock widget (by objectName), so a floating
        # panel can be docked back where it came from
        self.last_dock_areas = {}

        # Load user settings for window
        s = app.get_settings()
        self.recent_menu = None
        self.restore_menu = None

        # Track metrics
        track_metric_session()  # start session

        # Set unique install id (if blank)
        self._is_first_launch = not s.get("unique_install_id")
        if self._is_first_launch:
            # This is assumed to be the 1st launch
            s.set("unique_install_id", str(uuid4()))

            # Track 1st launch metric
            track_metric_screen("initial-launch-screen")

            # Track 1st main screen
            track_metric_screen("main-screen")

            # Opt-out of metrics tracking on 1st launch (and prompt user)
            track_metric_screen("metrics-opt-out")
            s.set("send_metrics", False)
        else:
            # Only track main screen
            track_metric_screen("main-screen")

        # Set unique id for Sentry
        sentry.set_user({"id": s.get("unique_install_id")})

        # Create blank tutorial manager
        self.tutorial_manager = None

        # Load UI from designer
        self.selected_items = []
        ui_util.load_ui(self, self.ui_path)

        # Init UI
        ui_util.init_ui(self)

        # main-window.ui still references legacy :/openshot.svg; apply file-based Zenvi icon.
        info.apply_application_icon(self)

        # Hide the Help menu from the menu bar
        if hasattr(self, "menuHelp"):
            self.menuHelp.menuAction().setVisible(False)

        # Update Sign Out label with user email
        if hasattr(self, "actionSignOut"):
            try:
                from classes.auth_manager import AuthManager
                email = AuthManager.instance().get_user_email()
                if email:
                    self.actionSignOut.setText(f"Sign Out ({email})")
            except Exception:
                pass

        # Create dock toolbars, set initial state of items, etc
        self.setup_toolbars()
        self.proxy_service = ProxyService(self)
        self._init_proxy_actions()
        self.generation_service = GenerationService(self)
        self.generation_queue = GenerationQueueManager(self)
        self.generation_queue.job_finished.connect(self._on_generation_job_finished)
        self._init_generation_actions()
        self._init_ai_tools_menu()
        # File → Zenvi Cloud: push, open in the web editor, open a cloud project.
        from windows.cloud_sync_ui import install_cloud_menu
        self.cloud_sync = install_cloud_menu(self)
        # Handoffs (After Effects, Premiere, Remotion, HyperFrames): Export / Import Project
        # entries, File > Send To, and the linked-clips status bar (classes/handoff).
        from windows.handoff_menus import install_handoff_menus
        install_handoff_menus(self)
        self.refresh_comfy_availability_async()

        # Add window as watcher to receive undo/redo status updates
        app.updates.add_watcher(self)

        # Update status pill — created before the theme is applied, since the
        # Cosmic theme places this exact instance on its toolbar
        self.update_status_button = UpdateStatusButton(self)
        self._update_panel = None

        # Toolbar agent picker. Built before the themes populate the toolbar;
        # it reads through self.dockAIChat, which does not exist yet, and
        # renders a sensible default until the chat dock shows up.
        self.agent_selector_button = AgentSelectorButton(self)
        # Popup the button opens. Cached and parented to the window, not the
        # button: set_toolbar_buttons() calls toolbar.clear() on every theme
        # change, which releases and reparents the button widget.
        self._agent_panel = None

        self.FoundVersionSignal.connect(self.foundCurrentVersion)
        self.UpdateReadySignal.connect(self.updateDownloaded)
        self.UpdateProgressSignal.connect(self.updateDownloadProgress)
        self.UpdateFailedSignal.connect(self.updateFailed)

        # Background auto-updater (stable version + optional download).
        # Only for packaged/frozen builds — a dev running from source has no
        # install directory to update into, and staging a real release build
        # in the background just gets swapped in on the next source launch.
        self._auto_updater = None
        if getattr(sys, "frozen", False) and not headless.is_active():
            self._auto_updater = AutoUpdater()
            self._auto_updater.start()

        # Initialize and start the thumbnail HTTP server
        try:
            self.http_server_thread = httpThumbnailServerThread()
            self.http_server_thread.start()

        except httpThumbnailException as ex:
            # Show error message to user
            msg = QMessageBox()
            msg.setWindowTitle(_("Error starting local HTTP server"))
            error_title = _("Failed multiple attempts to start server:")
            msg.setText(f"{error_title}\n\n{ex}")
            msg.exec_()

            # Quit event loop, and stop initializing main window
            log.info(f"Quiting Zenvi due to failed local HTTP thumbnail server: {ex}")
            get_app().mode = "quit"
            return

        # Connect signals
        self.RecoverBackup.connect(self.recover_backup)
        self.SeekPreviousFrame.connect(self.handleSeekPreviousFrame)
        self.SeekNextFrame.connect(self.handleSeekNextFrame)
        self.PlayPauseToggleSignal.connect(self.handlePlayPauseToggleSignal)

        # Create the timeline sync object (used for previewing timeline)
        self.timeline_sync = TimelineSync(self)

        # Setup timeline
        self.timeline = TimelineView(self)
        self.frameWeb.layout().addWidget(self.timeline)

        # Configure the side docks to full-height
        self.setCorner(Qt.TopLeftCorner, Qt.LeftDockWidgetArea)
        self.setCorner(Qt.BottomLeftCorner, Qt.LeftDockWidgetArea)
        self.setCorner(Qt.TopRightCorner, Qt.RightDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.RightDockWidgetArea)

        self.initModels()

        # Setup AI Chat Dialog (must be before addViewDocksMenu)
        from windows.ai_chat_ui import AIChatWindow
        self.dockAIChat = AIChatWindow(self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockAIChat)
        self.agent_selector_button.sync_from_chat()

        # Start the in-app MCP server now (instead of waiting for the first
        # Zenvi-driven CLI request) so an external `claude`/`codex` session run
        # in a terminal can connect as soon as the app is up.
        # Deferred to the first event-loop pass rather than started inline: an
        # unattended harness treats "MCP answers" as "the editor is usable", so
        # the server must not come up while this constructor still owns the main
        # thread — every mutating tool would time out with the port wide open.
        def _start_mcp_server():
            try:
                from classes.agent_mcp_server import get_mcp_server
                srv = get_mcp_server().start()
            except Exception as e:
                log.warning("Failed to start in-app MCP server: %s", e)
                return

            # Palmier-style: once the editor is up, Claude Code should already
            # see Zenvi MCP tools (get_transcript_tool, etc.) without a manual
            # Connect click. Skip when the CLI is missing or already matching.
            def _ensure_claude():
                try:
                    from windows.agent_runners import ensure_claude_registered
                    ok, message, changed = ensure_claude_registered(srv.port, srv.token)
                    if changed and ok:
                        log.info("Auto-registered Claude Code MCP: %s", message)
                    elif not ok and "not found" not in (message or "").lower():
                        log.debug("Claude MCP auto-register: %s", message)
                except Exception:
                    log.debug("Claude MCP auto-register failed", exc_info=True)

            threading.Thread(
                target=_ensure_claude, daemon=True, name="claude-mcp-auto",
            ).start()

        QTimer.singleShot(0, _start_mcp_server)

        # Re-bind chat sessions whenever the active project changes.
        try:
            self.projectChanged.connect(self.dockAIChat.reload_for_project)
        except Exception as e:
            log.warning("Failed to wire projectChanged → AI chat dock: %s", e)

        # Setup AI Media Panel (must be before addViewDocksMenu)
        from windows.ai_media_panel import AIMediaPanel
        self.dockAIMedia = AIMediaPanel(self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockAIMedia)
        self.dockAIMedia.setVisible(False)  # Hidden by default

        # Plan dock (Cursor-style edit plan with todos)
        try:
            from windows.plan_dock_ui import PlanDock
            self.dockPlan = PlanDock(self)
            self.addDockWidget(Qt.RightDockWidgetArea, self.dockPlan)
            self.dockPlan.setVisible(False)
            self.dockPlan.execute_requested.connect(self._on_plan_execute_requested)
            self.dockPlan.edit_plan_requested.connect(self._on_plan_edit_requested)
        except Exception as e:
            log.error(f"Failed to initialize Plan dock: {e}", exc_info=True)

        # Pexels stock-video search dock
        try:
            from windows.pexels_dock import PexelsDock
            self.dockPexels = PexelsDock(self)
            self.addDockWidget(Qt.LeftDockWidgetArea, self.dockPexels)
            self.tabifyDockWidget(self.dockFiles, self.dockPexels)
            self.dockPexels.setVisible(False)  # Hidden by default; accessible via View > Docks
        except Exception as e:
            log.error(f"Failed to initialize Pexels Dock: {e}", exc_info=True)

        # Freesound stock-music/SFX search dock
        try:
            from windows.freesound_dock import FreesoundDock
            self.dockFreesound = FreesoundDock(self)
            self.addDockWidget(Qt.LeftDockWidgetArea, self.dockFreesound)
            self.tabifyDockWidget(self.dockFiles, self.dockFreesound)
            self.dockFreesound.setVisible(False)  # Hidden by default; accessible via View > Docks
        except Exception as e:
            log.error(f"Failed to initialize Freesound Dock: {e}", exc_info=True)

        # Create individual scope docks (before addViewDocksMenu so they appear in Docks menu)
        self.waveform_content = WaveformDockContent()
        self.waveform_content.scopeRegionToggled.connect(self._on_scope_region_toggled)
        self.waveform_content.renderSettingsChanged.connect(self._request_scope_refresh)
        self.dockLumaWaveform = QDockWidget(_("Luma Waveform"), self)
        self.dockLumaWaveform.setObjectName("dockLumaWaveform")
        self.dockLumaWaveform.setProperty("_skip_auto_tab_order", True)
        self.dockLumaWaveform.setFocusPolicy(Qt.NoFocus)
        self.dockLumaWaveform.setWidget(self.waveform_content)
        self.dockLumaWaveform.hide()
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockLumaWaveform)

        self.histogram_content = HistogramDockContent()
        self.histogram_content.scopeRegionToggled.connect(self._on_scope_region_toggled)
        self.dockHistogram = QDockWidget(_("Histogram"), self)
        self.dockHistogram.setObjectName("dockHistogram")
        self.dockHistogram.setProperty("_skip_auto_tab_order", True)
        self.dockHistogram.setFocusPolicy(Qt.NoFocus)
        self.dockHistogram.setWidget(self.histogram_content)
        self.dockHistogram.hide()
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockHistogram)

        self.vectorscope_content = VectorscopeDockContent()
        self.vectorscope_content.scopeRegionToggled.connect(self._on_scope_region_toggled)
        self.vectorscope_content.renderSettingsChanged.connect(self._request_scope_refresh)
        self.dockVectorscope = QDockWidget(_("Vectorscope"), self)
        self.dockVectorscope.setObjectName("dockVectorscope")
        self.dockVectorscope.setProperty("_skip_auto_tab_order", True)
        self.dockVectorscope.setFocusPolicy(Qt.NoFocus)
        self.dockVectorscope.setWidget(self.vectorscope_content)
        self.dockVectorscope.hide()
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockVectorscope)

        self.audio_meter = AudioMeterWidget()
        self.dockAudio = QDockWidget(_("Audio Levels"), self)
        self.dockAudio.setObjectName("dockAudio")
        self.dockAudio.setProperty("_skip_auto_tab_order", True)
        self.dockAudio.setFocusPolicy(Qt.NoFocus)
        self.dockAudio.setWidget(AudioLevelsDockContent(self.audio_meter))
        self.dockAudio.hide()
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockAudio)

        self.audio_recording_content = None
        self.dockAudioRecording = QDockWidget(_("Recording"), self)
        self.dockAudioRecording.setObjectName("dockAudioRecording")
        self.dockAudioRecording.setProperty("_skip_auto_tab_order", True)
        self.dockAudioRecording.setFocusPolicy(Qt.NoFocus)
        self.dockAudioRecording.setMinimumWidth(RECORDING_DOCK_MIN_WIDTH)
        self.dockAudioRecording.hide()
        self.addDockWidget(Qt.RightDockWidgetArea, self.dockAudioRecording)

        # Phase 5 — transcript Index panel (same store as get_transcript_tool)
        try:
            from windows.index_panel import IndexPanel
            self.dockIndex = IndexPanel(self)
            self.addDockWidget(Qt.RightDockWidgetArea, self.dockIndex)
            self.dockIndex.setVisible(False)
        except Exception as e:
            log.error(f"Failed to initialize Index Dock: {e}", exc_info=True)

        # Add Docks submenu to View menu
        self.addViewDocksMenu()

        # Set up status bar
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)

        # Process events before continuing
        # TODO: Figure out why this is needed for a backup recovery to correctly show up on the timeline
        app.processEvents()

        # Setup properties table
        self.txtPropertyFilter.setPlaceholderText(_("Filter"))
        self.propertyTableView = PropertiesTableView(self)
        self.propertyTableView.setTabKeyNavigation(False)
        self.selectionLabel = SelectionLabel(self)
        self.dockPropertiesContents.layout().addWidget(self.selectionLabel, 0, 1)
        self.dockPropertiesContents.layout().addWidget(self.propertyTableView, 2, 1)

        # Show Property timer
        # Timer to use a delay before showing properties
        # (to prevent a mass selection from trying
        # to update the property model hundreds of times)
        self.show_property_id = None
        self.show_property_type = None
        self.show_property_timer = QTimer(self)
        self.show_property_timer.setInterval(100)
        self.show_property_timer.setSingleShot(True)
        self.show_property_timer.timeout.connect(self.show_property_timeout)

        # Selection timer
        # Timer to use a delay before emitting selection signal
        # (to prevent a mass selection from trying
        # to update the zoom slider widget hundreds of times)
        self.selection_timer = QTimer(self)
        self.selection_timer.setInterval(100)
        self.selection_timer.setSingleShot(True)
        self.selection_timer.timeout.connect(self.emit_selection_signal)

        # Init selection containers
        self.clearSelections()

        # Setup video preview QWidget
        self.videoPreview = VideoWidget()
        self.videoPreview.setObjectName("videoPreview")
        self.videoPreview.regionRectChanged.connect(self._on_scope_region_changed)
        self.videoPreview.scopeRegionCancelled.connect(self._clear_scope_region_mode)
        self.tabVideo.layout().insertWidget(0, self.videoPreview)
        self.videoPreview.show()
        self._install_preview_pages()

        # Load window state and geometry
        self.saved_state = None
        self.saved_geometry = None
        self.saved_timeline_height = None
        self.saved_video_dock_width = None
        self._restored_saved_window = False
        self.load_settings()
        
        # Hide AI Chat dock unless using the default layout (shown after restore).
        if not self._is_first_launch and not self._is_default_window_state():
            self.dockAIChat.hide()

        # Setup Cache settings
        self.cache_object = None
        self.InitCacheSettings()

        # Start the preview thread
        self.preview_parent = PreviewParent()
        self.preview_parent.Init(self, self.timeline_sync.timeline, self.videoPreview)
        self.preview_thread = self.preview_parent.worker
        self.sliderZoomWidget.connect_playback()
        self.timeline.connect_playback()
        if getattr(self, "dockIndex", None) is not None:
            self.dockIndex.connect_playback()

        # Scope analysis: debounced timer dispatches GetFrame+FrameScope to the
        # PlayerWorker thread so the UI thread only handles paint/update work.
        self._scope_pending_frame = None
        self._scope_wf_vis = self._scope_hist_vis = self._scope_vec_vis = self._scope_aud_vis = False
        self._scope_region_enabled = False
        self._dock_interaction_active = False
        self._pending_preview_size = None
        self._scope_timer = QTimer(self)
        self._scope_timer.setSingleShot(True)
        self._scope_timer.setInterval(66)  # ~15 Hz; scopes analysed every played frame cost a second frame fetch
        self._scope_timer.timeout.connect(self._run_scope_analysis)
        self.preview_thread.position_changed.connect(self._on_scope_frame)
        self.SeekSignal.connect(self._on_scope_seek)

        # Playback mode: re-enable caching on any seek or play action
        self.SeekSignal.connect(self._enter_playback_mode)
        self.PlaySignal.connect(self._enter_playback_mode_play)

        # Set play/pause callbacks
        self.PauseSignal.connect(self.onPauseCallback)
        self.PlaySignal.connect(self.onPlayCallback)
        self.TrimPreviewMode.connect(self.onTrimPreviewMode)

        # QTimer for Autosave
        minutes = 1000 * 60
        self.auto_save_timer = QTimer(self)
        self.auto_save_timer.setInterval(
            int(s.get("autosave-interval") * minutes))
        self.auto_save_timer.timeout.connect(self.auto_save_project)
        # Never headless: an autosave would overwrite the project file without
        # a tool asking for it.
        if s.get("enable-auto-save") and not headless.is_active():
            self.auto_save_timer.start()

        lib_settings = openshot.Settings.Instance()

        # One-time hardware decode auto-detect — must run AFTER openshot is live.
        self._maybe_auto_detect_hw_decode(s)

        # Set encoding method
        if s.get("hw-decoder"):
            lib_settings.HARDWARE_DECODER = int(str(s.get("hw-decoder")))
        else:
            lib_settings.HARDWARE_DECODER = 0

        # Set graphics card for decoding
        if s.get("graca_number_de"):
            lib_settings.HW_DE_DEVICE_SET = int(
                str(s.get("graca_number_de")))
        else:
            lib_settings.HW_DE_DEVICE_SET = 0

        # Set graphics card for encoding
        if s.get("graca_number_en"):
                lib_settings.HW_EN_DEVICE_SET = int(
                    str(s.get("graca_number_en")))
        else:
            lib_settings.HW_EN_DEVICE_SET = 0

        # Set audio device settings (used for playback of audio)
        # - OLD settings only includes device name (i.e. "PulseAudio Sound Server")
        # - NEW settings include both device name and type (double pipe delimited)
        #   (i.e. "PulseAudio Sound Server||ALSA")
        playback_buffer_size = s.get("playback-buffer-size") or 512
        playback_device_value = s.get("playback-audio-device") or ""
        playback_device_parts = playback_device_value.split("||")
        playback_device_name = playback_device_parts[0]
        playback_device_type = ""
        if len(playback_device_parts) == 2:
            # This might be empty for older settings, which only included the device name
            playback_device_type = playback_device_parts[1]
        # Set libopenshot settings
        lib_settings.PLAYBACK_AUDIO_DEVICE_NAME = playback_device_name
        lib_settings.PLAYBACK_AUDIO_DEVICE_TYPE = playback_device_type
        lib_settings.PLAYBACK_AUDIO_BUFFER_SIZE = playback_buffer_size

        # Set scaling mode to lower quality scaling (for faster previews)
        lib_settings.HIGH_QUALITY_SCALING = False

        # Apply user overrides when present, otherwise use runtime-detected libopenshot defaults.
        omp_default, ff_default = lib_default_thread_counts()
        omp_min, omp_max = 2, max(2, omp_default * 3)
        ff_min, ff_max = 2, max(2, ff_default * 3)

        omp_source = "libopenshot default"
        if s.has_user_value("omp_threads_number"):
            omp_value = int(str(s.get("omp_threads_number")))
            lib_settings.OMP_THREADS = max(omp_min, min(omp_value, omp_max))
            omp_source = "user setting"
        else:
            lib_settings.OMP_THREADS = omp_default
        apply_openmp_settings(lib_settings)
        log.info("Initialized OMP threads to %s (%s)", lib_settings.OMP_THREADS, omp_source)

        ff_source = "libopenshot default"
        if s.has_user_value("ff_threads_number"):
            ff_value = int(str(s.get("ff_threads_number")))
            lib_settings.FF_THREADS = max(ff_min, min(ff_value, ff_max))
            ff_source = "user setting"
        else:
            lib_settings.FF_THREADS = ff_default
        log.info("Initialized FFmpeg threads to %s (%s)", lib_settings.FF_THREADS, ff_source)

        # Set use max width decode hw environment variable
        if s.get("decode_hw_max_width"):
            lib_settings.DE_LIMIT_WIDTH_MAX = int(
                str(s.get("decode_hw_max_width")))

        # Set use max height decode hw environment variable
        if s.get("decode_hw_max_height"):
            lib_settings.DE_LIMIT_HEIGHT_MAX = int(
                str(s.get("decode_hw_max_height")))

        # Create lock file
        self.create_lock_file()

        # Connect OpenProject Signal
        self.OpenProjectSignal.connect(self.open_project)

        # Connect Selection signals
        self.SelectionAdded.connect(self.addSelection)
        self.SelectionRemoved.connect(self.removeSelection)
        self.SelectionAdded.connect(self._clear_scope_region_on_selection)
        self._init_ui_trace_recorder()

        # Connect 'ignore update' signal
        self.ignore_updates = False
        self._wait_cursor_requests = 0
        self.IgnoreUpdates.connect(self.ignore_updates_callback)
        self.WaitCursorSignal.connect(self.handle_wait_cursor_signal)

        # Connect playhead moved signals
        self.SeekSignal.connect(self.handleSeek)

        # Connect theme changed signal
        self.ThemeChangedSignal.connect(lambda _=None: self._schedule_dock_style_update(theme_changed=True))

        # Connect the signals for each dock widget from self.getDocks()
        self.connect_dock_signals()
        for dock_widget in self.getDocks():
            dock_widget.dockLocationChanged.connect(self._schedule_tab_order_update)
            dock_widget.dockLocationChanged.connect(self._mark_dock_interaction_active)
            dock_widget.topLevelChanged.connect(self._schedule_tab_order_update)
            dock_widget.topLevelChanged.connect(self._mark_dock_interaction_active)
            dock_widget.visibilityChanged.connect(lambda _=None: self._schedule_tab_order_update())

        # Re-anchor scope docks when manually enabled after a view switch removed them
        for _dock in [self.dockLumaWaveform, self.dockHistogram, self.dockVectorscope, self.dockAudio]:
            _dock.toggleViewAction().triggered.connect(
                functools.partial(self._on_scope_dock_toggled, dock=_dock))
        for _dock in [self.dockLumaWaveform, self.dockHistogram, self.dockVectorscope]:
            _dock.visibilityChanged.connect(self._on_video_scope_visibility_changed)

        # Re-anchor Properties when toggled back on after a view switch removed it
        self.dockProperties.toggleViewAction().triggered.connect(self._on_properties_dock_toggled)
        self.dockAudioRecording.visibilityChanged.connect(self._on_audio_recording_visibility_changed)
        if self.dockAudioRecording.isVisible():
            self._ensure_audio_recording_dock_content()

        # Create tutorial manager (auto-start disabled; use F2 to launch manually)
        self.tutorial_manager = TutorialManager(self, auto_start=False)

        # Apply theme
        theme_name = s.get("theme")
        theme = get_app().theme_manager.apply_theme(theme_name)
        s.set("theme", theme.name)

        # Save settings
        s.save()

        # Re-apply saved logical dock sizes after theme settles (theme changes dock sizes)
        QTimer.singleShot(0, self._apply_saved_dock_sizes)
        QTimer.singleShot(250, self._apply_saved_dock_sizes)

        # Refresh frame
        QTimer.singleShot(100, lambda: self.refreshFrameSignal.emit())

        # Main window is initialized
        self.initialized = True

        # Init all Keyboard shortcuts
        self.initShortcuts()

        # Phase 5: idle-time background cache warming / disk render index.
        # Ships behind settings; disk path defaults OFF.
        self._start_background_render_manager(s)
        # Apply accessibility-friendly tab order after layout settles
        QTimer.singleShot(
            0,
            lambda: tabstops.apply_auto_tab_order(
                self, include_hidden=True, include_disabled=True
            ),
        )
        self._schedule_initial_focus()
        self._install_focus_debugger()

    def _schedule_initial_focus(self):
        QTimer.singleShot(0, self._set_initial_focus)

    def _set_initial_focus(self):
        button = None
        if getattr(self, "toolBar", None):
            button = self.toolBar.widgetForAction(getattr(self, "actionNew", None))
        if button:
            button.setFocus(Qt.TabFocusReason)

    def _install_focus_debugger(self):
        if not os.environ.get("OPENSHOT_DEBUG_FOCUS"):
            return
        if hasattr(self, "_focus_debug_installed") and self._focus_debug_installed:
            return
        self._focus_debug_installed = True
        qapp = get_app()
        qapp.focusChanged.connect(self._log_focus_change)
        self._log_tab_chain()

    def _log_focus_change(self, old, new):
        def _describe(widget):
            if widget is None:
                return "None"
            name = widget.objectName() or widget.__class__.__name__
            cls_name = widget.__class__.__name__
            focus_policy = widget.focusPolicy()
            dock = getattr(tabstops, "_parent_dock_widget", lambda w: None)(widget)
            dock_name = dock.objectName() if dock else ""
            dock_title = dock.windowTitle() if dock else ""
            dock_visible = ""
            dock_content_visible = ""
            if dock:
                dock_visible = f"dockVisible={dock.isVisible()}"
                content = dock.widget()
                if content:
                    dock_content_visible = f"contentVisible={content.isVisible()}"
            parts = [name, f"class={cls_name}", f"policy={int(focus_policy)}"]
            if dock_name:
                parts.append(f"dock={dock_name}")
            if dock_title:
                parts.append(f"title={dock_title}")
            if dock_visible:
                parts.append(dock_visible)
            if dock_content_visible:
                parts.append(dock_content_visible)
            return " ".join(parts)

        log.info("Focus changed: %s -> %s", _describe(old), _describe(new))

    def _log_tab_chain(self):
        chain = []
        root = self
        for widget in self.findChildren(QWidget):
            if widget.focusPolicy() == Qt.NoFocus:
                continue
            if not widget.isVisibleTo(root):
                continue
            chain.append(widget)
        chain.sort(key=lambda w: getattr(w, "_tab_order_key", (0, 0, 0, 0)))
        log.info("Tab chain (debug): %s", " | ".join(
            [w.objectName() or w.__class__.__name__ for w in chain]
        ))
