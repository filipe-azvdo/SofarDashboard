import pytest

from sofar_dashboard.config import Config, ConfigError, load_config, save_config


def test_missing_file_returns_defaults(tmp_path):
    cfg = load_config(tmp_path / "config.json")
    assert cfg == Config()
    assert cfg.logger_ip is None
    assert cfg.logger_serial is None
    assert cfg.logger_port == 8899
    assert cfg.poll_interval_s == 10
    assert cfg.max_backoff_s == 120
    assert cfg.offline_after_failures == 3
    assert cfg.web_port == 8080
    assert cfg.register_map == "g3"


def test_save_load_round_trip(tmp_path):
    path = tmp_path / "config.json"
    original = Config(logger_ip="192.168.1.50", logger_serial=2345678901, poll_interval_s=15)
    save_config(original, path)
    assert load_config(path) == original


def test_invalid_json_raises_clear_error(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON"):
        load_config(path)


def test_non_object_json_raises(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ConfigError, match="objeto"):
        load_config(path)


def test_unknown_field_raises(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"logger_ipp": "typo"}', encoding="utf-8")
    with pytest.raises(ConfigError, match="logger_ipp"):
        load_config(path)
