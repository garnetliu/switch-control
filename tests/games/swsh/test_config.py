"""control_switch.games.swsh.config：SwshConfig。"""

from control_switch.config import BaseConfig
from control_switch.games.swsh.config import SwshConfig


def test_swsh_config_is_base_config_subclass() -> None:
    """SwshConfig 是 BaseConfig 的子类。"""
    assert issubclass(SwshConfig, BaseConfig)


def test_swsh_config_data_dir_exists() -> None:
    """SwshConfig.data_dir 指向存在的目录。"""
    assert SwshConfig.data_dir.is_dir()


def test_swsh_config_language_is_simplified_chinese() -> None:
    """SwshConfig.language 是 zh-Hans。"""
    assert SwshConfig.language == "zh-Hans"
