"""steps.initialize：只在脚本开始时跑一次，清日志，返回 "join"。

每一局的准备（按键、开新日志、清截图、读极矿石和球）在 join 开头，见 test_join.py。
GameConfig 的目录都指到临时目录，initialize 会删 log_dir 下这台机器的文件夹，不能碰仓库里的。
"""

import importlib
import logging
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair.session import LairSession
from control_switch.session import Frame
from control_switch.settings import build_settings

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
    sw.config.log_dir.mkdir(parents=True, exist_ok=True)
    memory: Any = sw.memory
    assert initialize(sw) == "join"
    assert controller.pressed == []
    assert memory.reads == []


def test_initialize_does_not_create_run_log_or_clear_frames(
    make_lair_session: SessionFactory,
) -> None:
    """每一局的日志文件和清截图在 join 开头：initialize 不开新日志文件（start 目录里没有 .log），不动 sw.frames。"""
    sw = make_lair_session()
    sw.config.log_dir.mkdir(parents=True, exist_ok=True)
    sw.frames.append(Frame(0.0, "上一局", "旧截图", b"old"))
    initialize(sw)
    assert not list((sw.config.log_dir / "start").glob("*.log"))
    assert [frame.step for frame in sw.frames] == ["上一局"]


def test_initialize_cleans_only_this_switch_folders(
    make_lair_session: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """清日志只删这台机器的那一层：results/living、maps/living 删掉，别的机器（lite）的文件夹、start、failed 都留着，日志里写明删了几个文件。"""
    sw = make_lair_session(settings=build_settings({}, switch="living"))
    log_dir: Path = sw.config.log_dir
    (log_dir / "start" / "living").mkdir(parents=True)
    kept_log = log_dir / "start" / "living" / "a.log"
    kept_log.write_text("log", encoding="utf-8")
    (log_dir / "failed" / "20260101-000000").mkdir(parents=True)
    kept_failed = log_dir / "failed" / "20260101-000000" / "0000-出错.jpg"
    kept_failed.write_bytes(b"failed")
    for switch in ("living", "lite"):
        (log_dir / "results" / switch).mkdir(parents=True)
        (log_dir / "results" / switch / "a.jpg").write_bytes(b"a")
        (log_dir / "results" / switch / "b.jpg").write_bytes(b"b")
        (log_dir / "maps" / switch).mkdir(parents=True)
        (log_dir / "maps" / switch / "2x2-0.jpg").write_bytes(b"m")
    with caplog.at_level(logging.INFO):
        initialize(sw)
    assert sorted(path.name for path in (log_dir / "results").iterdir()) == ["lite"]
    assert sorted(path.name for path in (log_dir / "maps").iterdir()) == ["lite"]
    assert len(list((log_dir / "results" / "lite").iterdir())) == 2
    assert kept_log.exists()
    assert kept_failed.read_bytes() == b"failed"
    assert "删掉 3 个文件" in caplog.text


def test_log_folder_is_per_switch(make_lair_session: SessionFactory) -> None:
    """sw.log_folder(名字) 是 log_dir/名字/机器名，状态文件是 game_state_dir/game.机器名.yaml。"""
    sw = make_lair_session(settings=build_settings({}, switch="lite"))
    assert sw.log_folder("results") == sw.config.log_dir / "results" / "lite"
    assert sw.game.state_file == sw.config.game_state_dir / "game.lite.yaml"
