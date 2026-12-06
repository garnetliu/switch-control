"""control_switch.games.swsh.lair.readers：步骤读游戏里的数据用的函数。

能读内存（sw.has_memory 是 True）时调 memory.py 里对应的函数，返回值原样给出；
不能读内存时 read_rentals、read_team、read_opponent 调 screen_readers 里的同名函数（看画面），log_battle_data 什么都不做，
其余的抛 RuntimeError。read_ore、read_balls（任务 14）没破解时调 screen_readers 里的同名函数。
memory.py 里的函数换成记下收到的参数、返回给定值的假函数（readers 里用 memory.xxx(sw) 的写法调，
换模块上的属性才有用）。
"""

import importlib
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import cv2
import numpy as np
import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.readers import Legends, TeamStatus
from control_switch.games.swsh.lair.session import LairSession
from control_switch.settings import build_settings
from control_switch.verify import ImageChecker

readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")
memory: ModuleType = importlib.import_module("control_switch.games.swsh.lair.memory")


SAMPLES_DIR = Path(__file__).parent / "samples"
ORE_SAMPLES = sorted((SAMPLES_DIR / "ore").glob("*.png"))
IMAGES = Path(__file__).resolve().parents[3] / "images"
SELECTION_SCREEN = Path(__file__).resolve().parents[3] / "images" / "选宝可梦的界面-有对话框.jpg"


def dark_ratio(data: bytes) -> float:
    """图片左下角对话框区域（Rects.rental_dialog）里亮度不超过 100 的像素占的比例。"""
    decoded = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    assert decoded is not None
    height, width = decoded.shape
    (left, top), (right, bottom) = GameConfig.rects.rental_dialog
    area = decoded[
        round(top * height) : round(bottom * height), round(left * width) : round(right * width)
    ]
    return float((area <= 100).mean())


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


def test_read_rentals_with_memory_records_sample_when_collect_samples_is_on(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selection_screen_without_dialog: bytes,
) -> None:
    """has_memory 是 True 且 collect_samples 开着：读完内存后在 runs/samples/swsh-lair/rentals/ 下存了一张 .png
    和同名的 .json，json 里是读到的三只 name_id（顺序一样）。
    """
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    names = ["pangoro", "galvantula", "maractus"]
    sw = make_lair_session([selection_screen_without_dialog])
    install(monkeypatch, "read_rentals", names)
    assert readers.read_rentals(sw) == names
    folder = tmp_path / "runs" / "samples" / "swsh-lair" / "rentals"
    pictures = list(folder.glob("*.png"))
    assert len(pictures) == 1
    assert json.loads(pictures[0].with_suffix(".json").read_text(encoding="utf-8")) == names


def test_read_rentals_with_memory_records_no_sample_when_collect_samples_is_off(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selection_screen_without_dialog: bytes,
) -> None:
    """has_memory 是 True 但 collect_samples 关着（默认）：什么文件都没存。"""
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    assert GameConfig.collect_samples is False
    sw = make_lair_session([selection_screen_without_dialog])
    install(monkeypatch, "read_rentals", ["pangoro", "galvantula", "maractus"])
    readers.read_rentals(sw)
    assert not (tmp_path / "runs" / "samples").exists()


def test_read_rentals_with_memory_records_sample_taken_after_dialog_is_gone(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selection_screen_without_dialog: bytes,
) -> None:
    """先是有对话框的画面、后是对话框消失的画面：存下的 .png 是对话框消失之后的那张
    （左下角对话框区域里暗色像素不到一半），不是有对话框的那张。
    """
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    with_dialog = SELECTION_SCREEN.read_bytes()
    assert dark_ratio(with_dialog) >= 0.5
    sw = make_lair_session([with_dialog, selection_screen_without_dialog])
    install(monkeypatch, "read_rentals", ["pangoro", "galvantula", "maractus"])
    readers.read_rentals(sw)
    folder = tmp_path / "runs" / "samples" / "swsh-lair" / "rentals"
    (picture,) = folder.glob("*.png")
    assert dark_ratio(picture.read_bytes()) < 0.5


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


def test_read_team_and_read_opponent_with_memory_record_battle_moves_and_opponent_list_samples(
    make_key_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """has_memory 是 True 且 collect_samples 开着，屏幕是真机上的流程（战斗菜单，按 A 是招式列表，按 Y 是宝可梦列表，
    按 B 回到战斗菜单）：read_team、read_opponent 读完后 runs/samples/swsh-lair/ 下
    - battle/ 正好一张 .png，同名 .json 整个等于 {"team": 读到的四只 [name_id, 血量比例], "opponent": 对手,
      "num_caught": 现在已抓到几只, "boss": 这一局的首领}；
    - moves/ 正好一张 .png，同名 .json 是自己四个招式的 PP；
    - opponent_list/ 正好一张 .png，同名 .json 是 {"opponent": 对手, "type_ids": 对手的属性}。
    """
    battle = min((SAMPLES_DIR / "battle").glob("*.png"))
    moves = min((SAMPLES_DIR / "moves").glob("*.png"))
    opponent_list = SAMPLES_DIR / "opponent_list" / "20261205-223748.png"
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    status = TeamStatus(
        team=[("pangoro", 1.0), ("maractus", 0.5), ("galvantula", 0.0), ("cofagrigus", 0.8)],
        own_pp=[10, 9, 8, 7],
    )
    sw = make_key_session(
        battle.read_bytes(),
        {"A": moves.read_bytes(), "Y": opponent_list.read_bytes()},
        memory=True,
    )
    sw.game.num_caught = 1
    sw.game.boss = "yveltal"
    install(monkeypatch, "read_team", status)
    install(monkeypatch, "read_opponent", "fraxure")
    assert readers.read_team(sw) is status
    assert readers.read_opponent(sw) == "fraxure"
    folder = tmp_path / "runs" / "samples" / "swsh-lair"

    def only_answer(kind: str) -> Any:
        (picture,) = (folder / kind).glob("*.png")
        return json.loads(picture.with_suffix(".json").read_text(encoding="utf-8"))

    assert only_answer("battle") == {
        "team": [["pangoro", 1.0], ["maractus", 0.5], ["galvantula", 0.0], ["cofagrigus", 0.8]],
        "opponent": "fraxure",
        "num_caught": 1,
        "boss": "yveltal",
    }
    assert only_answer("moves") == [10, 9, 8, 7]
    assert only_answer("opponent_list") == {
        "opponent": "fraxure",
        "type_ids": list(sw.data.pokemon_object("fraxure").type_ids),
    }


def test_read_team_and_read_opponent_with_memory_record_no_sample_when_collect_samples_is_off(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    controller: Any,
    selection_screen_without_dialog: bytes,
) -> None:
    """has_memory 是 True 但 collect_samples 关着（默认）：什么文件都没存，也一个键都没按（没去开招式列表、宝可梦列表）。"""
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    assert GameConfig.collect_samples is False
    sw = make_lair_session([selection_screen_without_dialog])
    install(monkeypatch, "read_team", TEAM_STATUS)
    install(monkeypatch, "read_opponent", "fraxure")
    readers.read_team(sw)
    readers.read_opponent(sw)
    assert not (tmp_path / "runs" / "samples").exists()
    assert controller.pressed == []


# ---------------------------------------------------------------- read_ore：存样本


def test_read_ore_with_memory_records_sample_of_noted_screen_when_collect_samples_is_on(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """has_memory 是 True 且 collect_samples 开着：对话里调 note_ore 记下一张右上角显示极矿石的截图（ore 样本），
    read_ore 读完内存后在 runs/samples/swsh-lair/ore/ 下存了这一张 .png 和同名的 .json，json 里是读到的数量（整数 37）。
    """
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    picture = ORE_SAMPLES[0].read_bytes()
    sw = make_lair_session([b"blank"])
    install(monkeypatch, "ore_count", 37)
    readers.note_ore(sw, ImageChecker(picture))
    assert readers.read_ore(sw) == 37
    folder = tmp_path / "runs" / "samples" / "swsh-lair" / "ore"
    (saved,) = folder.glob("*.png")
    assert json.loads(saved.with_suffix(".json").read_text(encoding="utf-8")) == 37


def test_read_ore_with_memory_records_no_sample_when_no_ore_screen_was_noted(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """has_memory 是 True、collect_samples 开着，但对话里没记到显示极矿石的截图（没调 note_ore，
    或只调了右上角没有极矿石的截图）：read_ore 照常返回内存里的数量，不存 ore 样本。
    """
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    sw = make_lair_session([b"blank"])
    install(monkeypatch, "ore_count", 37)
    no_ore = (IMAGES / "科学家对话-上次途中退出了吧-没有极矿石.jpg").read_bytes()
    readers.note_ore(sw, ImageChecker(no_ore))
    assert readers.read_ore(sw) == 37
    assert not (tmp_path / "runs" / "samples" / "swsh-lair" / "ore").exists()


def test_read_ore_with_memory_records_no_sample_when_collect_samples_is_off(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """has_memory 是 True 但 collect_samples 关着（默认）：什么文件都没存。"""
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    assert GameConfig.collect_samples is False
    sw = make_lair_session()
    install(monkeypatch, "ore_count", 37)
    readers.read_ore(sw)
    assert not (tmp_path / "runs" / "samples").exists()


def test_read_ore_without_memory_records_no_sample_even_when_collect_samples_is_on(
    sw_without_memory: LairSession, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """has_memory 是 False、collect_samples 开着：没有内存给的答案，不存样本。"""
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    forbid_all(monkeypatch)
    monkeypatch.setattr(screen_readers_module(), "read_ore", Recorder(37))
    assert readers.read_ore(sw_without_memory) == 37
    assert not (tmp_path / "runs" / "samples").exists()
