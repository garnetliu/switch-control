"""极巨大冒险各个步骤的测试共用的 fixture。

步骤要游戏里的数据都调 lair/readers.py 的函数，测试里用 monkeypatch 换掉 readers 模块上的函数给数据
（步骤里用 readers.read_xxx(sw) 的写法调，换模块上的属性才有用）。

等待都不真的等：time.sleep 换成不等待的函数（步骤模块里的 time 就是标准库的 time 模块，
替换 time.sleep 和替换步骤模块上的 time.sleep 是同一件事）。
"""

import importlib
import json
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from types import ModuleType

import pytest

from control_switch.config import BaseConfig
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.session import LairSession

# 超梦基准图的 seed（和 tests/games/swsh/lair/conftest.py 里的一样）
SEED = 3076008315599927110

# 这个 seed 的图（2x2，布局 4）路上已经知道的事件，是改动前 src/control_switch/games/swsh/data/lair_event_LUT.json 里的内容。
# 事件表以后会随着真机跑出来的记录变多，测试里固定成这一份，期望值不跟着变
EVENTS = {
    "0-0": [],
    "0-0>1-0": [],
    "0-0>1-1": [],
    "1-0": [],
    "1-0>2-0": [],
    "1-0>2-1": [],
    "1-1": [],
    "1-1>2-2": [],
    "1-1>2-3": ["scientist"],
    "2-0": [],
    "2-0>3-0": [],
    "2-0>3-1": [],
    "2-1": ["berry"],
    "2-1>3-1": ["backpacker"],
    "2-1>3-2": [],
    "2-1>3-3": ["backpacker"],
    "2-2": [],
    "2-2>3-1": ["backpacker"],
    "2-2>3-2": [],
    "2-2>3-3": ["backpacker"],
    "2-3": [],
    "2-3>3-1": ["backpacker"],
    "2-3>3-2": [],
    "2-3>3-3": ["backpacker"],
    "3-0": ["berry"],
    "3-1": [],
    "3-2": [],
    "3-3": [],
}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch, lair_root: Path) -> None:
    """time.sleep 换成什么都不等的函数，time.monotonic 换成每问一次走 1 秒的假时钟，等画面的超时 60 秒。

    wait_until、press_until 的超时是 60 秒，用真的时间每个超时的用例都要等满 60 秒，所以用假时钟：
    每问一次走 1 秒，超时一般要等好几张图，按了几次键是确定的。
    lair_root（上一级 conftest）把超时设成了 1 秒，这里要在它之后改回 60 秒，所以依赖它。
    """
    monkeypatch.setattr(BaseConfig, "wait_timeout", 60.0)
    now = [1000.0]

    def monotonic() -> float:
        now[0] += 1.0
        return now[0]

    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    monkeypatch.setattr(time, "monotonic", monotonic)


def readers_module() -> ModuleType:
    """lair/readers.py 这个模块（用到的时候才导入，实现没做时只有用到它的用例失败）。"""
    return importlib.import_module("control_switch.games.swsh.lair.readers")


@pytest.fixture
def set_counts(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """返回一个函数：把 readers.read_ore、readers.read_balls 换成返回给定数量的函数。
    ore 不给是 37，给 None 是没读到极矿石；balls 是 {球名: 数量}，不给是 {"究极球": 25}。
    """

    def install(ore: int | None = 37, balls: Mapping[str, int] | None = None) -> None:
        counts = {"究极球": 25} if balls is None else dict(balls)
        monkeypatch.setattr(readers_module(), "read_ore", lambda sw: ore)
        monkeypatch.setattr(readers_module(), "read_balls", lambda sw: dict(counts))

    return install


def pin_events(sw: LairSession) -> None:
    """路上的事件表换成固定的这一份（要在第一次读事件表之前写好）。"""
    table = {"2x2": {"4": EVENTS}}
    (sw.config.data_dir / "lair_event_LUT.json").write_text(json.dumps(table), encoding="utf-8")


def install_rentals(monkeypatch: pytest.MonkeyPatch, sw: LairSession, seed: int) -> Lair:
    """readers.read_rentals 换成返回这个 seed 的前三只租借（选初始宝可梦界面上的三只），返回这个 seed 的 Lair。"""
    lair = Lair(sw.data, seed)
    rentals = lair.candidates()[:3]
    monkeypatch.setattr(readers_module(), "read_rentals", lambda sw: list(rentals))
    return lair


@pytest.fixture
def starters(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Lair]:
    """返回一个函数：把 LairSession 的路上事件表、readers.read_rentals 都换成假的，
    返回这个 seed 的 Lair。join 里选首发时读这些。
    """

    def install(sw: LairSession, seed: int = SEED) -> Lair:
        pin_events(sw)
        return install_rentals(monkeypatch, sw, seed)

    return install


@pytest.fixture
def prepare_run(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Lair]:
    """返回一个函数：把 LairSession 的状态设成「选完初始宝可梦和路线」之后的样子，返回这一局的 Lair。

    和 join 里大厅菜单读到 seed 之后做的一样：readers.read_seed、readers.read_rentals 换成假的，
    用 run_plan.plan_run 按 seed 算租借、遭遇、地图类型，用 upstream 选首发和路线、算好整局的选择（game.planned），
    写进 sw.game（也存进临时目录里的 game_state_file）。
    """

    def prepare(sw: LairSession, seed: int = SEED) -> Lair:
        run_plan = importlib.import_module("control_switch.games.swsh.lair.run_plan")
        pin_events(sw)
        lair = install_rentals(monkeypatch, sw, seed)
        monkeypatch.setattr(readers_module(), "read_seed", lambda sw: seed)
        run_plan.plan_run(sw, str(sw.game.boss))
        return lair

    return prepare


@pytest.fixture
def make_lair_session_without_memory(
    make_lair_session: Callable[..., LairSession], monkeypatch: pytest.MonkeyPatch
) -> Callable[..., LairSession]:
    """返回一个函数：参数同 make_lair_session，建出来的 LairSession 没有读内存的设备（has_memory 是 False）。"""

    def factory(*args: object, **kwargs: object) -> LairSession:
        sw = make_lair_session(*args, **kwargs)
        monkeypatch.setattr(sw, "_memory", None)
        assert sw.has_memory is False
        return sw

    return factory
