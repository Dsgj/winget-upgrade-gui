"""Tests for settings persistence: a damaged or hand-edited config.json must
never break the app, and a failed save must never damage the saved file."""

from __future__ import annotations

import json
import os

import pytest

import config


@pytest.fixture
def app_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    return tmp_path / config.APP_DIR_NAME


def write_raw_config(app_dir, data) -> None:
    app_dir.mkdir(parents=True, exist_ok=True)
    (app_dir / "config.json").write_text(json.dumps(data), encoding="utf-8")


def test_wrong_typed_values_fall_back_to_defaults(app_dir):
    write_raw_config(app_dir, {"appearance": 3, "skipped_ids": None})
    loaded = config.load_config()
    assert loaded["appearance"] == "dark"
    assert loaded["skipped_ids"] == []


def test_unknown_appearance_falls_back_to_default(app_dir):
    write_raw_config(app_dir, {"appearance": "neon"})
    assert config.load_config()["appearance"] == "dark"


def test_valid_values_are_kept(app_dir):
    write_raw_config(app_dir, {"appearance": "light", "skipped_ids": ["7zip.7zip"]})
    loaded = config.load_config()
    assert loaded["appearance"] == "light"
    assert loaded["skipped_ids"] == ["7zip.7zip"]


def test_invalid_skipped_ids_entries_are_dropped(app_dir):
    write_raw_config(app_dir, {"skipped_ids": ["7zip.7zip", 42, "", None, "Git.Git"]})
    assert config.load_config()["skipped_ids"] == ["7zip.7zip", "Git.Git"]


def test_non_utf8_config_falls_back_to_defaults(app_dir):
    # Saved as ANSI by a text editor: "ö" is a lone 0xF6 byte, invalid UTF-8.
    app_dir.mkdir(parents=True)
    (app_dir / "config.json").write_bytes(b'{"skipped_ids": ["Sp\xf6ket.App"]}')
    assert config.load_config()["skipped_ids"] == []


def test_config_saved_with_bom_is_read(app_dir):
    # Notepad's "UTF-8 with BOM" must not silently reset the user's settings.
    app_dir.mkdir(parents=True)
    (app_dir / "config.json").write_text('{"appearance": "light"}', encoding="utf-8-sig")
    assert config.load_config()["appearance"] == "light"


def test_unknown_keys_survive_a_round_trip(app_dir):
    # A newer app version may have written settings this one doesn't know.
    write_raw_config(app_dir, {"appearance": "light", "future_setting": {"a": 1}})
    config.save_config(config.load_config())
    assert config.load_config()["future_setting"] == {"a": 1}


def test_failed_save_keeps_previous_config(app_dir, monkeypatch):
    config.save_config({"appearance": "light", "skipped_ids": ["7zip.7zip"]})

    def failing_replace(src, dst):
        raise PermissionError("file is locked by another process")

    monkeypatch.setattr(os, "replace", failing_replace)
    config.save_config({"appearance": "dark", "skipped_ids": []})  # must not raise

    assert config.load_config()["skipped_ids"] == ["7zip.7zip"]
    assert [p.name for p in app_dir.iterdir()] == ["config.json"]  # no temp files left


def test_setup_logging_survives_unusable_app_dir(tmp_path, monkeypatch):
    # LOCALAPPDATA pointing at a file makes the app directory impossible to create.
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("", encoding="utf-8")
    monkeypatch.setenv("LOCALAPPDATA", str(blocker))
    config.setup_logging()  # must not raise
