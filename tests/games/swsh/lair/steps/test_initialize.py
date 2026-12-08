"""steps.initialize：只在脚本开始时跑一次，清日志，返回 "join"。

每一局的准备（按键、开新日志、清截图、读极矿石和球）在 join 开头，见 test_join.py。
GameConfig 的目录都指到临时目录，initialize 会删日志目录（sw.log.directory）下的文件夹，不能碰仓库里的。
"""

import importlib
import logging
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair.session import LairSession
from control_switch.session import Frame

initialize_module: ModuleType = importlib.import_module(
    "control_switch.games.swsh.lair.steps.initialize"
)
initialize = initialize_module.initialize

SessionFactory = Callable[..., LairSession]


def test_initialize_returns_join_without_pressing_keys_or_reading_memory(
    make_lair_session: SessionFactory, controller: Any
) -> None:
    """只清日志、返回 "join"：一次按键都没有，内存一次都没读（没给任何地址，读了假 Memory 会报错）。"""
    sw = make_lair_session()
    memory: Any = sw.memory
    assert initialize(sw) == "join"
    assert controller.pressed == []
    assert memory.reads == []


def test_initialize_does_not_create_run_log_or_clear_frames(
    make_lair_session: SessionFactory,
) -> None:
    """每一局的日志文件和清截图在 join 开头：initialize 不开新日志文件（日志目录下的 .log 文件和调用前一样），
    不动 sw.frames。
    """
    sw = make_lair_session()
    sw.frames.append(Frame(0.0, "上一局", "旧截图", b"old"))
    before = sorted(sw.log.directory.rglob("*.log"))
    initialize(sw)
    assert sorted(sw.log.directory.rglob("*.log")) == before
    assert [frame.step for frame in sw.frames] == ["上一局"]


def test_initialize_cleans_folders_in_log_directory_but_keeps_start_and_failed(
    make_lair_session: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """清日志只删这台机器的日志目录（sw.log.directory，入口已经按「脚本名/机器名」分好）里的文件夹：
    results、maps 删掉，start、failed 留着，别的机器（lite）的目录不动，日志里写明删了几个文件。
    """
    sw = make_lair_session(switch="living")
    log_dir = sw.log.directory
    kept_run_log = next((log_dir / "start").rglob("main.log"))
    (log_dir / "failed" / "20260101-000000").mkdir(parents=True)
    kept_failed = log_dir / "failed" / "20260101-000000" / "0000-出错.jpg"
    kept_failed.write_bytes(b"failed")
    (log_dir / "results").mkdir()
    (log_dir / "results" / "a.jpg").write_bytes(b"a")
    (log_dir / "results" / "b.jpg").write_bytes(b"b")
    (log_dir / "maps").mkdir()
    (log_dir / "maps" / "2x2-0.jpg").write_bytes(b"m")
    other = log_dir.parent / "lite"
    (other / "results").mkdir(parents=True)
    (other / "results" / "a.jpg").write_bytes(b"a")
    with caplog.at_level(logging.INFO):
        initialize(sw)
    assert sorted(path.name for path in log_dir.iterdir()) == ["failed", "start"]
    assert kept_run_log.exists()
    assert kept_failed.read_bytes() == b"failed"
    assert (other / "results" / "a.jpg").exists()
    assert "删掉 3 个文件" in caplog.text


def test_game_state_file_is_per_switch(make_lair_session: SessionFactory) -> None:
    """状态文件是 game_state_dir/game.机器名.yaml（日志目录按机器分是入口做的，见 tests/test_main.py）。"""
    sw = make_lair_session(switch="lite")
    assert sw.game.state_file == sw.config.game_state_dir / "game.lite.yaml"
