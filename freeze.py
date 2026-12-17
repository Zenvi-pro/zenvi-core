"""
 @file
 @brief cx_Freeze script to build OpenShot package with dependencies (for Mac and Windows)
 @author Jonathan Thomas <jonathan@openshot.org>

 @section LICENSE

 Copyright (c) 2008-2016 OpenShot Studios, LLC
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

# Syntax to build redistributable package:  python3 freeze.py build
#
# Troubleshooting: If you encounter an error while attempting to freeze
# the Qt binding's uic/port_v2 folder, remove the __init__.py in that folder. And if
# you are manually compiling the Qt binding on Windows, remove the -strip line
# from the Makefile. On Mac, just delete the port_v2 folder. Also, you
# might need to remove the QtTest module from the active Qt binding's site-packages,
# if you get errors while freezing.
#
# Mac Syntax to Build App Bundle:
# 1) python3 freeze.py bdist_mac --qt-menu-nib="/usr/local/Cellar/qt5/5.4.2/plugins/platforms/" --iconfile=installer/zenvi.icns --custom-info-plist=installer/Info.plist --bundle-name="Zenvi"
# 2) change Contents/Info.plist to use launch-mac.sh as the Executable name
# 3) manually fix rsvg executable:
#    sudo dylibbundler -od -of -b -x ~/apps/rsvg/rsvg-convert -d ./rsvg-libs/ -p @executable_path/rsvg-libs/
# 4) Code sign and create the DMG (disk image)
#    a) cd ~/apps/openshot-qt-git/
#    b) bash installer/build-mac-dmg.sh
#
# Windows Syntax to Build MSI Installer
# NOTE: Python3.5 requires custom build of cx_Freeze (https://github.com/sekrause/cx_Freeze-wheels). Download, python setup.py build, python setup.py install
# 1) python3 freeze.py bdist_msi
# NOTE: Requires a tweak to cx_freeze: http://stackoverflow.com/questions/24195311/how-to-set-shortcut-working-directory-in-cx-freeze-msi-bundle
# 2) Sign MSI with private code signing key (optional)
#  NOTE: Install Windows 10 SDK first
#  signtool sign /v /f OSStudiosSPC.pfx "OpenShot Video Editor-2.0.0-win32.msi"

import inspect
import glob
import os
import sys
import fnmatch
import json
import subprocess
from shutil import copytree, rmtree, copy
from cx_Freeze import setup, Executable
import cx_Freeze
import shutil
from installer.version_parser import parse_version_info, parse_build_name

PATH = os.path.dirname(os.path.realpath(__file__))  # Primary openshot folder
sys.path.insert(0, os.path.join(PATH, "src"))
from qt_api import QLibraryInfo, QT_API

print (str(cx_Freeze))

# CI support (Windows):
# Avoid setting PYTHONPATH to OpenShot install folders (can shadow stdlib modules and
# crash Python during initialization). Instead, let CI provide the OpenShot bindings
# location via an env var and append it to sys.path at runtime.
_zenvi_openshot_pyroot = os.getenv("ZENVI_OPENSHOT_PYROOT")
# NOTE: We do NOT add ZENVI_OPENSHOT_PYROOT to sys.path here.
# OpenShot's lib/ directory contains its own 'classes/' sub-package compiled
# with an older Python (different ABI magic), which would shadow Zenvi's own
# src/classes/ and cause an ImportError("bad magic number in 'classes'").
# The openshot files are discovered via direct filesystem scan below and copied
# into the frozen build post-build — no import is needed at build time.

QT_BINDING_PACKAGE = {
    "pyqt5": "PyQt{}".format(5),
    "pyqt6": "PyQt{}".format(6),
    "pyside6": "PySide{}".format(6),
}.get(QT_API, "PyQt{}".format(5))

# Set '${ARCHLIB}' envvar to override system library path
ARCHLIB = os.getenv('ARCHLIB', "/usr/lib/x86_64-linux-gnu/")
if not ARCHLIB.endswith('/'):
    ARCHLIB += '/'

# Packages to include
python_packages = ["os",
                   "sys",
                   QT_BINDING_PACKAGE,
                   # Media index v2 searches saved vectors with numpy (classes/media_index).
                   "numpy",
                   "time",
                   "uuid",
                   "idna",
                   "certifi",
                   "sentry_sdk",
                   "shutil",
                   "threading",
                   "subprocess",
                   "re",
                   "math",
                   "xml",
                   "logging",
                   "urllib",
                   "requests",
                   "websocket",
                   "zmq",
                   "webbrowser",
                   "json",
                   # OS keychain for bring-your-own provider keys (all backends)
                   "keyring",
                   # In-app MCP server for external agent CLIs (Claude Code, Codex)
                   "mcp",
                   "uvicorn",
                   "anyio",
                   "starlette",
                   "httpx",
                   ]

# Conditionally include openshot — it requires native C++ bindings (libopenshot)
# which are only available when installed as a system package (Linux PPA) or via
# ZENVI_OPENSHOT_PYROOT (Windows CI).  The macOS Homebrew cask ships bindings
# compiled for its own bundled Python, so they are ABI-incompatible with the CI
# Python and cannot be imported.  Rather than hard-failing, we skip the package
# when it is not importable and let the frozen app load it at runtime.
# Locate the openshot Python wrapper and _openshot native extension.
# We copy them manually into the frozen build's lib/ directory AFTER cx_Freeze
# runs, because:
#  - cx_Freeze's "packages"/"includes" tries to import _openshot at freeze time,
#    which fails on Windows (native DLL deps not loadable by ModuleFinder)
#  - cx_Freeze's "include_files" silently drops files under some conditions
# The post-build copy into lib/ is the only reliable cross-platform approach.
_openshot_src_files = []  # list of (src_path, basename) — copied after build

# When ZENVI_OPENSHOT_PYROOT is set (CI builds), discover files directly from the
# filesystem to avoid loading a potentially ABI-incompatible native extension at
# build time.  OpenShot ships its own embedded Python; _openshot.pyd is compiled
# against that runtime, which may differ from the CI build Python.
_pyroot_env = os.environ.get('ZENVI_OPENSHOT_PYROOT', '')
if _pyroot_env:
    import glob as _glob
    # Native extension
    for _pattern in ("_openshot.pyd", "_openshot.cp*.pyd",
                      "_openshot.so", "_openshot.cpython-*.so"):
        for _match in _glob.glob(os.path.join(_pyroot_env, _pattern)):
            if (_match, os.path.basename(_match)) not in _openshot_src_files:
                _openshot_src_files.append((_match, os.path.basename(_match)))
    # Python wrapper: openshot.py (single-file layout) or openshot/__init__.py (package layout)
    for _candidate in [
        os.path.join(_pyroot_env, 'openshot.py'),
        os.path.join(_pyroot_env, 'openshot', '__init__.py'),
    ]:
        if os.path.exists(_candidate):
            _openshot_src_files.append((_candidate, os.path.basename(_candidate)))
            break
    # Bundle native DLLs that _openshot.pyd depends on (libopenshot.dll, FFMPEG DLLs, etc.).
    # On Windows (Python 3.8+), DLL loading from PATH is restricted; the DLLs must be in
    # the same directory as _openshot.pyd (lib/) and openshot.py adds that dir via
    # os.add_dll_directory().
    #
    # Search BINDDIR first (lib/ — co-located with _openshot.pyd), then install root as
    # fallback for any DLLs missing from lib/.  IMPORTANT: deduplicate by BASENAME so the
    # lib/ copy always wins; copying the install-root copy of a DLL would overwrite the
    # lib/ version with a potentially different build → "procedure not found" at runtime.
    _binddir_env = os.environ.get('ZENVI_OPENSHOT_BINDDIR', _pyroot_env)
    _install_root = os.path.dirname(_binddir_env)
    _skip_dll_prefixes = (
        'api-ms-win', 'msvcp', 'vcruntime', 'ucrtbase',  # Windows/MSVC runtime
        'd3d', 'dxgi', 'dwrite', 'dwmapi',               # DirectX / desktop
        'qt5',                                             # PyQt5 already bundles these
        'python3',                                         # cx_Freeze bundles Python runtime
    )
    _bundled_dll_names = {os.path.basename(p).lower() for _, p in _openshot_src_files}
    for _dll_dir in [_binddir_env, _install_root]:
        if not os.path.isdir(_dll_dir):
            continue
        for _dll in sorted(_glob.glob(os.path.join(_dll_dir, '*.dll'))):
            _b = os.path.basename(_dll)
            if any(_b.lower().startswith(x) for x in _skip_dll_prefixes):
                continue
            if _b.lower() not in _bundled_dll_names:
                _openshot_src_files.append((_dll, _b))
                _bundled_dll_names.add(_b.lower())
    if _openshot_src_files:
        print("ZENVI_OPENSHOT_PYROOT: direct discovery — will copy %d file(s) into frozen build" % len(_openshot_src_files))
        for _src, _dst in _openshot_src_files:
            print("  %s -> lib/%s" % (_src, _dst))
    else:
        print("WARNING: ZENVI_OPENSHOT_PYROOT set but no openshot files found — openshot will be missing")
else:
    try:
        import openshot  # noqa: F401
        import inspect
        _os_py = inspect.getfile(openshot)
        _os_dir = os.path.dirname(os.path.abspath(_os_py))
        _openshot_src_files.append((_os_py, os.path.basename(_os_py)))
        # Find the native extension (_openshot.pyd on Windows, _openshot.so on Linux).
        # Two layouts exist:
        #   single-file:  openshot.py + _openshot.pyd in the same directory
        #   package:      openshot/__init__.py + _openshot.pyd one level UP (sibling to openshot/)
        _search_dirs = [_os_dir]
        if os.path.basename(_os_py) == "__init__.py":
            _search_dirs.append(os.path.dirname(_os_dir))
        import glob as _glob
        for _search_dir in _search_dirs:
            # Exact names: _openshot.pyd / _openshot.so
            for _ext in (".pyd", ".so"):
                _native = os.path.join(_search_dir, "_openshot" + _ext)
                if os.path.exists(_native) and (_native, os.path.basename(_native)) not in _openshot_src_files:
                    _openshot_src_files.append((_native, os.path.basename(_native)))
            # Cpython-tagged names: _openshot.cp311-win_amd64.pyd / _openshot.cpython-311-x86_64-linux-gnu.so
            for _pattern in ("_openshot.cp*.pyd", "_openshot.cpython-*.so"):
                for _match in _glob.glob(os.path.join(_search_dir, _pattern)):
                    if (_match, os.path.basename(_match)) not in _openshot_src_files:
                        _openshot_src_files.append((_match, os.path.basename(_match)))
        print("openshot module found — will copy %d file(s) into frozen build (post-build)" % len(_openshot_src_files))
        for _src, _dst in _openshot_src_files:
            print("  %s -> lib/%s" % (_src, _dst))
    except ImportError:
        print("WARNING: openshot module not importable — excluding from frozen build")

# Modules to include
python_modules = ["idna.idnadata",
                  "sentry_sdk.integrations.stdlib",
                  "sentry_sdk.integrations.excepthook",
                  "sentry_sdk.integrations.dedupe",
                  "sentry_sdk.integrations.atexit",
                  "sentry_sdk.integrations.modules",
                  "sentry_sdk.integrations.argv",
                  "sentry_sdk.integrations.logging",
                  "sentry_sdk.integrations.threading",
                  # OpenGL platform modules — loaded dynamically by OpenGL/__init__.py
                  "OpenGL.platform.darwin",
                  "OpenGL.platform.ctypesloader",
                  "OpenGL.platform.baseplatform",
                  "OpenGL.arrays.ctypesarrays",
                  "OpenGL.arrays.numpymodule",
                  "OpenGL.arrays.formathandler",
                  ]

# Look for optional --git-branch arg, and remove it
git_branch_name = "develop"
for arg in sys.argv:
    if arg.startswith("--git-branch"):
        sys.argv.remove(arg)
        git_branch_name = arg.split("=")[-1].strip()

# Make a copy of the src tree (temporary for naming reasons only)
openshot_copy_path = os.path.join(PATH, "openshot_qt")
if os.path.exists(os.path.join(PATH, "src")):
    print("Copying modules to openshot_qt directory: %s" % openshot_copy_path)
    # Only make a copy if the SRC directory is present (otherwise ignore this)
    copytree(os.path.join(PATH, "src"), openshot_copy_path, dirs_exist_ok=True)

    # Make a copy of the launch.py script (to name it more appropriately)
    copy(os.path.join(PATH, "src", "launch.py"), os.path.join(PATH, "openshot_qt", "launch-zenvi"))

if os.path.exists(openshot_copy_path):
    # Append path to system path
    sys.path.append(openshot_copy_path)
    print("Loaded modules from openshot_qt directory: %s" % openshot_copy_path)

# Detect artifact folder (if any)
artifact_path = os.path.join(PATH, "build", "install-x64")
if not os.path.exists(artifact_path):
    artifact_path = os.path.join(PATH, "build", "install-x86")
if not os.path.exists(artifact_path):
    # Default to user install path
    artifact_path = ""

# Append possible build server paths
if artifact_path:
    sys.path.insert(0, os.path.join(artifact_path, "lib"))
    sys.path.insert(0, os.path.join(artifact_path, "bin"))

print("Importing OpenShot freeze metadata modules", flush=True)
try:
    from classes import info
    print("Imported classes.info", flush=True)
    from classes.logger import log
    print("Imported classes.logger", flush=True)
    from classes.openshot_import_diag import (
        compile_bundled_sources,
        prune_bundled_sources,
        write_bundle_manifest,
    )
except BaseException:
    import traceback
    traceback.print_exc()
    raise
log.info("Execution path: %s" % os.path.abspath(__file__))
log.info("Artifact path detected and added to sys.path: %s" % artifact_path)

# Find files matching patterns
def find_files(directory, patterns):
    """ Recursively find all files in a folder tree """
    for root, dirs, files in os.walk(directory):
        for basename in files:
            if ".pyc" not in basename and "__pycache__" not in basename:
                for pattern in patterns:
                    if fnmatch.fnmatch(basename, pattern):
                        filename = os.path.join(root, basename)
                        yield filename


def find_windows_imports(binary_path):
    """Return DLL imports reported by objdump for a Windows binary."""
    binary_path = os.path.abspath(binary_path)
    if not os.path.isfile(binary_path):
        log.warning("Unable to inspect Windows DLL imports for missing file: %s", binary_path)
        return None
    if "\x00" in binary_path:
        log.warning("Unable to inspect Windows DLL imports for invalid path")
        return None

    log.info("Inspecting Windows DLL imports: %s", binary_path)
    try:
        output = subprocess.check_output(  # nosec B603,B607 - fixed tool, validated file path, no shell.
            ["objdump", "-p", "--", binary_path],
            stderr=subprocess.STDOUT,
            universal_newlines=True,
        )
    except (OSError, subprocess.CalledProcessError) as ex:
        log.warning("Unable to inspect Windows DLL imports for %s: %s", binary_path, ex)
        return None

    imports = []
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("DLL Name:"):
            imports.append(line.split(":", 1)[1].strip())

    log.info("Found %s imported DLLs in %s", len(imports), binary_path)
    for dll_name in imports:
        log.info("  imports: %s", dll_name)
    return imports


def find_windows_opencv_dlls(opencv_root=None, opencv_dll_dir=None):
    """Return OpenCV DLLs available in the configured Windows OpenCV install."""
    opencv_bin_paths = []
    if opencv_dll_dir:
        opencv_bin_paths.append(opencv_dll_dir)
    if opencv_root:
        opencv_bin_paths.extend([
            os.path.join(opencv_root, "bin"),
            os.path.join(opencv_root, "x64", "mingw", "bin"),
        ])

    opencv_dlls = []
    for opencv_bin_path in opencv_bin_paths:
        found_dlls = list(find_files(opencv_bin_path, ["*opencv*.dll"]))
        log.info(
            "Found %s Windows OpenCV DLLs in candidate path: %s",
            len(found_dlls), opencv_bin_path
        )
        opencv_dlls.extend(found_dlls)

    if not opencv_dlls and opencv_root:
        log.warning("No Windows OpenCV runtime DLLs found in known bin paths: %s", opencv_bin_paths)
        log.info("Searching Windows OpenCV prefix for runtime DLLs: %s", opencv_root)
        opencv_dlls = list(find_files(opencv_root, ["*opencv*.dll"]))

    dll_by_name = {}
    for dll_path in opencv_dlls:
        dll_name = os.path.basename(dll_path).lower()
        if dll_name in dll_by_name:
            log.info("Ignoring duplicate Windows OpenCV DLL candidate: %s", dll_path)
            continue
        dll_by_name[dll_name] = dll_path
        log.info("Available Windows OpenCV DLL: %s", dll_path)
    return dll_by_name


def find_required_windows_opencv_dlls(seed_binaries, opencv_dlls_by_name):
    """Walk the OpenCV DLL import closure needed by seed Windows binaries."""
    required_dlls = {}
    inspected_binaries = set()
    pending_binaries = list(seed_binaries)

    log.info("Resolving Windows OpenCV DLL dependency closure")
    for seed_binary in seed_binaries:
        log.info("  seed binary: %s", seed_binary)

    while pending_binaries:
        binary_path = pending_binaries.pop(0)
        normalized_binary_path = os.path.normcase(os.path.abspath(binary_path))
        if normalized_binary_path in inspected_binaries:
            continue
        inspected_binaries.add(normalized_binary_path)

        imported_dlls = find_windows_imports(binary_path)
        if imported_dlls is None:
            return None

        for imported_dll in imported_dlls:
            imported_name = imported_dll.lower()
            if "opencv" not in imported_name:
                continue

            resolved_path = opencv_dlls_by_name.get(imported_name)
            if not resolved_path:
                log.warning("Imported OpenCV DLL was not found in configured OpenCV paths: %s", imported_dll)
                continue

            if imported_name not in required_dlls:
                required_dlls[imported_name] = resolved_path
                pending_binaries.append(resolved_path)
                log.info("Required Windows OpenCV DLL: %s -> %s", imported_dll, resolved_path)

    return [required_dlls[name] for name in sorted(required_dlls)]


def should_package_source_file(filename):
    """Return True when a copied openshot_qt source file is needed at runtime."""
    rel_path = os.path.relpath(filename, start=openshot_copy_path)
    rel_parts = rel_path.split(os.sep)

    if rel_parts[0] != "language":
        return True

    basename = rel_parts[-1]

    # The compiled Qt resource module is the runtime source of OpenShot translations.
    if basename in {"__init__.py", "openshot_lang.py"}:
        return True

    # Keep packaged Qt translations for native Qt dialogs/widgets.
    if basename.endswith(".qm") and (basename.startswith("qt_") or basename.startswith("qtbase_")):
        return True

    # Everything else in src/language is build-time/test-time content or loose duplicate
    # translations that are already embedded into openshot_lang.py.
    return False

# GUI applications require a different base on Windows
iconFile = "zenvi"
base = None
src_files = []
external_so_files = []
build_options = {}
build_exe_options = {}
exe_name = info.NAME

# Copy QT translations to local folder (to be packaged)
# Skipped on macOS CI builds (translations are optional; reduces build time/size).
qt_local_path = os.path.join(PATH, "openshot_qt", "language")
qt_system_path = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
log.info("Qt local translation files path: %s" % qt_local_path)
log.info("Qt system translation files path: %s" % qt_system_path)
_skip_translations = sys.platform == "darwin" and os.getenv("CI")
if os.path.exists(qt_system_path) and not _skip_translations:
    # Create local QT translation folder (if needed)
    if not os.path.exists(qt_local_path):
        os.mkdir(qt_local_path)
    # Loop through QT translation files and copy them
    for file in os.listdir(qt_system_path):
        # Copy QT translation files
        if (file.startswith("qt_") or file.startswith("qtbase_")) and file.endswith(".qm"):
            log.info("Qt system translation, copied: %s" % file)
            shutil.copyfile(os.path.join(qt_system_path, file), os.path.join(qt_local_path, file))
elif _skip_translations:
    log.info("Qt translations skipped (macOS CI build)")

# Copy git log files into src/settings files (if found)
version_info = {}
if artifact_path:
    share_path = os.path.join(artifact_path, "share")
    log.info("Copy share path to settings: %s" % share_path)
    if os.path.exists(share_path):
        for git_log_filename in os.listdir(share_path):
            git_log_filepath = os.path.join(share_path, git_log_filename)
            if os.path.isfile(git_log_filepath):
                src_files.append((git_log_filepath, "settings/%s" % git_log_filename))
                if os.path.splitext(git_log_filepath)[1] == ".env":
                    # No extension, parse version info
                    version_info.update(parse_version_info(git_log_filepath))

# If version info found (create src/settings/version.json file)
if version_info:
    # Calculate build name from version info
    version_info["build_name"] = parse_build_name(version_info, git_branch_name)
    version_path = os.path.join(openshot_copy_path, "settings", "version.json")
    with open(version_path, "w") as f:
        f.write(json.dumps(version_info, indent=4))

if sys.platform == "win32":
    # cx_Freeze 8+ uses cross-platform base names ("gui", "console"). Older releases
    # expect Win32GUI / None (see https://github.com/marcelotduarte/cx_Freeze/issues/3184).
    import cx_Freeze as _cx_freeze
    _cx_major = int(str(_cx_freeze.__version__).split(".")[0])
    if _cx_major >= 8:
        base = "gui"
        _cli_base = "console"
    else:
        base = "Win32GUI"
        _cli_base = None
    extra_exe = {"base": _cli_base, "name": exe_name + "-cli.exe"}
    build_exe_options["include_msvcr"] = True
    exe_name += ".exe"

    # Append Windows ICON file
    iconFile += ".ico"
    _zenvi_ico = os.path.join(PATH, "xdg", "zenvi.ico")
    if os.path.isfile(_zenvi_ico):
        src_files.append((_zenvi_ico, "zenvi.ico"))
        src_files.append((_zenvi_ico, os.path.join("lib", "xdg", "zenvi.ico")))

    # Append some additional files for Windows (this is a debug launcher)
    src_files.append((os.path.join(PATH, "installer", "launch-win.bat"), "launch-win.bat"))

    # Add additional package
    python_packages.extend([
        "idna",
        "OpenGL",
        # mcp.os.win32.utilities imports these unguarded on win32
        "pywintypes",
        "win32api",
        "win32con",
        "win32job",
    ])

    # Manually add BABL extensions (used in ChromaKey effect) - these are loaded at runtime,
    # and thus cx_freeze is not able to detect them
    MSYSTEM = os.getenv('MSYSTEM', "MINGW64").lower()
    babl_ext_path = "c:/msys64/%s/lib/babl-0.1/" % MSYSTEM
    for filename in find_files(babl_ext_path, ["*.dll"]):
        src_files.append((filename, os.path.join("lib", "babl-ext", os.path.relpath(filename, start=babl_ext_path))))

    # libopenshot's Python extension links directly to the OpenCV runtime DLLs.
    # Resolve the OpenCV dependency closure from the explicit CI/toolchain
    # OpenCV path so we don't package stale pacman DLLs or every contrib DLL.
    opencv_root = os.getenv("OPENCV_ROOT")
    opencv_dll_dir = os.getenv("OPENCV_DLL_DIR")
    if opencv_root or opencv_dll_dir:
        opencv_dlls_by_name = find_windows_opencv_dlls(opencv_root, opencv_dll_dir)
        seed_binaries = []
        seed_binaries.extend(glob.glob(os.path.join(PATH, "_openshot*.pyd")))
        if artifact_path:
            seed_binaries.extend(glob.glob(os.path.join(artifact_path, "python", "_openshot*.pyd")))
            seed_binaries.extend(glob.glob(os.path.join(artifact_path, "bin", "*openshot*.dll")))
        seed_binaries = sorted(set(path for path in seed_binaries if os.path.exists(path)))

        if opencv_dlls_by_name and seed_binaries:
            opencv_runtime_dlls = find_required_windows_opencv_dlls(seed_binaries, opencv_dlls_by_name)
            if opencv_runtime_dlls is None:
                log.warning("Falling back to packaging all discovered Windows OpenCV DLLs")
                opencv_runtime_dlls = list(opencv_dlls_by_name.values())
            elif not opencv_runtime_dlls:
                log.warning("No OpenCV imports were discovered from seed binaries; packaging all discovered Windows OpenCV DLLs")
                opencv_runtime_dlls = list(opencv_dlls_by_name.values())
        else:
            if not opencv_dlls_by_name:
                log.warning("No Windows OpenCV runtime DLLs found for OpenCV root: %s", opencv_root)
            if not seed_binaries:
                log.warning("No Windows OpenCV dependency seed binaries found")
            opencv_runtime_dlls = list(opencv_dlls_by_name.values())

        if opencv_runtime_dlls:
            for dll_path in sorted(set(opencv_runtime_dlls)):
                log.info("Adding Windows OpenCV runtime DLL: %s", dll_path)
                src_files.append((dll_path, os.path.basename(dll_path)))
        else:
            log.warning("No Windows OpenCV runtime DLLs found for OpenCV root: %s", opencv_root)
    else:
        log.warning("OPENCV_ROOT is not set; Windows OpenCV runtime DLLs will rely on cx_Freeze detection.")

    # Add the Qt image codec runtime DLLs to the app root, since Windows does not search
    # lib/PyQt5 when loading dependencies for imageformat plugins from imageformats/.
    mingw_bin_path = "c:/msys64/%s/bin" % MSYSTEM
    imageformat_runtime_dlls = [
        "libjpeg-8.dll",
        "libjasper-4.dll",
        "libtiff-5.dll",
        "libwebp-7.dll",
        "libwebpdemux-2.dll",
        "libwebpmux-3.dll",
        "liblzma-5.dll",
        "libdeflate.dll",
        "zlib1.dll",
    ]
    for dll_name in imageformat_runtime_dlls:
        dll_path = os.path.join(mingw_bin_path, dll_name)
        if os.path.exists(dll_path):
            src_files.append((dll_path, dll_name))
        else:
            log.warning("Missing optional Windows imageformat runtime DLL: %s", dll_path)

    # Append all source files
    # Append all source files under lib/ (cx_Freeze 7.2+ puts modules there;
    # info.PATH resolves to lib/ so data files must be co-located)
    src_files.append((os.path.join(PATH, "installer", "qt.conf"), "qt.conf"))
    for filename in find_files("openshot_qt", ["*"]):
        src_files.append((filename, os.path.join("lib", os.path.relpath(filename, start=openshot_copy_path))))

elif sys.platform == "linux":
    # Add OpenGL package so cx_Freeze bundles PyOpenGL platform modules (glx, null, etc.)
    python_packages.append("OpenGL")

    # Find libopenshot.so path (GitLab copies artifacts into local build/install folder)
    libopenshot_path = os.path.join(PATH, "build", "install-x64", "lib")
    if not os.path.exists(libopenshot_path):
        libopenshot_path = os.path.join(PATH, "build", "install-x86", "lib")
    if not os.path.exists(libopenshot_path):
        # Default to user install path
        libopenshot_path = "/usr/local/lib"
    if not os.path.exists(os.path.join(libopenshot_path, "libopenshot.so")):
        # PPA installs place libopenshot.so under the arch-qualified lib dir
        _archlib_candidate = ARCHLIB.rstrip("/")
        if os.path.exists(os.path.join(_archlib_candidate, "libopenshot.so")):
            libopenshot_path = _archlib_candidate

    # Find all related SO files
    for filename in find_files(libopenshot_path, ["*openshot*.so*"]):
        if '_' in filename or filename.count(".") == 2:
            external_so_files.append((filename, os.path.relpath(filename, start=libopenshot_path)))

    # Add libresvg (if found)
    resvg_path = "/usr/lib/libresvg.so"
    if os.path.exists(resvg_path):
        external_so_files.append((resvg_path, os.path.basename(resvg_path)))

    # Add QtWebEngineProcess (if found)
    web_process_path = ARCHLIB + "qt5/libexec/QtWebEngineProcess"
    if os.path.exists(web_process_path):
        external_so_files.append(
            (web_process_path, os.path.basename(web_process_path)))

    # Add QtWebEngineProcess Resources & Local
    qt5_path = "/usr/share/qt5/"
    for filename in find_files(os.path.join(qt5_path, "resources"), ["*"]):
        external_so_files.append((filename, os.path.relpath(filename, start=qt5_path)))
    for filename in find_files(os.path.join(qt5_path, "translations", "qtwebengine_locales"), ["*"]):
        external_so_files.append((filename, os.path.relpath(filename, start=qt5_path)))

    # Add Qt xcbglintegrations plugin
    xcbgl_path = ARCHLIB + "qt5/"
    for filename in find_files(os.path.join(xcbgl_path, "plugins", "xcbglintegrations"), ["*"]):
        external_so_files.append((filename, os.path.relpath(filename, start=xcbgl_path)))

    # Add libsoftokn3
    nss_path = ARCHLIB + "nss/"
    for filename in find_files(nss_path, ["*"]):
        external_so_files.append((filename, os.path.basename(filename)))

    # Manually add BABL extensions (used in ChromaKey effect) - these are loaded at runtime,
    # and thus cx_freeze is not able to detect them
    babl_ext_path = ARCHLIB + "babl-0.1/"
    for filename in find_files(babl_ext_path, ["*.so"]):
        src_files.append((filename, os.path.join("lib", "babl-ext", os.path.relpath(filename, start=babl_ext_path))))

    # Append Linux ICON file
    iconFile += ".svg"
    src_files.append((os.path.join(PATH, "xdg", iconFile), iconFile))

    # Shorten name (since RPM can't have spaces)
    info.PRODUCT_NAME = "zenvi"

    # Add custom launcher script for frozen linux version
    src_files.append((os.path.join(PATH, "installer", "launch-linux.sh"), "launch-linux.sh"))

    # Get a list of all openshot.so dependencies (scan these libraries for their dependencies)
    qt_mod_files = []
    from importlib import import_module
    for submod in ['Qt', 'QtSvg', 'QtWidgets', 'QtCore', 'QtGui', 'QtDBus']:
        mod_name = "{}.{}".format(QT_BINDING_PACKAGE, submod)
        mod = import_module(mod_name)
        qt_mod_files.append(inspect.getfile(mod))
    # Optional additions
    for mod_name in [
            '{}.QtWebEngine'.format(QT_BINDING_PACKAGE),
            '{}.QtWebEngineWidgets'.format(QT_BINDING_PACKAGE),
            '{}.QtWebKit'.format(QT_BINDING_PACKAGE),
            '{}.QtWebKitWidgets'.format(QT_BINDING_PACKAGE),
            ]:
        try:
            mod = import_module(mod_name)
            qt_mod_files.append(inspect.getfile(mod))
        except ImportError as ex:
            log.warning("Skipping {}: {}".format(mod_name, ex))

    lib_list = qt_mod_files
    try:
        import _ssl
        lib_list.append(inspect.getfile(_ssl))
    except Exception as ex:
        log.warning("Skipping _ssl module: %s", ex)
    for lib_name in [
            os.path.join(libopenshot_path, "libopenshot.so"),
            "/usr/local/lib/libresvg.so",
            ARCHLIB + "qt5/plugins/platforms/libqxcb.so"
            ]:
        if os.path.exists(lib_name):
            lib_list.append(lib_name)

    system_libs_to_skip = {
        "libdl.so.2",
        "librt.so.1",
        "libpthread.so.0",
        "libc.so.6",
        "libstdc++.so.6",
        "libGL.so.1",
        "libxcb.so.1",
        "libX11.so.6",
        "libX11-xcb.so.1",
        "libasound.so.2",
        "libgcc_s.so.1",
        "libICE.so.6",
        "libp11-kit.so.0",
        "libSM.so.6",
        "libm.so.6",
        "libdrm.so.2",
        "libfreetype.so.6",
        "libfontconfig.so.1",
        "libharfbuzz.so.0",
    }

    # Driver/system libs detected inside the AppImage; keep them shared with the host OS.
    # PipeWire must also stay host-provided: it loads host modules/plugins, and bundling
    # libpipewire can mix incompatible AppImage and host PipeWire components at runtime.
    appimage_driver_libs = {
        "libGLdispatch.so.0",
        "libGLX.so.0",
        "libva-drm.so.2",
        "libva-x11.so.2",
        "libva.so.2",
        "libvdpau.so.1",
        "libsystemd.so.0",
        "libdbus-1.so.3",
        "libblkid.so.1",
        "libmount.so.1",
        "libuuid.so.1",
        "libresolv.so.2",
        "libXau.so.6",
        "libXdmcp.so.6",
        "libpipewire-0.3.so.0",
        "libspa-0.2.so",
    }
    system_libs_to_skip.update(appimage_driver_libs)

    include_override_libs = {
        "libgcrypt.so.11",
        "libQt5DBus.so.5",
        "libpng12.so.0",
        "libbz2.so.1.0",
        "libqxcb.so",
        "libxcb-xinerama.so.0",
        "libpcre.so.3",
        "libselinux.so.1",  # required for Arch/Manjaro
        "libssl.so.1.1",
        "libcrypto.so.1.1",
        "libssl.so.3",
        "libcrypto.so.3",
    }

    import subprocess
    for library in lib_list:
        p = subprocess.Popen(["ldd", library], stdout=subprocess.PIPE)
        out, err = p.communicate()
        depends = str(out).replace("\\t", "").replace("\\n", "\n").replace("\'", "").split("\n")

        # Loop through each line of output (which outputs dependencies - one per line)
        for line in depends:
            log.info("ldd raw line: %s" % line)
            lineparts = line.split("=>")
            libname = lineparts[0].strip()

            if len(lineparts) <= 1:
                continue

            libdetails = lineparts[1].strip()
            libdetailsparts = libdetails.split("(")

            if len(libdetailsparts) <= 1:
                continue

            # Determine if dependency is usr installed (or system installed)
            # Or if the dependency matches one of the following exceptions
            # And ignore paths that start with /lib
            libpath = libdetailsparts[0].strip()
            libpath_file = os.path.basename(libpath)
            log.info("libpath: %s, libpath_file: %s" % (libpath, libpath_file))

            include_override = libpath_file in include_override_libs and libpath_file not in system_libs_to_skip
            if ((libpath
                and os.path.exists(libpath)
                and "libnvidia-glcore.so" not in libpath
                and libpath_file not in system_libs_to_skip)
               ) or include_override:
                external_so_files.append((libpath, libpath_file))
            else:
                log.info("Skipping external library: %s" % libpath)

    # Append all source files under lib/ (cx_Freeze 7.2+ puts modules there;
    # info.PATH resolves to lib/ so data files must be co-located)
    src_files.append((os.path.join(PATH, "installer", "qt.conf"), "qt.conf"))
    for filename in find_files("openshot_qt", ["*"]):
        src_files.append((filename, os.path.join("lib", os.path.relpath(filename, start=openshot_copy_path))))

elif sys.platform == "darwin":
    # Add OpenGL package so cx_Freeze bundles PyOpenGL platform modules (darwin, etc.)
    python_packages.append("OpenGL")

    # Copy Mac specific files that cx_Freeze misses
    # Add libresvg (if found)
    resvg_path = "/usr/local/lib/librsvg-2.dylib"
    if os.path.exists(resvg_path):
        external_so_files.append((resvg_path, resvg_path.replace("/usr/local/lib/", "")))

    opencv_root = os.getenv("OPENCV_ROOT")
    if opencv_root:
        opencv_lib_path = os.getenv("OPENCV_FREEZE_LIB_PATH") or os.path.join(opencv_root, "lib")
        build_exe_options.setdefault("bin_path_includes", []).append(opencv_lib_path)
        opencv_runtime_libs = list(find_files(opencv_lib_path, ["*.dylib"]))
        if opencv_runtime_libs:
            for dylib_path in opencv_runtime_libs:
                log.info("Adding macOS OpenCV runtime library: %s", dylib_path)
                external_so_files.append((dylib_path, os.path.basename(dylib_path)))
        else:
            log.warning("No macOS OpenCV runtime libraries found in: %s", opencv_lib_path)
    else:
        log.warning("OPENCV_ROOT is not set; macOS OpenCV runtime libraries will rely on cx_Freeze detection.")

    # Copy openshot.py Python bindings
    src_files.append((os.path.join(PATH, "installer", "launch-mac"), "launch-mac"))

    # Append Mac ICON file (.icns format required for macOS app bundles)
    # Use the full path to the .icns file; override iconFile to an absolute path
    iconFile = os.path.join(PATH, "installer", "zenvi.icns")
    src_files.append((iconFile, "icon.icns"))

    # Add QtWebEngineProcess / resources if found.
    #
    # NOTE: The historical OpenShot build scripts used a hard-coded Qt install path.
    # GitHub hosted runners (and pip-installed PyQt) do not use that layout.
    # We locate paths dynamically and include them only when present.
    qt_prefix = QLibraryInfo.location(QLibraryInfo.PrefixPath)
    qt_plugins_path = QLibraryInfo.location(QLibraryInfo.PluginsPath)
    qt_libexec_path = QLibraryInfo.location(QLibraryInfo.LibraryExecutablesPath)

    # Candidate QtWebEngineProcess paths (Qt on macOS often ships this as a .app helper)
    web_process_candidates = [
        os.path.join(qt_libexec_path, "QtWebEngineProcess"),
        os.path.join(qt_libexec_path, "QtWebEngineProcess.app", "Contents", "MacOS", "QtWebEngineProcess"),
    ]
    for web_process_path in web_process_candidates:
        if web_process_path and os.path.exists(web_process_path):
            external_so_files.append((web_process_path, os.path.basename(web_process_path)))
            break

    # Candidate locales/resources locations
    qtwebengine_locales_candidates = [
        os.path.join(qt_prefix, "resources", "qtwebengine_locales"),
        os.path.join(qt_prefix, "translations", "qtwebengine_locales"),
        os.path.join(qt_prefix, "qtwebengine_locales"),
    ]
    for locales_dir in qtwebengine_locales_candidates:
        if locales_dir and os.path.isdir(locales_dir):
            for filename in find_files(locales_dir, ["*"]):
                external_so_files.append((filename, os.path.join("qtwebengine_locales", os.path.relpath(filename, start=locales_dir))))
            break

    # Bundle libopenshot and libopenshot-audio dylibs (built from source on CI)
    _libopenshot_install = os.getenv("ZENVI_OPENSHOT_INSTALL", "")
    _dylib_search_dirs = []
    if _libopenshot_install:
        _dylib_search_dirs.append(os.path.join(_libopenshot_install, "lib"))
    _dylib_search_dirs.extend(["/usr/local/lib", "/opt/homebrew/lib"])
    for _dylib_name in ["libopenshot.dylib", "libopenshot-audio.dylib"]:
        for _lib_dir in _dylib_search_dirs:
            _full_path = os.path.join(_lib_dir, _dylib_name)
            if os.path.exists(_full_path):
                log.info(f"Bundling {_dylib_name} from {_lib_dir}")
                external_so_files.append((_full_path, _dylib_name))
                break
        else:
            log.warning(f"WARNING: {_dylib_name} not found in any search directory — openshot may not work in frozen build")

    # OpenCV runtime for libopenshot >= 1.0 built with ENABLE_OPENCV (Tracker,
    # Object Detector, Stabilizer). Release CI stages the dylibs with
    # installer/fix_opencv_rpath.py and exports OPENCV_FREEZE_LIB_PATH; without
    # it, fall back to <OPENCV_ROOT>/lib. Unset means "rely on cx_Freeze's own
    # dependency scan", which is what pre-1.0 builds without OpenCV did.
    _opencv_root = os.getenv("OPENCV_ROOT", "")
    _opencv_lib_path = os.getenv("OPENCV_FREEZE_LIB_PATH", "") or (
        os.path.join(_opencv_root, "lib") if _opencv_root else "")
    if _opencv_lib_path:
        if os.path.isdir(_opencv_lib_path):
            build_exe_options.setdefault("bin_path_includes", []).append(_opencv_lib_path)
            _opencv_dylibs = list(find_files(_opencv_lib_path, ["*.dylib"]))
            for _dylib_path in _opencv_dylibs:
                log.info(f"Bundling OpenCV runtime library {_dylib_path}")
                external_so_files.append((_dylib_path, os.path.basename(_dylib_path)))
            if not _opencv_dylibs:
                log.warning(f"WARNING: no OpenCV dylibs found in {_opencv_lib_path}")
        else:
            log.warning(f"WARNING: OpenCV library path does not exist: {_opencv_lib_path}")

    # Manually add BABL extensions (used in ChromaKey effect) - these are loaded at runtime,
    # and thus cx_freeze is not able to detect them
    babl_ext_path = "/usr/local/lib/babl-0.1"
    for filename in find_files(babl_ext_path, ["*.dylib"]):
        src_files.append((filename, os.path.join("lib", "babl-ext", os.path.relpath(filename, start=babl_ext_path))))

    # Include a minimal set of Qt plugins when available (platform + imageformats)
    if qt_plugins_path and os.path.isdir(qt_plugins_path):
        for filename in find_files(qt_plugins_path, ["*"]):
            relative_filepath = os.path.relpath(filename, start=qt_plugins_path)
            plugin_name = os.path.dirname(relative_filepath)
            if plugin_name in ["imageformats", "platforms"]:
                external_so_files.append((filename, os.path.join("plugins", relative_filepath)))

    # Append all source files
    src_files.append((os.path.join(PATH, "installer", "qt.conf"), "qt.conf"))
    for filename in find_files("openshot_qt", ["*"]):
        src_files.append((filename, os.path.join("lib", os.path.relpath(filename, start=openshot_copy_path))))

    # Exclude gif library which crashes on Mac, and system/Homebrew libs not present on CI runners
    build_exe_options["bin_excludes"] = [
        "/System/Library/Frameworks/ImageIO.framework/Versions/A/Resources/libGIF.dylib",
        "/usr/local/opt/giflib/lib/libgif.dylib",
        "/usr/local/opt/tesseract/lib/libtesseract.4.dylib",
        "/usr/local/opt/leptonica/lib/liblept.5.dylib",
        # PostgreSQL client library — not installed on CI runners (arm64 Homebrew paths)
        "/opt/homebrew/opt/postgresql@15/lib/libpq.5.dylib",
        "/opt/homebrew/opt/postgresql@14/lib/libpq.5.dylib",
        "/opt/homebrew/opt/postgresql@16/lib/libpq.5.dylib",
        "/opt/homebrew/lib/libpq.5.dylib",
        # Basename pattern — catches libpq regardless of Homebrew prefix
        "libpq.5.dylib",
        "libpq.dylib",
    ]

# Dependencies are automatically detected, but it might need fine tuning.
for _env_leaf in (".env", ".env.production"):
    _env_src = os.path.join(PATH, _env_leaf)
    if os.path.exists(_env_src):
        src_files.append((_env_src, _env_leaf))

# Dot-prefixed names are sometimes dropped by toolchains; duplicate under non-dot names.
_env_prod = os.path.join(PATH, ".env.production")
if os.path.exists(_env_prod):
    src_files.append((_env_prod, "zenvi.production.env"))
_env_local = os.path.join(PATH, ".env")
if os.path.exists(_env_local):
    src_files.append((_env_local, "zenvi.local.env"))

build_exe_options["packages"] = python_packages
build_exe_options["include_files"] = src_files + external_so_files
build_exe_options["includes"] = python_modules
# Pack verified pure-Python stdlib and dependency packages into library.zip to
# eliminate >1,000 loose NTFS file opens (and Defender scans) on Windows startup
# while keeping native/data-file packages unpacked on disk.
build_exe_options["zip_include_packages"] = [
    "encodings",
    "collections",
    "email",
    "http",
    "html",
    "importlib",
    "json",
    "logging",
    "multiprocessing",
    "urllib",
    "xml",
    "asyncio",
    "concurrent",
    "re",
    "idna",
    "urllib3",
    "requests",
    "httpx",
    "httpcore",
    "anyio",
    "sniffio",
    "starlette",
    "uvicorn",
    "h11",
    "sentry_sdk",
    "websocket",
]
build_exe_options["zip_exclude_packages"] = "*"
build_exe_options["excludes"] = ["distutils",
                                 "setuptools",
                                 "tkinter",
                                 "pydoc_data",
                                 "pycparser",
                                 "pkg_resources",
                                 "{}.QtQml".format(QT_BINDING_PACKAGE),
                                 "{}.QtQuick".format(QT_BINDING_PACKAGE),
                                 "{}.QtQuickWidgets".format(QT_BINDING_PACKAGE)]
if sys.platform == "darwin":
    # sentry_sdk.integrations.django must NOT be excluded — sentry's DEFAULT_INTEGRATIONS
    # auto-imports it via importlib at runtime and crashes with ModuleNotFoundError when
    # it is absent from the frozen bundle. The module handles missing Django gracefully.
    pass

# Set options
build_options["build_exe"] = build_exe_options

# Define launcher executable to create
# On macOS iconFile was set to a full absolute path (installer/zenvi.icns).
# On other platforms it is a bare filename resolved relative to xdg/.
if sys.platform == "darwin":
    _icon_path = iconFile
else:
    _icon_path = os.path.join(PATH, "xdg", iconFile)

exes = [Executable("openshot_qt/launch.py",
                   base=base,
                   icon=_icon_path,
                   shortcut_name="%s" % info.PRODUCT_NAME,
                   shortcut_dir="ProgramMenuFolder",
                   target_name=exe_name,
                   copyright=info.COPYRIGHT)]

try:
    # Include extra launcher configuration, if defined
    exes.append(Executable("openshot_qt/launch.py",
                base=extra_exe['base'],
                icon=_icon_path,
                target_name=extra_exe['name'],
                copyright=info.COPYRIGHT))
except NameError:
    pass

# Create distutils setup object
setup(name=info.PRODUCT_NAME,
      version=info.VERSION,
      description=info.DESCRIPTION,
      author=info.COMPANY_NAME,
      options=build_options,
      executables=exes)


# Remove temporary folder (if SRC folder present)
if os.path.exists(os.path.join(PATH, "src")):
    rmtree(openshot_copy_path, True)

# Copy openshot bindings into frozen lib/ (post-build, bypassing cx_Freeze).
# This is done for all platforms because cx_Freeze cannot reliably handle
# _openshot (native C++ deps prevent ModuleFinder from importing it).
build_path = os.path.join(PATH, "build")
for frozen_path in os.listdir(build_path):
    if frozen_path.startswith("exe"):
        lib_dir = os.path.join(build_path, frozen_path, "lib")
        if os.path.isdir(lib_dir):
            for _src, _basename in _openshot_src_files:
                # Skip __init__.py — cx_Freeze already places openshot/__init__.py
                # in lib/openshot/. Copying it again as lib/__init__.py would
                # incorrectly mark the lib/ directory itself as a Python package.
                if _basename == "__init__.py":
                    continue
                _dst = os.path.join(lib_dir, _basename)
                log.info("Post-build openshot copy: %s -> %s" % (_src, _dst))
                shutil.copy2(_src, _dst)

# Frozen Windows: Gemini indexing shells out to ffmpeg.exe (libav* DLLs are not enough).
if sys.platform == "win32":
    _ff_names = ("ffmpeg.exe", "ffprobe.exe")
    _ff_src_dirs = []
    _which_ff = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if _which_ff:
        _ff_src_dirs.append(os.path.dirname(_which_ff))
    for _env_dir in (
        os.environ.get("ZENVI_OPENSHOT_PYROOT", ""),
        os.environ.get("ZENVI_OPENSHOT_BINDDIR", ""),
        os.environ.get("FFMPEG_BIN_DIR", ""),
    ):
        if _env_dir:
            _ff_src_dirs.append(_env_dir)
    _ff_src_dirs.extend([
        r"C:\msys64\ucrt64\bin",
        r"C:\msys64\mingw64\bin",
        "/ucrt64/bin",
        "/mingw64/bin",
    ])
    for frozen_path in os.listdir(build_path):
        if not frozen_path.startswith("exe"):
            continue
        lib_dir = os.path.join(build_path, frozen_path, "lib")
        if not os.path.isdir(lib_dir):
            continue
        for _name in _ff_names:
            _dst = os.path.join(lib_dir, _name)
            if os.path.isfile(_dst):
                continue
            for _src_dir in _ff_src_dirs:
                _src = os.path.join(_src_dir, _name)
                if os.path.isfile(_src):
                    log.info("Post-build ffmpeg CLI copy: %s -> %s" % (_src, _dst))
                    shutil.copy2(_src, _dst)
                    break
            else:
                log.warning("WARNING: %s not found — Gemini indexing will fail in the frozen build" % _name)

    # Last Windows post-build step, so the list covers everything shipped. Pre-compile
    # lazily-imported app modules to sibling .pyc before pruning raw .py sources so
    # installed builds under read-only Program Files never re-parse .py on launch.
    for frozen_path in os.listdir(build_path):
        if frozen_path.startswith("exe") and os.path.isdir(os.path.join(build_path, frozen_path, "lib")):
            compiled = compile_bundled_sources(os.path.join(build_path, frozen_path))
            log.info("Pre-compiled %d bundled Python module(s) in %s" % (compiled, frozen_path))
            prune_bundled_sources(os.path.join(build_path, frozen_path))
            log.info("Wrote %s" % write_bundle_manifest(os.path.join(build_path, frozen_path)))

# Frozen macOS: indexing, transcription audio extraction and thumbnails shell out to
# the ffmpeg CLI, and the .app only carries the libav* dylibs libopenshot needs.
# installer/build-ffmpeg-cli.sh builds a self-contained ffmpeg/ffprobe (static, libx264)
# into build/ffmpeg-cli; classes/ffmpeg_cli.find_ffmpeg looks in <app>/lib first.
if sys.platform == "darwin":
    _mac_ff_dir = os.environ.get("ZENVI_FFMPEG_CLI_DIR") or os.path.join(PATH, "build", "ffmpeg-cli")
    for frozen_path in os.listdir(build_path):
        if not frozen_path.startswith("exe"):
            continue
        lib_dir = os.path.join(build_path, frozen_path, "lib")
        if not os.path.isdir(lib_dir):
            continue
        for _name in ("ffmpeg", "ffprobe"):
            _src = os.path.join(_mac_ff_dir, _name)
            _dst = os.path.join(lib_dir, _name)
            if os.path.isfile(_dst):
                continue
            if os.path.isfile(_src):
                log.info("Post-build ffmpeg CLI copy: %s -> %s" % (_src, _dst))
                shutil.copy2(_src, _dst)
            else:
                log.warning("WARNING: %s not found in %s - run installer/build-ffmpeg-cli.sh; "
                            "indexing needs the ffmpeg CLI in the frozen build" % (_name, _mac_ff_dir))

# Post-build: bundle shared library dependencies of _openshot and libopenshot.
# cx_Freeze's include_files silently drops many .so files, so we use ldd to
# find ALL deps of the bundled native libraries and copy them ourselves.
# This ensures the frozen build works on distros with different lib versions
# (e.g., building on 22.04, running on 24.04).
if sys.platform == "linux":
    import subprocess as _sp

    # Libraries we never bundle (core OS / driver libs the host must provide)
    _never_bundle = {
        "linux-vdso.so.1", "ld-linux-x86-64.so.2",
        "libc.so.6", "libm.so.6", "libdl.so.2", "librt.so.1",
        "libpthread.so.0", "libstdc++.so.6", "libgcc_s.so.1",
        "libGL.so.1", "libGLX.so.0", "libGLdispatch.so.0",
        "libX11.so.6", "libX11-xcb.so.1", "libxcb.so.1",
        "libdrm.so.2", "libasound.so.2",
    }

    for frozen_path in os.listdir(build_path):
        if not frozen_path.startswith("exe"):
            continue
        frozen_dir = os.path.join(build_path, frozen_path)
        # Collect all .so files in root and lib/ that we want to check
        _so_to_check = []
        for _so in glob.glob(os.path.join(frozen_dir, "libopenshot*.so*")):
            if os.path.isfile(_so) and not os.path.islink(_so):
                _so_to_check.append(_so)
        for _so in glob.glob(os.path.join(frozen_dir, "lib", "_openshot*.so")):
            _so_to_check.append(_so)

        _already = set(os.listdir(frozen_dir))  # files already at root
        _copied = 0
        for _so in _so_to_check:
            try:
                _proc = _sp.run(["ldd", _so], capture_output=True, text=True)
            except Exception:
                continue
            for _line in _proc.stdout.splitlines():
                if "=>" not in _line or "not found" in _line:
                    continue
                parts = _line.split("=>")
                if len(parts) < 2:
                    continue
                _dep_path = parts[1].strip().split("(")[0].strip()
                _dep_name = os.path.basename(_dep_path)
                if (not _dep_path or not os.path.exists(_dep_path)
                        or _dep_name in _never_bundle
                        or _dep_name in _already):
                    continue
                _dst = os.path.join(frozen_dir, _dep_name)
                log.info("Post-build dep copy: %s -> %s" % (_dep_path, _dst))
                shutil.copy2(_dep_path, _dst)
                _already.add(_dep_name)
                _copied += 1
        log.info("Post-build: copied %d shared library dependencies" % _copied)

# Fix a few things on the frozen folder(s)
if sys.platform == "darwin":
    # Mac issues with frozen folder and *.app folder
    # We need to rewrite many dependency paths and library IDs
    from installer.fix_qt5_rpath import *
    from installer.pin_opencv_dylibs import pin_opencv_dylibs
    # cx_Freeze keeps one copy per dylib name; make it the one OpenCV links
    # (a stale libtiff otherwise fails with "Symbol not found: _TIFFOpen...").
    for frozen_path in os.listdir(build_path):
        _frozen_dir = None
        if frozen_path.startswith("exe"):
            _frozen_dir = os.path.join(build_path, frozen_path)
        elif frozen_path.endswith(".app"):
            _frozen_dir = os.path.join(build_path, frozen_path, "Contents", "MacOS")
        if _frozen_dir:
            for changed in pin_opencv_dylibs(_frozen_dir):
                log.info("Pinned OpenCV dependency: %s", changed)
    for frozen_path in os.listdir(build_path):
            if frozen_path.startswith("exe"):
                fix_rpath(os.path.join(build_path, frozen_path))
            elif frozen_path.endswith(".app"):
                fix_rpath(os.path.join(build_path, frozen_path, "Contents", "MacOS"))
                print_min_versions(os.path.join(build_path, frozen_path, "Contents", "MacOS"))

elif sys.platform == "linux":
    # Linux issues with frozen folder
    # We need to remove some excess folders/files that are unneeded bloat
    for frozen_path in os.listdir(build_path):
            if frozen_path.startswith("exe"):
                paths = ["lib/openshot_qt/",
                         "lib/libopenshot*",
                         "translations/",
                         "locales/",
                         "libQt5WebKit.so.5"]
                for path in paths:
                    full_path = os.path.join(build_path, frozen_path, path)
                    for remove_path in glob.glob(full_path):
                        if os.path.isfile(remove_path):
                            log.info("Removing unneeded file: %s" % remove_path)
                            os.unlink(remove_path)
                        elif os.path.isdir(remove_path):
                            log.info("Removing unneeded folder: %s" % remove_path)
                            rmtree(remove_path)

# We need to remove some excess folders/files that are unneeded bloat
# All 3 OSes
for frozen_path in os.listdir(build_path):
        if frozen_path.startswith("exe"):
            paths = ["lib/babl-ext/libbabl-0.1-0.*",
                     "lib/babl-ext/libgcc_s_seh-1.*",
                     "lib/babl-ext/liblcms2-2.*",
                     "lib/babl-ext/libwinpthread-1.*",
                     "lib/babl-ext/msvcrt.*"]
            for path in paths:
                full_path = os.path.join(build_path, frozen_path, path)
                for remove_path in glob.glob(full_path):
                    if os.path.isfile(remove_path):
                        log.info("Removing unneeded file: %s" % remove_path)
                        os.unlink(remove_path)
