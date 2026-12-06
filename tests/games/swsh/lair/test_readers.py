"""control_switch.games.swsh.lair.readers：步骤读游戏里的数据用的函数。

能读内存（sw.has_memory 是 True）时调 memory.py 里对应的函数，返回值原样给出；
不能读内存时 read_rentals、read_team、read_opponent 调 screen_readers 里的同名函数（看画面），log_battle_data 什么都不做，
其余的抛 RuntimeError。read_ore、read_balls（任务 14）没破解时调 screen_readers 里的同名函数。
memory.py 里的函数换成记下收到的参数、返回给定值的假函数（readers 里用 memory.xxx(sw) 的写法调，
换模块上的属性才有用）。
"""

import importlib
import inspect
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.readers import Legends, TeamStatus
from control_switch.games.swsh.lair.session import LairSession
from control_switch.settings import build_settings
from control_switch.verify import ImageChecker

readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")
memory: ModuleType = importlib.import_module("control_switch.games.swsh.lair.memory")


SAMPLES_DIR = Path(__file__).parent / "samples"
ORE_SAMPLES = sorted((SAMPLES_DIR / "ore").glob("*.png"))


def screen_readers_module() -> ModuleType:
    """screen_readers 模块：用到时才导入，它还没有时不影响这个文件里别的测试。"""
    return importlib.import_module("control_switch.games.swsh.lair.screen_readers")


SessionFactory = Callable[..., LairSession]

NO_MEMORY = "没破解的机器还不能"


@pytest.fixture
def sw_without_memory(
    lair_root: Path, make_screen: Callable[..., Any], controller: Any
) -> LairSession:
    """没有 memory 的机器（settings 里 memory 是 none）上的 LairSession，has_memory 是 False。"""
    devices = Devices(make_screen([b"img"]), controller, None)
    sw = LairSession(build_settings({"memory": "none"}), devices)
    assert sw.has_memory is False
    return sw


class Recorder:
    """记下一个函数每次收到的参数，返回给定的值。"""

    def __init__(self, result: object = None) -> None:
        self.result = result
        self.calls: list[tuple[object, ...]] = []

    def __call__(self, *args: object) -> object:
        self.calls.append(args)
        return self.result


def forbid(name: str) -> Callable[..., object]:
    """一调用就报错的函数：用来确认没有去读。"""

    def fail(*args: object) -> object:
        raise AssertionError(f"不该调 memory.{name}")

    return fail


def install(monkeypatch: pytest.MonkeyPatch, name: str, result: object) -> Recorder:
    """memory 模块上的 name 换成记下参数、返回 result 的函数。"""
    recorder = Recorder(result)
    monkeypatch.setattr(memory, name, recorder)
    return recorder


def forbid_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """memory 模块上读内存的函数都换成一调用就报错的。"""
    for name in (
        "other_version",
        "caught_legends",
        "read_lair_notes",
        "read_seed",
        "read_rentals",
        "read_team",
        "read_hps_after_battle",
        "read_opponent",
        "log_battle_data",
        "ore_count",
        "ball_counts",
    ):
        monkeypatch.setattr(memory, name, forbid(name))


# ---------------------------------------------------------------- 能读内存：调 memory.py 里对应的函数

TEAM_STATUS = TeamStatus(team=[("pangoro", 1.0), ("maractus", 0.5)], own_pp=[10, 9, 8, 7])

PASS_THROUGH = [
    pytest.param("read_lair_notes", "read_lair_notes", [785, 786, 716, 0], id="read_lair_notes"),
    pytest.param("read_seed", "read_seed", 3076008315599927110, id="read_seed"),
    pytest.param(
        "read_rentals", "read_rentals", ["pangoro", "galvantula", "maractus"], id="read_rentals"
    ),
    pytest.param("read_team", "read_team", TEAM_STATUS, id="read_team"),
    pytest.param(
        "read_hps_after_battle",
        "read_hps_after_battle",
        [("pangoro", 0.5), ("maractus", 1.0)],
        id="read_hps_after_battle",
    ),
    pytest.param("read_opponent", "read_opponent", "fraxure", id="read_opponent"),
    pytest.param("read_ore", "ore_count", 37, id="read_ore"),
    pytest.param("read_balls", "ball_counts", {"究极球": 25}, id="read_balls"),
]


@pytest.mark.parametrize(("reader", "memory_function", "result"), PASS_THROUGH)
def test_reader_calls_memory_function_with_sw_and_returns_its_result_as_is(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    reader: str,
    memory_function: str,
    result: object,
) -> None:
    """has_memory 是 True：调 memory.py 里对应的函数（只传 sw，只调一次），返回值原样给出（同一个对象）。"""
    sw = make_lair_session()
    assert sw.has_memory is True
    recorder = install(monkeypatch, memory_function, result)
    assert getattr(readers, reader)(sw) is result
    assert recorder.calls == [(sw,)]


def test_read_legends_combines_other_version_and_caught_legends_from_memory(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """has_memory 是 True：read_legends 返回 Legends(other_version, caught, ultra_beasts_unlocked)（error 是 None），
    other_version 是 memory.other_version 给的，caught 和 ultra_beasts_unlocked 是 memory.caught_legends 给的
    （神兽的元组, 究极异兽解锁了没有）；两个函数各调一次，只传 sw。
    """
    sw = make_lair_session()
    other = install(monkeypatch, "other_version", ("articuno", "zapdos"))
    caught = install(monkeypatch, "caught_legends", (("xerneas", "mewtwo"), True))
    legends = readers.read_legends(sw)
    assert legends == Legends(
        other_version=("articuno", "zapdos"),
        caught=("xerneas", "mewtwo"),
        ultra_beasts_unlocked=True,
    )
    assert other.calls == [(sw,)]
    assert caught.calls == [(sw,)]


def test_read_legends_marks_caught_as_unreadable_when_caught_legends_raises(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """memory.caught_legends 抛 RuntimeError（读不出抓过的神兽）：不抛错，返回的 Legends 里
    other_version 照常是 memory.other_version 给的，caught 和 ultra_beasts_unlocked 是 None，
    error 是报错内容的文字。
    """
    sw = make_lair_session()
    install(monkeypatch, "other_version", ("articuno", "zapdos"))

    def fail(*args: object) -> object:
        raise RuntimeError("读不出来")

    monkeypatch.setattr(memory, "caught_legends", fail)
    assert readers.read_legends(sw) == Legends(
        other_version=("articuno", "zapdos"),
        caught=None,
        ultra_beasts_unlocked=None,
        error="读不出来",
    )


def test_read_legends_raises_when_other_version_raises(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """memory.other_version 抛 RuntimeError（Title ID 不是剑或盾）：read_legends 不吞，原样抛出（报错里有原来的文字）。"""
    sw = make_lair_session()

    def fail(*args: object) -> object:
        raise RuntimeError("不是剑或盾，Title ID 是 'X'")

    monkeypatch.setattr(memory, "other_version", fail)
    install(monkeypatch, "caught_legends", ((), False))
    with pytest.raises(RuntimeError, match="不是剑或盾"):
        readers.read_legends(sw)


def test_log_battle_data_calls_memory_function_with_sw_and_names(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """has_memory 是 True：调 memory.log_battle_data(sw, names)，names 原样传过去。"""
    sw = make_lair_session()
    recorder = install(monkeypatch, "log_battle_data", None)
    names = ["fraxure", "pangoro", "maractus", "galvantula", "cofagrigus"]
    readers.log_battle_data(sw, names)
    assert recorder.calls == [(sw, names)]


# ---------------------------------------------------------------- 不能读内存

RAISES_WITHOUT_MEMORY = [
    pytest.param(lambda sw: readers.read_legends(sw), id="read_legends"),
    pytest.param(lambda sw: readers.read_lair_notes(sw), id="read_lair_notes"),
    pytest.param(lambda sw: readers.read_seed(sw), id="read_seed"),
    pytest.param(lambda sw: readers.read_hps_after_battle(sw), id="read_hps_after_battle"),
]


@pytest.mark.parametrize("call", RAISES_WITHOUT_MEMORY)
def test_reader_raises_runtime_error_when_machine_has_no_memory(
    sw_without_memory: LairSession,
    monkeypatch: pytest.MonkeyPatch,
    call: Callable[[LairSession], object],
) -> None:
    """has_memory 是 False：抛 RuntimeError，报错里有「没破解的机器还不能」，memory.py 里的函数一个都没调。"""
    forbid_all(monkeypatch)
    with pytest.raises(RuntimeError, match=NO_MEMORY):
        call(sw_without_memory)


def test_log_battle_data_does_nothing_when_machine_has_no_memory(
    sw_without_memory: LairSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """has_memory 是 False：log_battle_data 不报错，什么都不读（memory.py 里的函数一个都没调），返回 None。"""
    forbid_all(monkeypatch)
    names: Sequence[str] = ["fraxure", "pangoro", "maractus", "galvantula", "cofagrigus"]
    assert readers.log_battle_data(sw_without_memory, names) is None


# ---------------------------------------------------------------- read_rentals：看画面和存样本


def test_read_rentals_reads_screen_when_machine_has_no_memory(
    sw_without_memory: LairSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """has_memory 是 False：read_rentals 不抛错，调 screen_readers.read_rentals(sw)（只传 sw、只调一次），
    返回它给的结果，memory.py 里的函数一个都没调。
    """
    forbid_all(monkeypatch)
    recorder = Recorder(["pangoro", "", "maractus"])
    monkeypatch.setattr(screen_readers_module(), "read_rentals", recorder)
    assert readers.read_rentals(sw_without_memory) == ["pangoro", "", "maractus"]
    assert recorder.calls == [(sw_without_memory,)]


def test_read_rentals_with_memory_does_not_read_screen(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """has_memory 是 True：只调 memory.read_rentals，不调 screen_readers.read_rentals。"""
    sw = make_lair_session()
    install(monkeypatch, "read_rentals", ["pangoro", "galvantula", "maractus"])
    monkeypatch.setattr(
        screen_readers_module(), "read_rentals", forbid("screen_readers.read_rentals")
    )
    assert readers.read_rentals(sw) == ["pangoro", "galvantula", "maractus"]


def test_read_rentals_with_memory_hands_names_to_samples(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 True：读完内存后调一次 sw.samples.rentals(sw, 读到的三只)，顺序不变；返回值还是读到的三只。"""
    names = ["pangoro", "galvantula", "maractus"]
    sw = make_lair_session()
    fake = attach_fake_samples(sw)
    install(monkeypatch, "read_rentals", names)
    assert readers.read_rentals(sw) == names
    assert fake.calls == [("rentals", sw, names)]


def test_read_rentals_without_memory_does_not_touch_samples(
    sw_without_memory: LairSession,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 False：没有内存给的答案，不调 sw.samples 的任何接口。"""
    fake = attach_fake_samples(sw_without_memory)
    forbid_all(monkeypatch)
    monkeypatch.setattr(screen_readers_module(), "read_rentals", Recorder(["a", "b", "c"]))
    readers.read_rentals(sw_without_memory)
    assert fake.calls == []


# ---------------------------------------------------------------- read_team、read_opponent：看画面和存样本


@pytest.mark.parametrize(
    ("reader", "result"),
    [
        pytest.param("read_team", TEAM_STATUS, id="read_team"),
        pytest.param("read_opponent", "fraxure", id="read_opponent"),
        pytest.param("read_ore", 37, id="read_ore"),
        pytest.param("read_ore", None, id="read_ore-unreadable"),
        pytest.param("read_balls", {"究极球": 25, "大师球": 2}, id="read_balls"),
        pytest.param("read_balls", {}, id="read_balls-none-seen"),
    ],
)
def test_reader_reads_screen_when_machine_has_no_memory(
    sw_without_memory: LairSession,
    monkeypatch: pytest.MonkeyPatch,
    reader: str,
    result: object,
) -> None:
    """has_memory 是 False：不抛错，调 screen_readers 里的同名函数（只传 sw、只调一次），返回它给的结果，
    memory.py 里的函数一个都没调。
    """
    forbid_all(monkeypatch)
    recorder = Recorder(result)
    monkeypatch.setattr(screen_readers_module(), reader, recorder)
    assert getattr(readers, reader)(sw_without_memory) is result
    assert recorder.calls == [(sw_without_memory,)]


WITH_MEMORY_RESULTS: dict[str, tuple[str, object]] = {
    "read_team": ("read_team", TEAM_STATUS),
    "read_opponent": ("read_opponent", "fraxure"),
    "read_ore": ("ore_count", 37),
    "read_balls": ("ball_counts", {"究极球": 25}),
}


@pytest.mark.parametrize("reader", ["read_team", "read_opponent", "read_ore", "read_balls"])
def test_reader_with_memory_does_not_read_screen(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch, reader: str
) -> None:
    """has_memory 是 True：只调 memory.py 里的函数，不调 screen_readers 里的同名函数。"""
    sw = make_lair_session()
    memory_function, result = WITH_MEMORY_RESULTS[reader]
    install(monkeypatch, memory_function, result)
    monkeypatch.setattr(screen_readers_module(), reader, forbid(f"screen_readers.{reader}"))
    getattr(readers, reader)(sw)


def test_read_team_and_read_opponent_with_memory_hand_values_to_samples(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 True：read_team 读完内存后调 sw.samples.battle_team(sw, 读到的 TeamStatus)，
    read_opponent 读完后调 sw.samples.battle_opponent(sw, 对手的 name_id)；各一次，按这个顺序，返回值不变。
    """
    sw = make_lair_session()
    fake = attach_fake_samples(sw)
    install(monkeypatch, "read_team", TEAM_STATUS)
    install(monkeypatch, "read_opponent", "fraxure")
    assert readers.read_team(sw) is TEAM_STATUS
    assert readers.read_opponent(sw) == "fraxure"
    assert fake.calls == [("battle_team", sw, TEAM_STATUS), ("battle_opponent", sw, "fraxure")]


def test_read_team_and_read_opponent_without_memory_do_not_touch_samples(
    sw_without_memory: LairSession,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 False：read_team、read_opponent 看画面，不调 sw.samples 的任何接口。"""
    fake = attach_fake_samples(sw_without_memory)
    forbid_all(monkeypatch)
    monkeypatch.setattr(screen_readers_module(), "read_team", Recorder(TEAM_STATUS))
    monkeypatch.setattr(screen_readers_module(), "read_opponent", Recorder("fraxure"))
    readers.read_team(sw_without_memory)
    readers.read_opponent(sw_without_memory)
    assert fake.calls == []


# ---------------------------------------------------------------- note_ore、read_ore：交给 samples


def test_note_ore_with_memory_hands_screen_to_samples_not_to_screen_readers(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 True：note_ore 调 sw.samples.note_ore(sw, 这张截图)，自己不调 screen_readers.note_ore
    （要不要记下这张图是采样本的事）。
    """
    sw = make_lair_session()
    fake = attach_fake_samples(sw)
    monkeypatch.setattr(screen_readers_module(), "note_ore", forbid("screen_readers.note_ore"))
    image = ImageChecker(ORE_SAMPLES[0].read_bytes())
    readers.note_ore(sw, image)
    assert fake.calls == [("note_ore", sw, image)]


def test_note_ore_without_memory_notes_screen_and_does_not_touch_samples(
    sw_without_memory: LairSession,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 False：note_ore 调 screen_readers.note_ore(sw, 这张截图)（读极矿石要用），不调 sw.samples。"""
    fake = attach_fake_samples(sw_without_memory)
    recorder = Recorder()
    monkeypatch.setattr(screen_readers_module(), "note_ore", recorder)
    image = ImageChecker(ORE_SAMPLES[0].read_bytes())
    readers.note_ore(sw_without_memory, image)
    assert recorder.calls == [(sw_without_memory, image)]
    assert fake.calls == []


def test_read_ore_with_memory_hands_count_to_samples(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 True：read_ore 读完内存后调 sw.samples.ore(sw, 读到的数量 37)，返回 37；
    不调 screen_readers.take_ore_screen（取记下的截图是采样本的事）。
    """
    sw = make_lair_session()
    fake = attach_fake_samples(sw)
    install(monkeypatch, "ore_count", 37)
    monkeypatch.setattr(
        screen_readers_module(), "take_ore_screen", forbid("screen_readers.take_ore_screen")
    )
    assert readers.read_ore(sw) == 37
    assert fake.calls == [("ore", sw, 37)]


def test_read_ore_without_memory_does_not_touch_samples(
    sw_without_memory: LairSession,
    monkeypatch: pytest.MonkeyPatch,
    attach_fake_samples: Callable[[LairSession], Any],
) -> None:
    """has_memory 是 False：没有内存给的答案，read_ore 不调 sw.samples 的任何接口。"""
    fake = attach_fake_samples(sw_without_memory)
    forbid_all(monkeypatch)
    monkeypatch.setattr(screen_readers_module(), "read_ore", Recorder(37))
    assert readers.read_ore(sw_without_memory) == 37
    assert fake.calls == []


# ---------------------------------------------------------------- readers 里不判断开关


def test_readers_source_does_not_decide_which_samples_implementation_is_in_use() -> None:
    """readers.py 里没有 collect_samples、sample_collector、SampleCollector、NoSamples、isinstance(sw.samples、
    hasattr(sw.samples，也不再导入 battle_samples：流程只依赖 sw.samples 这个接口。
    """
    source = inspect.getsource(readers)
    for word in (
        "collect_samples",
        "sample_collector",
        "SampleCollector",
        "NoSamples",
        "isinstance(sw.samples",
        "hasattr(sw.samples",
        "battle_samples",
    ):
        assert word not in source, word


def test_try_read_legends_without_memory_is_none_and_reads_nothing(
    sw_without_memory: LairSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """try_read_legends：没破解返回 None，不去读存档。"""

    def forbid(sw: object) -> object:
        raise AssertionError("没破解不能读存档里的神兽")

    monkeypatch.setattr(memory, "other_version", forbid)
    assert readers.try_read_legends(sw_without_memory) is None


def test_try_read_legends_with_memory_is_same_as_read_legends(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """try_read_legends：能读内存时就是 read_legends 的结果（同一个对象）。"""
    legends = Legends(other_version=("a",), caught=("b",), ultra_beasts_unlocked=True)
    monkeypatch.setattr(readers, "read_legends", lambda sw: legends)
    assert readers.try_read_legends(make_lair_session()) is legends


def test_try_read_lair_notes_without_memory_is_none_and_with_memory_is_the_notes(
    sw_without_memory: LairSession,
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """try_read_lair_notes：没破解返回 None；能读内存时是 read_lair_notes 读到的列表。"""
    monkeypatch.setattr(readers, "read_lair_notes", lambda sw: [785, 786, 716, 0])
    assert readers.try_read_lair_notes(sw_without_memory) is None
    assert readers.try_read_lair_notes(make_lair_session()) == [785, 786, 716, 0]
