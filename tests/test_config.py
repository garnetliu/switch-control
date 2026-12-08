"""control_switch.config：仓库根目录、日志根目录、等画面的计时，和 .env 里的两个服务地址。"""

from pathlib import Path

import pytest

from control_switch.config import BaseConfig


def test_root_points_to_repo_root() -> None:
    """BaseConfig.root 指向仓库根目录：下面有 pyproject.toml。"""
    assert (BaseConfig.root / "pyproject.toml").exists()


def test_logs_root_is_runs_logs_under_root() -> None:
    """日志的根目录是仓库根目录下的 runs/logs。"""
    assert BaseConfig.logs_root == BaseConfig.root / "runs" / "logs"


def test_timing_defaults() -> None:
    """等画面和摇杆的默认计时：等画面最多 60 秒，截图间隔 0.2 秒，补按间隔 0.3 秒，摇杆一格 0.08 秒。"""
    config = BaseConfig()
    assert config.wait_timeout == 60.0
    assert config.capture_interval == 0.2
    assert config.press_interval == 0.3
    assert config.stick_tick == 0.08


def test_service_urls_are_none_when_environment_is_empty() -> None:
    """环境变量没有 PKHEX_API_URL、DISCORD_WEBHOOK_URL（conftest 已清掉）：两个地址都是 None。"""
    config = BaseConfig()
    assert config.pkhex_api_url is None
    assert config.discord_webhook_url is None


def test_service_urls_come_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """DISCORD_WEBHOOK_URL、PKHEX_API_URL 从环境变量（.env）读。"""
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "http://hook")
    monkeypatch.setenv("PKHEX_API_URL", "http://pkhex")
    config = BaseConfig()
    assert config.discord_webhook_url == "http://hook"
    assert config.pkhex_api_url == "http://pkhex"


def test_empty_service_urls_are_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """环境变量写了空字符串（.env.test 就是这样）：和没写一样是 None。"""
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "")
    monkeypatch.setenv("PKHEX_API_URL", "")
    config = BaseConfig()
    assert config.discord_webhook_url is None
    assert config.pkhex_api_url is None


def test_subclass_can_override_logs_root(tmp_path: Path) -> None:
    """子类改了 logs_root：实例上取到的是子类的值。"""

    class CustomConfig(BaseConfig):
        logs_root = tmp_path

    assert CustomConfig().logs_root == tmp_path
