from humanizer_mcp.storage.json_store import load_json


def test_load_foundation_from_repo_data():
    data = load_json("foundation.json")
    assert "absolute_rules" in data


def test_missing_file_raises():
    import pytest
    with pytest.raises(FileNotFoundError):
        load_json("does_not_exist.json")


def test_data_dir_env_var_wins(monkeypatch, tmp_path):
    from humanizer_mcp.storage import json_store
    monkeypatch.setenv("HUMANIZER_DATA_DIR", str(tmp_path))
    assert json_store._data_dir() == tmp_path


def test_data_dir_uses_container_path_when_present(monkeypatch, tmp_path):
    from humanizer_mcp.storage import json_store
    monkeypatch.delenv("HUMANIZER_DATA_DIR", raising=False)
    monkeypatch.setattr(json_store, "_CONTAINER_DATA_DIR", tmp_path)
    assert json_store._data_dir() == tmp_path


def test_data_dir_falls_back_to_repo_data_outside_container(monkeypatch, tmp_path):
    from pathlib import Path
    from humanizer_mcp.storage import json_store
    monkeypatch.delenv("HUMANIZER_DATA_DIR", raising=False)
    monkeypatch.setattr(json_store, "_CONTAINER_DATA_DIR", tmp_path / "absent")
    repo_data = Path(__file__).resolve().parents[2] / "data"
    assert json_store._data_dir() == repo_data
    assert (json_store._data_dir() / "banned_structures.json").exists()


def test_data_dir_prefers_package_data(tmp_path, monkeypatch):
    from humanizer_mcp.storage import json_store

    monkeypatch.delenv("HUMANIZER_DATA_DIR", raising=False)
    monkeypatch.setattr(json_store, "_PACKAGE_DATA_DIR", tmp_path)
    assert json_store._data_dir() == tmp_path

    monkeypatch.setattr(json_store, "_PACKAGE_DATA_DIR", tmp_path / "missing")
    monkeypatch.setattr(json_store, "_CONTAINER_DATA_DIR", tmp_path / "also-missing")
    assert json_store._data_dir() == json_store._REPO_DATA_DIR


def test_data_dir_env_override_beats_package_data(tmp_path, monkeypatch):
    from humanizer_mcp.storage import json_store

    monkeypatch.setattr(json_store, "_PACKAGE_DATA_DIR", tmp_path)
    monkeypatch.setenv("HUMANIZER_DATA_DIR", str(tmp_path / "override"))
    assert json_store._data_dir() == tmp_path / "override"


def test_init_storage_refuses_an_empty_data_dir(tmp_path, monkeypatch):
    import pytest

    from humanizer_mcp.storage import json_store

    monkeypatch.setenv("HUMANIZER_DATA_DIR", str(tmp_path / "typo"))
    json_store._clear_cache_for_tests()
    with pytest.raises(RuntimeError, match="No data files"):
        json_store.init_storage()
    assert not (tmp_path / "typo").exists()
    json_store._clear_cache_for_tests()
