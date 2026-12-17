"""
 @file
 @brief This file loads and saves settings
 @author Noah Figg <eggmunkee@hotmail.com>
 @author Jonathan Thomas <jonathan@openshot.org>
 @author Olivier Girard <eolinwen@gmail.com>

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

# SettingStore - class which allows getting/storing of settings, loading and saving to json
import os
from enum import Enum, unique, auto

from classes import info
from classes.app import get_app
from classes.logger import log
from classes.json_data import JsonDataStore
import openshot

# Fallback thread counts when CPU count cannot be queried.
LEGACY_OMP_THREADS = 12
LEGACY_FF_THREADS = 8


def default_thread_counts(cpu_count=None):
    """Return adaptive (omp_threads, ffmpeg_threads) scaled to logical CPU count."""
    cpus = os.cpu_count() if cpu_count is None else cpu_count
    if not cpus or cpus <= 0:
        return LEGACY_OMP_THREADS, LEGACY_FF_THREADS
    cpus = int(cpus)
    omp = max(2, min(cpus, 24))
    ff = max(2, min(max(2, (cpus * 2) // 3), 16))
    return omp, ff


def lib_default_thread_counts():
    """Return (omp_threads, ffmpeg_threads) defaults for this libopenshot build.

    libopenshot 1.0 exposes runtime-detected defaults (DefaultOMPThreads /
    DefaultFFThreads). Older builds (Zenvi currently ships 0.5.x) do not, so
    scale adaptively with detected CPU count instead of a fixed constant.
    """
    omp_threads, ff_threads = default_thread_counts()
    try:
        lib_settings = openshot.Settings.Instance()
    except Exception:
        return omp_threads, ff_threads
    try:
        default_omp = getattr(lib_settings, "DefaultOMPThreads", None)
        if callable(default_omp):
            omp_threads = int(default_omp()) or omp_threads
        default_ff = getattr(lib_settings, "DefaultFFThreads", None)
        if callable(default_ff):
            ff_threads = int(default_ff()) or ff_threads
    except Exception:
        log.debug("libopenshot thread defaults unavailable; using legacy values", exc_info=True)
    return omp_threads, ff_threads


def apply_openmp_settings(lib_settings):
    """Push OMP_THREADS into OpenMP when this libopenshot build supports it (1.0+)."""
    apply_fn = getattr(lib_settings, "ApplyOpenMPSettings", None)
    if callable(apply_fn):
        apply_fn()


class SettingStore(JsonDataStore):
    """ This class only allows setting pre-existing keys taken from default settings file, and merges user settings
    on load, assumes default OS dir."""

    @unique
    class pathType(Enum):
        RECENT=auto() # Return the last used path for the same action
        PROJECT=auto() # Return the current project path

    @unique
    class actionType(Enum):
        IMPORT=auto()
        EXPORT=auto()
        LOAD=auto()
        SAVE=auto()

    def __init__(self, parent=None):
        super().__init__()
        # Also keep track of our parent, if defined
        self.app = parent
        # Set the data type name for logging clarity (base class functions use this variable)
        self.data_type = "user settings"
        self.settings_filename = "openshot.settings"
        self.defaults_path = os.path.join(info.PATH, 'settings', '_default.settings')
        # True for a headless session: it reads the user's preferences but must
        # never write them -- a desktop window running alongside owns the file,
        # and whichever process saved last would silently undo the other.
        self.read_only = False
        self.user_file_existed = False

    def write_to_file(self, file_path, data, path_mode="ignore", previous_path=None):
        """Write settings JSON to disk, unless this store is read-only."""
        if self.read_only:
            log.debug("Settings are read-only in this session; not writing %s", file_path)
            return None
        return super().write_to_file(file_path, data, path_mode, previous_path)

    def _apply_runtime_defaults(self, settings_list):
        """Overlay runtime-detected libopenshot defaults onto selected settings."""
        omp_threads, ff_threads = lib_default_thread_counts()
        runtime_defaults = {
            "omp_threads_number": omp_threads,
            "ff_threads_number": ff_threads,
        }

        for item in settings_list:
            setting_name = item.get("setting")
            if setting_name in runtime_defaults:
                item["value"] = runtime_defaults[setting_name]

        return settings_list

    def has_user_value(self, key):
        """Return True when the user settings file contains an explicit value for key."""
        key = key.lower()
        file_path = os.path.join(info.USER_PATH, self.settings_filename)
        if not os.path.exists(os.fsencode(file_path)):
            return False

        try:
            user_settings = self.read_from_file(file_path)
        except Exception:
            return False

        for item in user_settings:
            if item.get("setting", "").lower() == key and "value" in item:
                return True
        return False

    def get_all_settings(self):
        """ Get the entire list of settings (with all metadata) """
        return self._data

    def set(self, key, value):
        """ Store setting, but adding isn't allowed. All possible settings must be in default settings file. """
        key = key.lower()
        user_values = self._settings_index()

        # Save setting
        if key in user_values:
            user_values[key]["value"] = value
        else:
            log.warning(
                "{} key '{}' not valid. The following are valid: {}".format(
                    self.data_type,
                    key,
                    list(user_values.keys()),
                ))

    def load(self):
        """ Load user settings file from disk, merging with allowed settings in default settings file.
        Creates user settings if missing. """

        # try to load default settings, on failure will raise exception to caller
        default_settings = self._apply_runtime_defaults(
            self.read_from_file(self.defaults_path)
        )
        self._data = default_settings
        self._list_index_key = None

        # Try to find user settings dir, give up if it's not there
        if not os.path.exists(info.USER_PATH):
            return True

        # Load or create user settings
        file_path = os.path.join(info.USER_PATH, self.settings_filename)
        user_had_downloads_flag = False
        user_had_omp_flag = False
        self.user_file_existed = os.path.exists(os.fsencode(file_path))
        if self.user_file_existed:
            try:
                user_settings = self.read_from_file(file_path)
                if isinstance(user_settings, list):
                    user_had_downloads_flag = any(
                        isinstance(item, dict)
                        and item.get("setting") == "exportDownloadsDefaultApplied"
                        for item in user_settings
                    )
                    user_had_omp_flag = any(
                        isinstance(item, dict)
                        and item.get("setting") == "ompThreadsDefaultApplied"
                        for item in user_settings
                    )
                new_keys ={name: self.get(name) for name in ("actionRedo", "actionAddTrack")}
                # Merge sources, excluding user settings not found in default
                self._data = self.merge_settings(default_settings, user_settings)
                self._list_index_key = None
                # Ctrl+Y used to add a track and Redo was Ctrl+Shift+Z only: a
                # shortcut still on its old default follows the new one.
                for name, old in (("actionRedo", "Ctrl+Shift+Z"), ("actionAddTrack", "Ctrl+Y")):
                    if self.get(name) == old:
                        self.set(name, new_keys[name])
            except Exception as ex:
                log.error("Error loading settings file: %s", ex)
                if self.app:
                    # We have a parent, ask to show a message box
                    self.app.settings_load_error(file_path)

            # Existing installs defaulted Video Export to Project Folder.
            # One-time: switch them to Recent Folder (Downloads fallback).
            if not user_had_downloads_flag:
                self.set("locationExportType", self.pathType.RECENT.value)
                self.set("exportDownloadsDefaultApplied", True)

            # A stored OMP count below this machine's default starves preview:
            # 2 threads played a colour-graded project below real time, and the
            # audio came out as static. One-time: back to the default; a count
            # chosen after this is kept.
            if not user_had_omp_flag:
                omp_default = lib_default_thread_counts()[0]
                try:
                    stale = int(str(self.get("omp_threads_number"))) < omp_default
                except ValueError:
                    stale = True
                if stale:
                    log.info("Resetting stored OMP threads to the default of %s", omp_default)
                    self.set("omp_threads_number", omp_default)
                self.set("ompThreadsDefaultApplied", True)

        # Hardware decode auto-detect is intentionally NOT done here.
        # settings.load() runs before libopenshot/Qt are fully ready, so the
        # probe can falsely fail and lock in software decode. MainWindow runs
        # it after openshot.Settings is live (see _maybe_auto_detect_hw_decode).

        # Return success of saving user settings file back after merge
        return self.write_to_file(file_path, self._data)

    def save(self):
        """ Save user settings file to disk """

        # Try to find user settings file
        if os.path.exists(info.USER_PATH):
            file_path = os.path.join(info.USER_PATH, self.settings_filename)
            # try to save data to file, will raise exception on failure
            self.write_to_file(file_path, self._data)

    def restore(self, category_filter=None):
        """
        Restore settings to default, optionally filtering by category, and preserving specific keys.
        Return True if any settings with 'restart: True' are changed.
        """
        log.info(f"Restoring defaults for category: {category_filter or 'all categories'}")
        preserve_keys = [
            'unique_install_id', 'tutorial_ids', 'tutorial_enabled', 'send_metrics',
            'recent_projects', 'restore_project_path', 'restore_draft_history_key',
            'custom_views', 'active_custom_view', 'active_builtin_view',
            'hardwareAutoDetectApplied',
        ]

        requires_restart = False  # Track if any setting requires a restart

        try:
            default_settings = self._apply_runtime_defaults(
                self.read_from_file(self.defaults_path)
            )
        except Exception as ex:
            log.error(f"Error loading default settings: {ex}")
            return False

        if os.path.exists(info.USER_PATH):
            file_path = os.path.join(info.USER_PATH, self.settings_filename)
            try:
                user_settings = self.read_from_file(file_path) if os.path.exists(os.fsencode(file_path)) else []

                # Convert user settings to a dict for easier lookup
                user_settings_dict = {item['setting']: item for item in user_settings}

                # Keep settings outside the filter or in the preserved keys
                updated_settings = [
                    item for item in user_settings
                    if item.get("category") != category_filter or item.get("setting") in preserve_keys
                ]

                # Add default settings for the current category, ignoring preserved keys
                for item in default_settings:
                    if item.get("category") == category_filter and item.get("setting") not in preserve_keys:
                        default_value = item.get("value")
                        user_value = user_settings_dict.get(item['setting'], {}).get("value")

                        # If the value has changed, and restart is required, set the flag
                        if item.get("restart") == True and default_value != user_value:
                            requires_restart = True

                        # Append the default setting to updated settings
                        updated_settings.append(item)

                # Save the updated settings back to the user file
                self.write_to_file(file_path, updated_settings)
                log.info(f"Settings updated successfully for category: {category_filter}")

            except Exception as ex:
                log.error(f"Error saving settings: {ex}")
                return False

        self._data = updated_settings
        self._list_index_key = None
        return requires_restart

    def pathSettings(self, action: actionType):
        """Given an action, return the corresponding setting names"""
        if action == self.actionType.IMPORT:
            return {'type':"locationImportType", 'path':"locationImportPath"}
        if action == self.actionType.EXPORT:
            return {'type': "locationExportType", 'path': "locationExportPath"}
        if action in [self.actionType.SAVE, self.actionType.LOAD]:
            return {'type': "locationProjectType", 'path': "locationProjectPath"}
        log.info("Action not recognized")
        log.error("Given action is not valid %s" % action)
        return None

    def setDefaultPath(self, action: actionType, recent_path: str):
        """
        Change the path setting corresponding to the given action
        """
        if not os.path.isdir(recent_path):
            log.info(f"reducing file: {recent_path} to dir: {os.path.dirname(recent_path)}")
            recent_path = os.path.dirname(recent_path)
        if not os.path.exists(recent_path):
            log.error(f"{recent_path} is not a valid path")
            return
        if info.USER_PATH == recent_path:
            log.info(f"Ignore setting recent path: {recent_path}, most likely due to backup recovery")
            return

        try:
            setting = self.pathSettings(action)
            log.debug(f"Setting {setting['path']} to {recent_path}")
            self.set(setting["path"], recent_path)
        except:
            log.error(f"Error; action: {action}; recent_path: {recent_path}")

    def getDefaultPath(self, action: actionType):
        """
        Returns the starting path for file browsing
        - validates paths before returning them
        - Actions: import, export, project open/save-as
        - Types
            RECENT: return the last directory where this action occurred
            PROJECT: return the directory of the current project
        """
        _ = self.app._tr

        default_path = ""
        project_path = self.app.project.current_filepath or ""
        setting = self.pathSettings(action)

        try:
            recentOrProject = self.get(setting["type"])
        except:
            log.error(f"getting setting %s" % setting["type"])

        if recentOrProject == self.pathType.PROJECT.value:
            log.debug("Using Project Path")
            default_path = project_path
        else:
            try:
                log.debug("Using Recent Path")
                default_path = self.get(setting["path"])
            except:
                log.error("getting setting %s" % setting["path"])

        if os.path.isfile(default_path):
            # Make sure default_path is a directory
            default_path = os.path.dirname(default_path)

        if not (default_path and os.path.exists(default_path)):
            if action == self.actionType.EXPORT:
                downloads = getattr(info, "DOWNLOADS_PATH", "") or ""
                if downloads and os.path.exists(downloads):
                    log.debug("Default path invalid. Falling back to Downloads")
                    return downloads
            log.debug("Default path invalid. Falling back to home directory")
            return os.path.expanduser("~")

        return default_path
