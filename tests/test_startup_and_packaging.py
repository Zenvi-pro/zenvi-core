"""Tests for installed-app startup speed and Windows/cross-platform packaging optimizations."""

from __future__ import annotations

import ast
import os
import sys


def _repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_compile_bundled_sources_compiles_app_modules_and_skips_blender_scripts(tmp_path):
    from classes.openshot_import_diag import compile_bundled_sources, prune_bundled_sources

    lib = tmp_path / "lib"
    for rel, code in (
        ("classes/mod_a.py", "ANSWER = 42\n"),
        ("windows/win_b.py", "LABEL = 'ok'\n"),
        ("blender/scripts/title_tpl.py", "SCENE = 'cube'\n"),
    ):
        p = lib / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(code, encoding="utf-8")

    compiled = compile_bundled_sources(str(tmp_path))
    assert compiled == 2
    assert (lib / "classes" / "mod_a.pyc").is_file()
    assert (lib / "windows" / "win_b.pyc").is_file()
    # Blender executes its scripts as plain .py source text; do not compile/prune them
    assert not (lib / "blender" / "scripts" / "title_tpl.pyc").exists()

    prune_bundled_sources(str(tmp_path))
    assert os.listdir(lib / "classes") == ["mod_a.pyc"]
    assert os.listdir(lib / "windows") == ["win_b.pyc"]
    assert os.listdir(lib / "blender" / "scripts") == ["title_tpl.py"]


def test_freeze_compiles_sources_before_pruning_and_zips_pure_python_packages():
    freeze_path = os.path.join(_repo_root(), "freeze.py")
    with open(freeze_path, encoding="utf-8") as fh:
        src = fh.read()

    assert "zip_include_packages" in src
    assert "zip_exclude_packages" in src
    assert "compile_bundled_sources(" in src
    assert src.index("compile_bundled_sources(") < src.index("prune_bundled_sources(")


def test_launch_skips_pyopengl_preload_on_windows_and_macos():
    launch_path = os.path.join(_repo_root(), "src", "launch.py")
    with open(launch_path, encoding="utf-8") as fh:
        src = fh.read()
    tree = ast.parse(src)

    fn_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_should_preload_opengl"),
        None,
    )
    assert fn_node is not None, "launch.py should define _should_preload_opengl(platform_name)"
    ns: dict = {}
    exec(compile(ast.Module(body=[fn_node], type_ignores=[]), launch_path, "exec"), ns)
    fn = ns["_should_preload_opengl"]

    assert fn("win32") is False
    assert fn("darwin") is False
    assert fn("linux") is True


def test_launch_creates_startup_splash_for_frozen_gui_builds():
    launch_path = os.path.join(_repo_root(), "src", "launch.py")
    with open(launch_path, encoding="utf-8") as fh:
        src = fh.read()

    assert "def _show_startup_splash(" in src
    assert "splash.finish(" in src


def test_main_window_defers_secondary_models_out_of_init_models():
    mw_path = os.path.join(_repo_root(), "src", "windows", "main_window.py")
    with open(mw_path, encoding="utf-8") as fh:
        src = fh.read()

    start = src.index("def initModels(self):")
    end = src.index("def _on_files_search(self):", start)
    init_body = src[start:end]

    # FilesModel stays immediate (visible tab), but hidden tabs defer update_model()
    assert "self.files_model.update_model()" in init_body
    assert "self.transition_model.update_model()" not in init_body
    assert "self.effects_model.update_model()" not in init_body
    assert "self.emojis_model.update_model()" not in init_body
    assert "_populate_secondary_models" in init_body
    assert "def _populate_secondary_models(self):" in src
