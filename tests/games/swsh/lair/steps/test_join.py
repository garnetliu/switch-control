"""steps.join：从科学家面前开始，先做每一局的准备，再选首领、选首发和路线，返回 "path"。

每一局的准备（_prepare_run）：按 A 到开场白的菜单，按 B 到对话框消失，开新日志、清截图、读极矿石和球。
准备的画面判断用假截图：白色中间面板有字加上菜单，就是开场白的菜单；白色中间面板没有字，就是对话框消失。
测整个步骤的用例把 _prepare_run 换成不做事的函数（skip_prepare_run），准备的用例单独测。

游戏里的数据都走 readers（任务 10）：用 monkeypatch 换掉 readers 模块上的 read_ore、read_balls、read_lair_notes、
read_seed、read_legends、read_rentals，给极矿石和球、Lair note（四个 species）、这一局的 seed、存档里的神兽和三只租借。
菜单、选宝可梦界面这些没有截图（logs/keep 里没有），用假截图（conftest 的 fake_images）；
读地图类型用真机截图（tests/images 里的地图类型和路线上的界面）。
选初始宝可梦界面的三只候选用换掉 read_rentals 的 starters（conftest）。
基准 seed 的图：2x2，布局 4，首发流氓熊猫，路线 斧牙龙 → 龟足巨铠 → 狃拉，首领按 seed 算是 moltres。
期望值是改动前的代码跑出来的。
"""

import importlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.game_state import GameState
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.map import Maps, MapType
from control_switch.games.swsh.lair.readers import Legends
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.snapshot import Choice
from control_switch.session import Frame
from control_switch.types import Rect

module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.join")
readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")
join = module.join
memory: ModuleType = importlib.import_module("control_switch.games.swsh.lair.memory")
select_pokemon: ModuleType = importlib.import_module(
    "control_switch.games.swsh.lair.steps.select_pokemon"
)
# 换成假的之前的真函数（autouse 的 default_counts 会换掉 readers 上的这两个）
REAL_READ_ORE = readers.read_ore
REAL_READ_BALLS = readers.read_balls
ORE_SAMPLE = (
    Path(__file__).resolve().parents[1] / "samples" / "ore" / "20261206-080501.png"
).read_bytes()


def run_plan_module() -> ModuleType:
    """lair/run_plan.py 这个模块（用到的时候才导入，实现没做时只有用到它的用例失败）。"""
    return importlib.import_module("control_switch.games.swsh.lair.run_plan")


IMAGES = Path(__file__).resolve().parents[4] / "images"
MAP_2X2 = (IMAGES / "地图类型-2x2.jpg").read_bytes()
FORK = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()

RECTS = GameConfig.rects
SEED = 3076008315599927110
SWORD = "0100ABF008968000"
SHIELD = "01008DB008C2C000"
SessionFactory = Callable[..., LairSession]
PrepareRun = Callable[..., Any]
SetCounts = Callable[..., None]
Starters = Callable[..., Lair]
ImageFactory = Any

# 四个 Lair note 里的 species：tapu-koko、tapu-lele、xerneas 的编号，最后一个不是首领
NOTES = [785, 786, 716, 0]
OPTION_RECT: Rect = ((0.7, 0.5), (0.8, 0.55))
ROUTE = [[0, 0], [1, 1], [2, 2], [3, 1], [4, 0]]


class FakeNotes:
    """代替 readers.read_lair_notes、readers.read_seed：给四个 Lair note 的 species 和这一局的 seed，记下被调用的函数名。"""

    def __init__(self) -> None:
        self.notes = list(NOTES)
        self.seed = SEED
        self.calls: list[str] = []

    def read_lair_notes(self, sw: object) -> list[int]:
        self.calls.append("read_lair_notes")
        return list(self.notes)

    def read_seed(self, sw: object) -> int:
        self.calls.append("read_seed")
        return self.seed


@pytest.fixture(autouse=True)
def fake_notes(monkeypatch: pytest.MonkeyPatch) -> FakeNotes:
    """readers.read_lair_notes 给 NOTES，readers.read_seed 给基准 seed；用例要别的值就改返回的对象上的 notes、seed。"""
    fake = FakeNotes()
    monkeypatch.setattr(readers, "read_lair_notes", fake.read_lair_notes)
    monkeypatch.setattr(readers, "read_seed", fake.read_seed)
    return fake


@pytest.fixture(autouse=True)
def default_counts(set_counts: SetCounts) -> None:
    """极矿石 37 个、究极球 25 个；用例要别的数量就再调一次 set_counts。"""
    set_counts()


def menu_options(*names: str) -> list[tuple[str, Rect]]:
    return [(name, OPTION_RECT) for name in names]


def legend_menu(images: ImageFactory, selected: int = 1) -> bytes:
    """传说菜单：koko、lele、xerneas 和最后一项「不指定」，对话框里有字。"""
    return images.add(
        texts={RECTS.white_center_line1: "请问您要去找哪个宝可梦呢"},
        menu=(RECTS.menu_search, menu_options("闪电", "蝶蝶", "哲尔尼亚斯", "不指定")),
        selected=selected,
    )


def lobby_menu(images: ImageFactory, selected: int = 0) -> bytes:
    """极巨大冒险的大厅菜单，第 2 项是「发起单人挑战！」，光标在第 selected 项上（刚画完时在第 1 项）。"""
    return images.add(
        menu=(RECTS.lobby_menu, menu_options("加入", "发起单人挑战！", "返回")),
        selected=selected,
    )


def plain(images: ImageFactory) -> bytes:
    return images.add()


def black(images: ImageFactory) -> bytes:
    return images.add(black=True)


def starter_screen(images: ImageFactory) -> bytes:
    """选初始宝可梦的界面：左上角有「按顺序选择」。"""
    return images.add(texts={RECTS.starter_hint: "按顺序选择"})


def cursor(images: ImageFactory, index: int) -> bytes:
    """选初始宝可梦界面，光标停在第 index 只上。"""
    return images.add(selected=index)


def fork_text(images: ImageFactory) -> bytes:
    """路线图出现：黑色中间面板写着「要走哪条路？」。"""
    return images.add(texts={RECTS.black_center_line1: "要走哪条路？"})


class FakeReader:
    """代替 MapTypeReader：不管看到什么画面，都认出来是 2x2。"""

    def __init__(self, sw: object) -> None:
        pass

    def update(self, image: object) -> str | None:
        return "2x2"


def legends_from_config(sw: LairSession, monkeypatch: pytest.MonkeyPatch) -> None:
    """readers.read_legends 换成返回和配置里写的一样的结果（剑的存档，没有别的差别）。"""
    legends = Legends(
        other_version=GameConfig.lair_version_exclusives[SWORD],
        caught=tuple(sw.config.lair_caught),
        ultra_beasts_unlocked=sw.config.lair_ultra_beasts_unlocked,
    )
    monkeypatch.setattr(readers, "read_legends", lambda sw: legends)


def no_rentals(monkeypatch: pytest.MonkeyPatch) -> None:
    """readers.read_rentals 换成一调用就报错的函数：用来确认没有去读。"""

    def fail(sw: object) -> list[str]:
        raise AssertionError("不该去读选宝可梦界面上的三只")

    monkeypatch.setattr(readers, "read_rentals", fail)


def long_map_timeout(sw: LairSession, monkeypatch: pytest.MonkeyPatch) -> None:
    """等路线图的时间（config.wait.timeout）调到 10 秒：假时钟每问一次走 1 秒，1 秒只够看一张图。"""
    monkeypatch.setattr(sw.config, "wait_timeout", 10.0)


SCIENTIST_OPTIONS = menu_options("现在就出发", "我想听讲解", "还是先算了")


@pytest.fixture
def screens(fake_images: ImageFactory) -> dict[str, bytes]:
    """三种假截图：普通对话（有字没有菜单）、开场白的菜单、对话框消失。"""
    return {
        "dialog": fake_images.add(texts={RECTS.white_center_line1: "欢迎来到巢穴"}),
        "menu": fake_images.add(
            texts={RECTS.white_center_line1: "怎么样"},
            menu=(RECTS.menu_search, SCIENTIST_OPTIONS),
        ),
        "gone": fake_images.add(),
    }


@pytest.fixture
def skip_prepare_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """_prepare_run 换成不做事的函数：测整个步骤的用例不关心每一局的准备。"""
    monkeypatch.setattr(module, "_prepare_run", lambda sw: None)


@pytest.fixture
def root_logger(clean_root_logger: logging.Logger) -> logging.Logger:
    """准备会往根 logger 上挂日志文件，测试结束时清掉。"""
    return clean_root_logger


class StopAtStartRun(Exception):
    """假的 start_run 抛的：准备做完、轮到开始这一局时停下来。"""


@dataclass
class AtStartRun:
    """start_run 被调用的那一刻，准备已经做完的事。"""

    pressed: list[str]
    ore: int
    frame_steps: list[str]
    log: str


def stop_at_start_run(
    sw: LairSession, monkeypatch: pytest.MonkeyPatch, controller: Any
) -> list[AtStartRun]:
    """game.start_run 换成：记下这一刻按过的键、读到的极矿石、剩下的截图、日志内容，然后抛 StopAtStartRun。

    返回的列表里有一项就说明准备做完、调到了 start_run。
    """
    calls: list[AtStartRun] = []

    def fake_start_run() -> None:
        calls.append(
            AtStartRun(
                pressed=list(controller.pressed),
                ore=sw.game.dynite_ore,
                frame_steps=[frame.step for frame in sw.frames],
                log=run_log(sw),
            )
        )
        raise StopAtStartRun

    monkeypatch.setattr(sw.game, "start_run", fake_start_run)
    return calls


def run_log(sw: LairSession) -> str:
    """这一局日志文件（每一轮换的那个文件，不是 main.log）里的全部内容。"""
    files = round_logs(sw)
    assert len(files) == 1
    return files[0].read_text(encoding="utf-8")


def round_logs(sw: LairSession) -> list[Path]:
    """日志目录下 start/启动时间/ 里每一轮换出来的日志文件（不含 main.log）。"""
    return [path for path in (sw.log.directory / "start").rglob("*.log") if path.name != "main.log"]


def prepare_run(sw: LairSession, monkeypatch: pytest.MonkeyPatch, controller: Any) -> AtStartRun:
    """跑 join，让它停在 start_run 上，返回那一刻的状态。"""
    calls = stop_at_start_run(sw, monkeypatch, controller)
    with pytest.raises(StopAtStartRun):
        join(sw)
    assert len(calls) == 1
    return calls[0]


def logged(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


# ---------------------------------------------------------------- join：每一局的准备（_prepare_run）


def test_join_presses_a_until_menu_then_b_until_dialog_gone_before_start_run(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """先按 A 到出现开场白的菜单，再按 B 到对话框消失，这些都在 start_run 之前做完。

    每按一次看一张图：按 A 看到普通对话，再按 A 看到菜单；按 B 菜单还在，再按 B 对话框消失。
    到 start_run 时按过的键是 ["A", "A", "B", "B"]，start_run 之后 join 没有再按键。
    """
    sw = make_lair_session([screens["dialog"], screens["menu"], screens["menu"], screens["gone"]])
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.pressed == ["A", "A", "B", "B"]
    assert controller.pressed == ["A", "A", "B", "B"]


def test_join_records_ore_count_into_game_state_and_saves_it_before_start_run(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
    set_counts: SetCounts,
) -> None:
    """正常走完准备：start_run 调用时 game.dynite_ore 已经是 readers.read_ore 给的极矿石数量（37），状态已经写进 game_state_file。"""
    set_counts(ore=37)
    sw = make_lair_session([screens["menu"], screens["gone"]])
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.ore == 37
    assert sw.game.dynite_ore == 37
    assert sw.game.state_file.exists()
    assert "dynite_ore: 37" in sw.game.state_file.read_text(encoding="utf-8")


def test_join_logs_ore_and_ball_counts_before_start_run(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
    set_counts: SetCounts,
) -> None:
    """正常走完准备：start_run 调用时日志里已经有「极矿石还有 37 个」和「抓宝可梦用的究极球还有 25 个」。"""
    set_counts(ore=37, balls={"究极球": 25})
    sw = make_lair_session([screens["menu"], screens["gone"]])
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert "极矿石还有 37 个" in at_start_run.log
    assert "抓宝可梦用的究极球还有 25 个" in at_start_run.log


def test_join_keeps_ore_count_and_logs_not_read_when_read_ore_returns_none(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
    set_counts: SetCounts,
) -> None:
    """readers.read_ore 返回 None（没读到极矿石）：准备不报错、调到 start_run，game.dynite_ore 不改（原来是 50），
    日志里有「极矿石：没读到」，没有「极矿石还有」。
    """
    set_counts(ore=None)
    sw = make_lair_session([screens["menu"], screens["gone"]])
    sw.game.dynite_ore = 50
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.ore == 50
    assert sw.game.dynite_ore == 50
    assert "极矿石：没读到" in at_start_run.log
    assert "极矿石还有" not in at_start_run.log


def test_join_does_not_fail_when_read_balls_returns_empty(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
    set_counts: SetCounts,
) -> None:
    """readers.read_balls 返回空的（没读到球）：准备不报错，照常调到 start_run，极矿石照常记（37）。"""
    set_counts(ore=37, balls={})
    sw = make_lair_session([screens["menu"], screens["gone"]])
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.ore == 37


def test_join_with_memory_hands_every_dialog_screenshot_to_samples_note_ore(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    fake_images: ImageFactory,
    attach_fake_samples: Callable[[LairSession], Any],
    root_logger: logging.Logger,
) -> None:
    """能读内存：_prepare_run 过科学家对话时看到的每张截图（开场白菜单前、对话框消失前各一轮）都经 readers.note_ore
    交给 sw.samples.note_ore(sw, 这张截图)，按看到的顺序、一张不漏；之后 read_ore 读到 37 时调 sw.samples.ore(sw, 37)。
    """
    monkeypatch.setattr(readers, "read_ore", REAL_READ_ORE)
    monkeypatch.setattr(memory, "ore_count", lambda sw: 37)
    sw = make_lair_session([screens["dialog"], screens["menu"], screens["menu"], screens["gone"]])
    fake = attach_fake_samples(sw)
    prepare_run(sw, monkeypatch, controller)
    noted = [call[2] for call in fake.calls if call[0] == "note_ore"]
    expected = [fake_images.image(screens[name]) for name in ("dialog", "menu", "menu", "gone")]
    assert noted == expected
    assert [call[1] for call in fake.calls] == [sw] * len(fake.calls)
    assert fake.calls[-1][0] == "ore"
    assert fake.calls[-1][2] == 37
    assert [call[0] for call in fake.calls].count("ore") == 1


def test_join_without_memory_notes_ore_screen_in_dialog_and_records_count_read_from_it(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """没破解的机器：和科学家对话时第一张截图右上角显示着极矿石（样本 20261206-080501，内存读到的是 996），
    后面是开场白的菜单、对话框消失。_prepare_run 过对话时把截图记下，之后读出 996：
    game.dynite_ore 是 996，日志里有「极矿石还有 996 个」。
    """
    monkeypatch.setattr(readers, "read_ore", REAL_READ_ORE)
    sw = make_lair_session_without_memory([ORE_SAMPLE, screens["menu"], screens["gone"]])
    assert sw.has_memory is False
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.ore == 996
    assert sw.game.dynite_ore == 996
    assert "极矿石还有 996 个" in at_start_run.log


def test_join_without_memory_logs_balls_not_read_when_game_has_balls_from_earlier_run(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """没破解的机器，game.balls 里留着上一局的 {"究极球": 20}，这一局还没进过选球界面：
    准备时日志里是「球：没读到」，没有「抓宝可梦用的究极球还有 20 个」。
    """
    monkeypatch.setattr(readers, "read_balls", REAL_READ_BALLS)
    sw = make_lair_session_without_memory([screens["menu"], screens["gone"]])
    sw.game.balls = {"究极球": 20}
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert "球：没读到" in at_start_run.log
    assert "还有 20 个" not in at_start_run.log


NO_ORE_DIALOG = (IMAGES / "科学家对话-x00-没有极矿石.jpg").read_bytes()


def test_join_without_memory_logs_ore_not_read_when_dialog_never_shows_it_even_if_game_has_old_count(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """没破解的机器，game.dynite_ore 是以前读到的 996，这一局对话里右上角没有极矿石
    （帧序列：x00 截图、开场白菜单、对话框消失），用真的 read_ore：日志里有「极矿石：没读到」，
    没有「极矿石还有」，game.dynite_ore 还是 996。
    """
    monkeypatch.setattr(readers, "read_ore", REAL_READ_ORE)
    sw = make_lair_session_without_memory([NO_ORE_DIALOG, screens["menu"], screens["gone"]])
    sw.game.dynite_ore = 996
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert "极矿石：没读到" in at_start_run.log
    assert "极矿石还有" not in at_start_run.log
    assert sw.game.dynite_ore == 996


def test_join_without_memory_then_report_says_ore_not_read_when_dialog_never_shows_it(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """同上的一局（game.dynite_ore 是旧的 996，对话里没显示极矿石）接着 _report：
    「剩余」一行写「极矿石：没读到」，不写 996，也不去截当前画面（sw.frames 没多）。
    """
    monkeypatch.setattr(readers, "read_ore", REAL_READ_ORE)
    sw = make_lair_session_without_memory([NO_ORE_DIALOG, screens["menu"], screens["gone"]])
    sw.game.dynite_ore = 996
    prepare_run(sw, monkeypatch, controller)
    sw.game.started = time.time()
    frames_before = len(sw.frames)
    select_pokemon._report(sw, [], [], False, "不锁定", [])
    (line,) = [
        line for line in cast(Any, sw.notifier).sent[0][0].splitlines() if line.startswith("剩余：")
    ]
    assert "极矿石：没读到" in line
    assert "996" not in line
    assert len(sw.frames) == frames_before


def test_join_without_memory_logs_balls_not_read_when_previous_run_in_same_process_saw_balls(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """没破解的机器，同一个进程里上一局的 catch 记下了 game.balls_seen={"究极球": 25}，这一局还没进过选球界面，
    用真的 read_balls 跑准备：日志里有「球：没读到」，没有「还有 25 个」。
    """
    monkeypatch.setattr(readers, "read_balls", REAL_READ_BALLS)
    sw = make_lair_session_without_memory([screens["menu"], screens["gone"]])
    sw.game.balls_seen = {"究极球": 25}
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert "球：没读到" in at_start_run.log
    assert "还有 25 个" not in at_start_run.log


def test_join_warns_when_ball_has_no_item_number(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
    set_counts: SetCounts,
) -> None:
    """配置里的球名不在 ball_items 里（readers.read_balls 的结果里没有这种球）：日志里有「不知道…的道具编号」的警告，
    准备照常做完、调到 start_run。
    """
    monkeypatch.setattr(GameConfig, "base_ball", "没有这种球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "没有这种球")
    set_counts(balls={})
    sw = make_lair_session([screens["menu"], screens["gone"]])
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert "不知道没有这种球的道具编号" in at_start_run.log


def test_join_raises_timeout_error_when_scientist_menu_never_appears(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """开场白的菜单一直不出现：抛 TimeoutError，报错里有「开场白的菜单」，按的都是 A，没有调到 start_run。"""
    sw = make_lair_session([screens["dialog"]])
    calls = stop_at_start_run(sw, monkeypatch, controller)
    with pytest.raises(TimeoutError, match="开场白的菜单"):
        join(sw)
    assert controller.pressed
    assert set(controller.pressed) == {"A"}
    assert calls == []


def test_join_raises_timeout_error_when_dialog_never_disappears(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """对话框一直不消失：抛 TimeoutError，报错里有「对话框消失」，按一次 A 菜单就出现了，之后按的都是 B，没有调到 start_run。"""
    sw = make_lair_session([screens["menu"]])
    calls = stop_at_start_run(sw, monkeypatch, controller)
    with pytest.raises(TimeoutError, match="对话框消失"):
        join(sw)
    assert controller.pressed[0] == "A"
    assert len(controller.pressed) > 1
    assert set(controller.pressed[1:]) == {"B"}
    assert calls == []


def test_join_clears_frames_of_previous_run_before_start_run(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """准备开始时清空 sw.frames：start_run 调用时，上一局留下的截图不在里面，里面只有这一次截的图。"""
    sw = make_lair_session([screens["menu"], screens["gone"]])
    sw.frames.append(Frame(0.0, "上一局", "旧截图", b"old"))
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.frame_steps
    assert "上一局" not in at_start_run.frame_steps


def test_join_creates_new_log_file_in_start_directory_before_start_run(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """准备开始时换一个新的日志文件（sw.log.new_round()）：日志目录的 start/启动时间/ 下除 main.log 外有一个 .log 文件，
    start_run 调用时已经有了。
    """
    sw = make_lair_session([screens["menu"], screens["gone"]])
    at_start_run = prepare_run(sw, monkeypatch, controller)
    assert at_start_run.log
    assert len(round_logs(sw)) == 1


def test_join_does_not_clean_log_directory(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    screens: dict[str, bytes],
    root_logger: logging.Logger,
) -> None:
    """日志目录只在脚本开始时（initialize）清一次：每一局的准备不删 results、maps 里的截图。"""
    sw = make_lair_session([screens["menu"], screens["gone"]])
    kept = sw.log.directory / "results" / "a.jpg"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"a")
    prepare_run(sw, monkeypatch, controller)
    assert kept.read_bytes() == b"a"


# ---------------------------------------------------------------- join：整个步骤


@pytest.mark.usefixtures("skip_prepare_run")
def test_join_selects_boss_starter_and_route_and_returns_path(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
    fake_notes: FakeNotes,
) -> None:
    """配置里的首领是 tapu-lele（在传说菜单的第 2 项）：按过的键是 A（按出传说菜单）、A、A（保存时到黑屏）、
    DDOWN（大厅里移到单人挑战）、A（大厅里确认）、A（确认首发），返回 "path"；记下的有：这一局的 seed、首发（第 1 位）、路线、地图类型 2x2、
    路线图存了一张。Lair note 和 seed 各调 readers 的函数读了一次。
    """
    monkeypatch.setattr(run_plan_module(), "MapTypeReader", FakeReader)
    sw = make_lair_session(
        [
            legend_menu(fake_images, selected=0),
            legend_menu(fake_images),
            plain(fake_images),
            black(fake_images),
            lobby_menu(fake_images),
            lobby_menu(fake_images, selected=1),
            starter_screen(fake_images),
            cursor(fake_images, 0),
            plain(fake_images),
            plain(fake_images),
            fork_text(fake_images),
        ],
    )
    starters(sw)
    legends_from_config(sw, monkeypatch)
    long_map_timeout(sw, monkeypatch)
    assert join(sw) == "path"
    assert controller.pressed == ["A", "DDOWN", "A", "A", "DDOWN", "A", "A"]
    assert sw.game.seed == SEED
    assert sw.game.boss == "tapu-lele"
    assert sw.game.lock_pokemon_index == 0
    assert sw.game.candidates == ["pangoro", "galvantula", "maractus"]
    assert sw.game.maps is not None
    assert sw.game.maps["type"] == "2x2"
    assert sw.game.maps["route"] == ROUTE
    assert (sw.log.directory / "maps" / "2x2-4.jpg").exists()
    assert fake_notes.calls.count("read_lair_notes") == 1
    assert fake_notes.calls.count("read_seed") == 1


@pytest.mark.usefixtures("skip_prepare_run")
def test_join_with_unspecified_boss_uses_boss_computed_from_seed(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    controller: Any,
) -> None:
    """配置里的首领是 None（选「不指定」，菜单最后一项）：读到 seed 之后用 Lair.boss() 算这一局的首领
    （基准 seed 算出来是 moltres），记进 game.boss，日志里写明按 seed 算的首领。首领不一样，
    选的首发也不一样（第 2 位电蜘蛛），光标从第 1 只往下按 DDOWN 一次；按过的键是 A（按出传说菜单）、
    A、A（保存时到黑屏）、DDOWN、A（大厅）、DDOWN、A（首发）。
    """
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(GameConfig, "boss", None)
    monkeypatch.setattr(run_plan_module(), "MapTypeReader", FakeReader)
    sw = make_lair_session(
        [
            legend_menu(fake_images, selected=0),
            legend_menu(fake_images, selected=3),
            plain(fake_images),
            black(fake_images),
            lobby_menu(fake_images),
            lobby_menu(fake_images, selected=1),
            starter_screen(fake_images),
            cursor(fake_images, 0),
            cursor(fake_images, 1),
            plain(fake_images),
            plain(fake_images),
            fork_text(fake_images),
        ],
    )
    starters(sw)
    legends_from_config(sw, monkeypatch)
    long_map_timeout(sw, monkeypatch)
    assert join(sw) == "path"
    assert controller.pressed == ["A", "DDOWN", "A", "A", "DDOWN", "A", "DDOWN", "A"]
    assert sw.game.boss == "moltres"
    assert sw.game.lock_pokemon_index == 1
    assert any("选的是不指定，按 seed 算这一局的首领是" in message for message in logged(caplog))


@pytest.mark.usefixtures("skip_prepare_run")
def test_join_without_lair_notes_skips_legend_menu_and_uses_boss_computed_from_seed(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    controller: Any,
    fake_notes: FakeNotes,
) -> None:
    """四个 Lair note 都是 0（没有记下神兽的位置）：研究员不问找哪只，没有传说菜单。
    配置里的首领是 tapu-lele 也改成不指定，日志里有警告；一直按 A 到保存时黑屏，进大厅选单人挑战，
    首领按 seed 算（moltres），选的首发是第 2 位，按过的键是 A、A（对话，到保存时黑屏）、
    DDOWN、A（大厅）、DDOWN、A（首发）。
    """
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(run_plan_module(), "MapTypeReader", FakeReader)
    sw = make_lair_session(
        [
            plain(fake_images),
            black(fake_images),
            lobby_menu(fake_images),
            lobby_menu(fake_images, selected=1),
            starter_screen(fake_images),
            cursor(fake_images, 0),
            cursor(fake_images, 1),
            plain(fake_images),
            plain(fake_images),
            fork_text(fake_images),
        ],
    )
    fake_notes.notes = [0, 0, 0, 0]
    starters(sw)
    legends_from_config(sw, monkeypatch)
    long_map_timeout(sw, monkeypatch)
    assert join(sw) == "path"
    assert controller.pressed == ["A", "A", "DDOWN", "A", "DDOWN", "A"]
    assert sw.game.boss == "moltres"
    messages = logged(caplog)
    assert any(
        "Lair note 里一只神兽都没有" in message and "改成不指定" in message for message in messages
    )
    assert not any("选择传说Boss选中了" in message for message in messages)


@pytest.mark.usefixtures("skip_prepare_run")
@pytest.mark.parametrize(
    ("boss", "notes", "unspecified"),
    [
        pytest.param(None, NOTES, True, id="配置boss是None，菜单里选不指定"),
        pytest.param("tapu-lele", [0, 0, 0, 0], True, id="Lair note是空的，没有传说菜单"),
        pytest.param("tapu-lele", NOTES, False, id="指定了首领并且在菜单里"),
    ],
)
def test_join_records_whether_this_run_is_unspecified_and_saves_it(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    boss: str | None,
    notes: list[int],
    unspecified: bool,
    fake_notes: FakeNotes,
) -> None:
    """sw.game.unspecified 在 join 之后：配置 boss 是 None 时是 True；Lair note 是空的（配置 boss 是 tapu-lele
    也改成不指定）时是 True；指定了首领并且在菜单里时是 False（进来时先设成 True，确认这一局会把它改回去）。
    值也存进了状态文件。
    """
    monkeypatch.setattr(GameConfig, "boss", boss)
    monkeypatch.setattr(run_plan_module(), "MapTypeReader", FakeReader)
    menu = (
        [
            legend_menu(fake_images, selected=0),
            legend_menu(fake_images, selected=3 if boss is None else 1),
        ]
        if any(notes)
        else []
    )
    sw = make_lair_session(
        [
            *menu,
            plain(fake_images),
            black(fake_images),
            lobby_menu(fake_images),
            lobby_menu(fake_images, selected=1),
            starter_screen(fake_images),
            cursor(fake_images, 0),
            cursor(fake_images, 1),
            plain(fake_images),
            plain(fake_images),
            fork_text(fake_images),
        ],
    )
    fake_notes.notes = notes
    starters(sw)
    legends_from_config(sw, monkeypatch)
    long_map_timeout(sw, monkeypatch)
    sw.game.unspecified = True
    join(sw)
    assert sw.game.unspecified is unspecified
    assert GameState(sw.config, sw.game.state_file).unspecified is unspecified


def test_select_target_picks_first_menu_item_and_warns_when_configured_boss_is_not_in_menu(
    make_lair_session: SessionFactory,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """配置里的首领 mewtwo 不在 Lair note 里（已经带走了）：这一局改成刷菜单第一项 tapu-koko，选的是第 1 项，
    返回 "tapu-koko"，日志里有「Lair note 里没有…，这一局改成刷…」的警告。
    """
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(GameConfig, "boss", "mewtwo")
    sw = make_lair_session(
        [
            legend_menu(fake_images, selected=0),
            plain(fake_images),
            black(fake_images),
            lobby_menu(fake_images),
            lobby_menu(fake_images, selected=1),
        ],
    )
    assert module._select_target(sw) == "tapu-koko"
    messages = logged(caplog)
    assert any(
        "Lair note 里没有「" in message and "这一局改成刷「" in message for message in messages
    )
    assert any("选择传说Boss选中了第 1 项" in message for message in messages)


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        pytest.param(None, (None, 2), id="不指定是第3项"),
        pytest.param("zygarde-50", ("zygarde-50", 1), id="基格尔德是第2项"),
    ],
)
def test_select_boss_counts_zygarde_note_718_as_menu_item(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    fake_images: ImageFactory,
    target: str | None,
    expected: tuple[str | None, int],
) -> None:
    """Lair note 是 [2, 717, 718, 0]：菜单是伊裴尔塔尔、基格尔德（note 里记 718）、不指定，2 不是神兽不出现。"""
    sw = make_lair_session([plain(fake_images)])
    monkeypatch.setattr(readers, "read_lair_notes", lambda sw: [2, 717, 718, 0])
    assert module._select_boss(sw, target) == expected


def test_select_target_plans_whole_run_after_lobby_menu_is_drawn_and_before_choosing_solo(
    make_lair_session: SessionFactory,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    controller: Any,
) -> None:
    """等到大厅菜单画完之后、选「发起单人挑战！」之前，调一次 plan_run(sw, 首领)：调用那一刻按过的键只有
    进传说菜单的 A、移到首领的 DDOWN 和保存的两个 A，还没按大厅菜单的 DDOWN 和确认单人挑战的 A；调完之后才按 DDOWN、A。
    """
    calls: list[tuple[str | None, list[str]]] = []

    def fake_plan_run(sw: LairSession, boss: str | None) -> None:
        calls.append((boss, list(controller.pressed)))

    monkeypatch.setattr(run_plan_module(), "plan_run", fake_plan_run)
    sw = make_lair_session(
        [
            legend_menu(fake_images, selected=0),
            legend_menu(fake_images),
            plain(fake_images),
            black(fake_images),
            lobby_menu(fake_images),
            lobby_menu(fake_images, selected=1),
        ],
    )
    assert module._select_target(sw) == "tapu-lele"
    assert calls == [("tapu-lele", ["A", "DDOWN", "A", "A"])]
    assert controller.pressed == ["A", "DDOWN", "A", "A", "DDOWN", "A"]


@pytest.mark.usefixtures("skip_prepare_run")
def test_join_raises_timeout_error_when_legend_menu_never_appears(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """一直按 A 也出现不了传说菜单：抛 TimeoutError，报错里有「传说菜单」，按的都是 A。"""
    sw = make_lair_session([plain(fake_images)])
    starters(sw)
    legends_from_config(sw, monkeypatch)
    with pytest.raises(TimeoutError, match="传说菜单"):
        join(sw)
    assert set(controller.pressed) == {"A"}


@pytest.mark.usefixtures("skip_prepare_run")
def test_join_raises_timeout_error_when_screen_never_turns_black_while_saving(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """选好传说之后一直按 A，画面一直不变黑：抛 TimeoutError，报错里有「保存时画面变黑」。"""
    sw = make_lair_session(
        [legend_menu(fake_images, selected=0), legend_menu(fake_images), plain(fake_images)]
    )
    starters(sw)
    legends_from_config(sw, monkeypatch)
    with pytest.raises(TimeoutError, match="保存时画面变黑"):
        join(sw)


@pytest.mark.usefixtures("skip_prepare_run")
def test_join_raises_timeout_error_when_lobby_never_appears(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """保存之后大厅菜单一直不出现：抛 TimeoutError，报错里有「极巨大冒险的大厅」。"""
    sw = make_lair_session(
        [
            legend_menu(fake_images, selected=0),
            legend_menu(fake_images),
            plain(fake_images),
            black(fake_images),
        ]
    )
    starters(sw)
    legends_from_config(sw, monkeypatch)
    with pytest.raises(TimeoutError, match="极巨大冒险的大厅"):
        join(sw)


# ---------------------------------------------------------------- _read_legends


def legends_of(
    other_version: tuple[str, ...] = GameConfig.lair_version_exclusives[SHIELD],
    caught: tuple[str, ...] = ("xerneas",),
    unlocked: bool = False,
) -> Legends:
    return Legends(other_version=other_version, caught=caught, ultra_beasts_unlocked=unlocked)


def test_read_legends_sets_other_version_from_readers(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """readers.read_legends 给的 other_version（盾的存档，遇不到剑限定的 8 只）：_read_legends 跑完，
    config.lair_other_version 就是它。
    """
    sw = make_lair_session()
    monkeypatch.setattr(sw.config, "lair_other_version", ())
    other_version = GameConfig.lair_version_exclusives[SWORD]
    monkeypatch.setattr(readers, "read_legends", lambda sw: legends_of(other_version=other_version))
    module._read_legends(sw)
    assert sw.config.lair_other_version == other_version


def test_read_legends_writes_caught_legends_into_config(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """readers.read_legends 读出抓到的神兽和究极异兽解锁了：写进 sw.config（lair_caught、
    lair_ultra_beasts_unlocked），和配置里写的不一样时日志里有说明。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    legends = legends_of(caught=("xerneas", "mewtwo"), unlocked=True)
    monkeypatch.setattr(readers, "read_legends", lambda sw: legends)
    module._read_legends(sw)
    assert sw.config.lair_caught == ("xerneas", "mewtwo")
    assert sw.config.lair_ultra_beasts_unlocked is True
    messages = logged(caplog)
    assert any(
        "不一样，按存档的算" in message and "存档里抓过的神兽" in message for message in messages
    )
    assert any("存档里究极异兽解锁了" in message for message in messages)


def test_read_legends_logs_nothing_special_when_save_matches_config(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """读出来的和配置里写的一样：不记「不一样」的说明。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    caught = tuple(sw.config.lair_caught)
    legends = legends_of(caught=caught, unlocked=sw.config.lair_ultra_beasts_unlocked)
    monkeypatch.setattr(readers, "read_legends", lambda sw: legends)
    module._read_legends(sw)
    assert not any("不一样" in message for message in logged(caplog))
    assert sw.config.lair_caught == caught


def test_read_legends_falls_back_to_config_when_caught_legends_unreadable(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """抓过的神兽读不出来（Legends 的 caught、ultra_beasts_unlocked 是 None，error 是报错内容）：不抛错，
    config.lair_other_version 仍设成 Legends 里的，抓过的神兽和究极异兽解锁了没有用配置里手写的（不变），
    日志里有警告「没读出抓过哪些神兽，用配置里写的 …：读不出来」。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    monkeypatch.setattr(sw.config, "lair_other_version", ())
    before = (sw.config.lair_caught, sw.config.lair_ultra_beasts_unlocked)
    other_version = GameConfig.lair_version_exclusives[SHIELD]
    legends = Legends(
        other_version=other_version, caught=None, ultra_beasts_unlocked=None, error="读不出来"
    )
    monkeypatch.setattr(readers, "read_legends", lambda sw: legends)
    module._read_legends(sw)
    assert sw.config.lair_other_version == other_version
    assert (sw.config.lair_caught, sw.config.lair_ultra_beasts_unlocked) == before
    assert f"没读出抓过哪些神兽，用配置里写的 {before[0]}：读不出来" in logged(caplog)


def test_read_legends_does_not_swallow_runtime_error_from_readers(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """readers.read_legends 抛 RuntimeError（比如 Title ID 不是剑或盾）：_read_legends 照样抛出，
    不当成「读不出来」走配置，配置不变。
    """
    sw = make_lair_session()
    before = (sw.config.lair_caught, sw.config.lair_ultra_beasts_unlocked)

    def fail(sw: object) -> Legends:
        raise RuntimeError("不是剑或盾，Title ID 是 '0100000000000000'")

    monkeypatch.setattr(readers, "read_legends", fail)
    with pytest.raises(RuntimeError, match="不是剑或盾"):
        module._read_legends(sw)
    assert (sw.config.lair_caught, sw.config.lair_ultra_beasts_unlocked) == before


# ---------------------------------------------------------------- _select_boss


def test_select_boss_returns_none_and_last_index_when_target_is_none(
    make_lair_session: SessionFactory, fake_notes: FakeNotes
) -> None:
    """target 是 None（选「不指定」）：返回 (None, 菜单里 boss 的个数)，「不指定」是菜单最后一项；
    不是 boss 的 note（species 是 0）不进菜单。Lair note 是调 readers.read_lair_notes 读的，只读一次。
    """
    sw = make_lair_session()
    assert module._select_boss(sw, None) == (None, 3)
    assert fake_notes.calls == ["read_lair_notes"]


def test_select_boss_returns_target_and_its_index_when_in_menu(
    make_lair_session: SessionFactory,
) -> None:
    """target 在菜单里：返回 (target, 它在菜单里的下标)，tapu-lele 是第 2 项，下标 1。"""
    sw = make_lair_session()
    assert module._select_boss(sw, "tapu-lele") == ("tapu-lele", 1)


def test_select_boss_returns_first_menu_item_when_target_is_not_in_menu(
    make_lair_session: SessionFactory,
) -> None:
    """target 不在菜单里（那只已经带走了）：选菜单第一项，返回 (tapu-koko, 0)。"""
    sw = make_lair_session()
    assert module._select_boss(sw, "mewtwo") == ("tapu-koko", 0)


def test_select_boss_returns_none_and_none_when_menu_is_empty(
    make_lair_session: SessionFactory, fake_notes: FakeNotes
) -> None:
    """四个 Lair note 里没有 boss（没有传说菜单）：target 是 tapu-lele 也返回 (None, None)，不抛错。"""
    fake_notes.notes = [0, 0, 0, 0]
    sw = make_lair_session()
    assert module._select_boss(sw, "tapu-lele") == (None, None)


def test_select_boss_with_none_target_and_empty_menu_returns_none_and_none(
    make_lair_session: SessionFactory, fake_notes: FakeNotes
) -> None:
    """target 是 None、菜单是空的：返回 (None, None)。"""
    fake_notes.notes = [0, 0, 0, 0]
    sw = make_lair_session()
    assert module._select_boss(sw, None) == (None, None)


# ---------------------------------------------------------------- _select_starter


def test_select_starter_raises_timeout_error_when_screen_never_appears(
    make_lair_session: SessionFactory, fake_images: ImageFactory
) -> None:
    """选宝可梦的界面（左上角「按顺序选择」）一直不出现：抛 TimeoutError，报错里有「选宝可梦的界面」。"""
    sw = make_lair_session([plain(fake_images)])
    with pytest.raises(TimeoutError, match="选宝可梦的界面"):
        module._select_starter(sw)


def test_select_starter_reuses_locked_choice_when_boss_and_seed_match(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """这张图锁定了（lock_path）、整局的选择早在大厅菜单算好了（plan_run 沿用）：选宝可梦的界面上三只和
    game.candidates 一样，沿用上一局的首发和路线，不重算；按 A 确认首发。
    """
    sw = make_lair_session([starter_screen(fake_images), cursor(fake_images, 0)])
    prepare_run(sw)
    sw.game.lock_path = True
    maps_before = sw.game.maps
    assert module._select_starter(sw) is True
    assert controller.pressed == ["A"]
    assert sw.game.maps is maps_before


def test_select_starter_selects_planned_starter_when_not_locked(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """没有锁定：在大厅菜单读到 seed 时 plan_run 已经选好首发和路线（首发第 1 位流氓熊猫，路线
    (1,1) → (2,2) → (3,1)），路线分记成改动前的代码算出来的 20.356；界面上读到的三只和算的一样，按 A 确认首发。
    """
    sw = make_lair_session([starter_screen(fake_images), cursor(fake_images, 0)])
    lair = starters(sw)
    run_plan_module().plan_run(sw, "tapu-lele")
    assert module._select_starter(sw) is False
    assert controller.pressed == ["A"]
    assert sw.game.lock_pokemon_index == 0
    assert sw.game.rental_pool == lair.candidates()
    assert sw.game.candidates == ["pangoro", "galvantula", "maractus"]
    assert sw.game.maps is not None
    assert sw.game.maps["route"] == ROUTE
    assert sw.game.route_score == pytest.approx(20.355610916828724)
    assert sw.game.stage_score == 0.0
    assert sw.game.boss_score == 0.0
    assert "pangoro" in sw.game.state_file.read_text(encoding="utf-8")


def test_select_starter_does_not_replan_when_rentals_on_screen_match_the_plan(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """界面上的三只（readers.read_rentals）和 game.candidates 一样：直接选首发，不再算（planned 不变，
    日志里没有「对不上」）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([starter_screen(fake_images), cursor(fake_images, 0)])
    starters(sw)
    run_plan_module().plan_run(sw, "tapu-lele")
    sentinel: list[Choice] = [("scientist", True)]
    sw.game.planned = list(sentinel)
    module._select_starter(sw)
    assert sw.game.planned == sentinel
    assert not any("对不上" in message for message in logged(caplog))


def test_select_starter_replans_with_extra_random_numbers_when_rentals_on_screen_differ(
    make_lair_session: SessionFactory,
    starters: Starters,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    controller: Any,
) -> None:
    """界面上的三只（galvantula、maractus、cofagrigus）和算的（pangoro、galvantula、maractus）不一样：
    照原来的 _matching_lair 多取 1 个随机数重算（这样算出来的前三只和界面一样），日志写明对不上，
    game.candidates 换成界面上的，从选首发起重新算：地图是 2x3，首发第 3 位 cofagrigus，路线 (1,1) → (2,3) → (3,3)，
    planned 换成新的（抓不换、抓不换、抓换，改动前的代码算出来的）；按 DDOWN 把光标移到第 3 位再按 A。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session(
        [
            starter_screen(fake_images),
            cursor(fake_images, 0),
            cursor(fake_images, 1),
            cursor(fake_images, 2),
        ]
    )
    starters(sw)
    run_plan_module().plan_run(sw, "tapu-lele")
    assert sw.game.candidates == ["pangoro", "galvantula", "maractus"]
    shown = ["galvantula", "maractus", "cofagrigus"]
    monkeypatch.setattr(readers, "read_rentals", lambda sw: list(shown))
    assert module._select_starter(sw) is False
    assert sw.game.lock_path is False
    assert sw.game.candidates == shown
    assert sw.game.lock_pokemon_index == 2
    assert sw.game.maps is not None
    assert sw.game.maps["type"] == "2x3"
    assert sw.game.maps["route"] == [[0, 0], [1, 1], [2, 3], [3, 3], [4, 0]]
    assert sw.game.planned == [("catch", False), ("catch", False), ("catch", True)]
    assert any("对不上" in message for message in logged(caplog))
    assert controller.pressed == ["DDOWN", "DDOWN", "A"]


def no_memory_starter_session(
    make_log: Callable[..., Any],
    make_screen: Callable[..., Any],
    controller: Any,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    shown: list[str],
    cursors: list[int],
) -> LairSession:
    """没破解（has_memory 是 False）的机器：readers.read_rentals 给 shown，屏幕依次是选首发界面和 cursors 里每个位置的光标。
    run_plan.matching_lair 换成一调用就报错的函数：没破解不该按 seed 重算。
    """

    def forbid(*args: object) -> object:
        raise AssertionError("没破解不该重算")

    monkeypatch.setattr(run_plan_module(), "matching_lair", forbid)
    monkeypatch.setattr(readers, "read_rentals", lambda sw: list(shown))
    screen = make_screen([starter_screen(fake_images), *(cursor(fake_images, i) for i in cursors)])
    sw = LairSession("test", Devices(screen, controller, None), make_log())
    assert sw.has_memory is False
    return sw


def test_select_starter_without_memory_selects_highest_starter_score_and_logs_three_scores(
    make_log: Callable[..., Any],
    make_screen: Callable[..., Any],
    controller: Any,
    fake_images: ImageFactory,
    fake_notes: FakeNotes,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """没破解：界面上三只是 pangoro、rhydon、maractus，首领 tapu-lele，Scorer.starter_score 依次是 3.64、4.14、3.08
    （用现有的 Scorer 跑出来的）。选最高的 rhydon（lock_pokemon_index 是 1）：光标在第 1 只，按 DDOWN 一次、A，返回 False；
    日志里写三只的分数；不读 seed。
    """
    caplog.set_level(logging.DEBUG)
    sw = no_memory_starter_session(
        make_log,
        make_screen,
        controller,
        fake_images,
        monkeypatch,
        ["pangoro", "rhydon", "maractus"],
        [0, 1],
    )
    assert module._select_starter(sw) is False
    assert sw.game.lock_pokemon_index == 1
    assert controller.pressed == ["DDOWN", "A"]
    text = "\n".join(logged(caplog))
    for score in ("3.64", "4.14", "3.08"):
        assert score in text
    assert "read_seed" not in fake_notes.calls


def test_select_starter_without_memory_records_chosen_pokemon_as_own_in_game_team(
    make_log: Callable[..., Any],
    make_screen: Callable[..., Any],
    controller: Any,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """没破解：选完首发 game.team[0] 是选中的 rhydon、满血。没破解时第一场战斗 game.team 本来是空的，
    而 screen_battle.read_team 要 game.team[0] 才知道自己带的是哪只。
    """
    sw = no_memory_starter_session(
        make_log,
        make_screen,
        controller,
        fake_images,
        monkeypatch,
        ["pangoro", "rhydon", "maractus"],
        [0, 1],
    )
    sw.game.team = []
    module._select_starter(sw)
    assert sw.game.team[0] == ("rhydon", 1.0)


def test_select_starter_without_memory_skips_unreadable_card(
    make_log: Callable[..., Any],
    make_screen: Callable[..., Any],
    controller: Any,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """没破解：第 1 张卡片认不出（""），在读得出的 pangoro（3.64）和 rhydon（4.14）里选 rhydon：
    lock_pokemon_index 是 2，光标从第 1 只往下按两次 DDOWN 再按 A。
    """
    sw = no_memory_starter_session(
        make_log,
        make_screen,
        controller,
        fake_images,
        monkeypatch,
        ["", "pangoro", "rhydon"],
        [0, 1, 2],
    )
    module._select_starter(sw)
    assert sw.game.lock_pokemon_index == 2
    assert controller.pressed == ["DDOWN", "DDOWN", "A"]
    assert sw.game.team[0] == ("rhydon", 1.0)


def test_select_starter_without_memory_selects_first_when_no_card_is_readable(
    make_log: Callable[..., Any],
    make_screen: Callable[..., Any],
    controller: Any,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """没破解：三张卡片都认不出：选第一只（lock_pokemon_index 是 0），光标已经在第 1 只，只按 A。"""
    sw = no_memory_starter_session(
        make_log, make_screen, controller, fake_images, monkeypatch, ["", "", ""], [0]
    )
    assert module._select_starter(sw) is False
    assert sw.game.lock_pokemon_index == 0
    assert controller.pressed == ["A"]


# ---------------------------------------------------------------- _move_starter_cursor


def test_move_starter_cursor_pushes_down_until_cursor_reaches_locked_starter(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """选好的首发是第 3 只、光标在第 1 只：按 DDOWN 两次，光标每次往下一只，到了就停；按过的键是 DDOWN、DDOWN。"""
    sw = make_lair_session([cursor(fake_images, 0), cursor(fake_images, 1), cursor(fake_images, 2)])
    prepare_run(sw)
    sw.game.lock_pokemon_index = 2
    module._move_starter_cursor(sw)
    assert controller.pressed == ["DDOWN", "DDOWN"]


def test_move_starter_cursor_does_not_press_when_cursor_is_already_on_starter(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """光标已经在选好的首发上：一个键都不按。"""
    sw = make_lair_session([cursor(fake_images, 0)])
    prepare_run(sw)
    module._move_starter_cursor(sw)
    assert controller.pressed == []


def test_move_starter_cursor_raises_timeout_error_when_cursor_never_visible(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, fake_images: ImageFactory
) -> None:
    """一直看不到光标：抛 TimeoutError，报错里有「选宝可梦的光标」。"""
    sw = make_lair_session([plain(fake_images)])
    prepare_run(sw)
    with pytest.raises(TimeoutError, match="选宝可梦的光标$"):
        module._move_starter_cursor(sw)


def test_move_starter_cursor_raises_timeout_error_when_cursor_never_moves(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """按了 DDOWN 光标也一直不动：抛 TimeoutError，报错里有「选宝可梦的光标移一格」。"""
    sw = make_lair_session([cursor(fake_images, 0)])
    prepare_run(sw)
    sw.game.lock_pokemon_index = 1
    with pytest.raises(TimeoutError, match="选宝可梦的光标移一格"):
        module._move_starter_cursor(sw)
    assert set(controller.pressed) == {"DDOWN"}


def test_move_starter_cursor_raises_runtime_error_when_cursor_keeps_missing_starter(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
) -> None:
    """每次按完光标都落在第 1、2 只之间来回跳，按满 3 次还没到第 3 只：抛 RuntimeError，
    报错里有「选宝可梦的光标移了 3 次，还是没到第 3 只」。
    """
    sw = make_lair_session([cursor(fake_images, index) for index in (0, 1, 0, 1)])
    prepare_run(sw)
    sw.game.lock_pokemon_index = 2
    with pytest.raises(RuntimeError, match="选宝可梦的光标移了 3 次，还是没到第 3 只"):
        module._move_starter_cursor(sw)


# ---------------------------------------------------------------- _select_path 读地图类型（有 seed）


def test_select_path_keeps_route_when_locked_and_route_exists(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """kept 是 True（锁定的图）而且已经有路线：不读地图类型（一张图都不截），沿用路线，日志里有「沿用上一局的路线规划」。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    prepare_run(sw)
    module._select_path(sw, True)
    assert sw.frames == []
    assert sw.game.maps is not None
    assert sw.game.maps["route"] == ROUTE
    assert any("沿用上一局的路线规划" in message for message in logged(caplog))


def second_row_maps(sw: LairSession) -> Maps:
    """地图类型-2x2.jpg 上第 2 层四列依次是飞行、钢、格斗、电；第 3 层都是冰（glalie）：
    把这一局的 maps 里第 2、3 层的遭遇换成对得上这张截图的，MapTypeReader 才认得出来。
    """
    maps = sw.game.maps
    assert maps is not None
    rentals = sw.data.rental_pokemon()
    for row, names in (("2", ["noctowl", "klang", "machoke", "raichu"]), ("3", ["glalie"] * 4)):
        maps["rows"][row] = [
            {"col": col, "type": rentals[name]["type_ids"][0], "encounter": name}
            for col, name in enumerate(names)
        ]
    return maps


def test_select_path_reads_map_type_keeps_route_and_saves_picture_when_type_matches(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """画面上的地图类型（2x2）和 seed 算的一样：路线不变，不记警告；这种类型、这个布局的路线图存了一张
    （日志目录/maps/2x2-4.jpg）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([MAP_2X2, MAP_2X2, FORK])
    prepare_run(sw)
    long_map_timeout(sw, monkeypatch)
    maps = second_row_maps(sw)
    module._select_path(sw, False)
    assert maps["type"] == "2x2"
    assert maps["route"] == ROUTE
    assert (sw.log.directory / "maps" / "2x2-4.jpg").exists()
    assert not any("按画面上的重新选路线" in message for message in logged(caplog))


def test_select_path_reads_map_type_reselects_route_when_screen_type_differs_from_seed(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """seed 算的是 2x3、画面上是 2x2：日志里有警告，类型改成画面上的 2x2，按 2x2 重新选路线
    （首发不变，路线是 (1,1) → (2,2) → (3,1)），状态存盘。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session([MAP_2X2, MAP_2X2, FORK])
    prepare_run(sw)
    long_map_timeout(sw, monkeypatch)
    maps = second_row_maps(sw)
    maps["type"] = cast(MapType, "2x3")
    maps["route"] = [[0, 0], [1, 0], [2, 0], [3, 0], [4, 0]]
    module._select_path(sw, False)
    assert maps["type"] == "2x2"
    assert maps["route"] == ROUTE
    assert sw.game.lock_pokemon_index == 0
    messages = logged(caplog)
    assert any(
        "画面上的地图类型是 2x2，seed 算出来的是 2x3，按画面上的重新选路线" in message
        for message in messages
    )
    assert "type: 2x2" in sw.game.state_file.read_text(encoding="utf-8")


def test_select_path_reads_map_type_assigns_route_when_there_is_none_yet(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    """类型一样但还没有路线（route 是空的）：按画面上的类型选路线，路线是 (1,1) → (2,2) → (3,1)。"""
    sw = make_lair_session([MAP_2X2, MAP_2X2, FORK])
    prepare_run(sw)
    long_map_timeout(sw, monkeypatch)
    maps = second_row_maps(sw)
    maps["route"] = []
    module._select_path(sw, False)
    assert maps["route"] == ROUTE


def test_select_path_reads_map_type_does_not_overwrite_saved_picture(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    """这张路线图已经存过了：不再覆盖（文件内容不变）。"""
    sw = make_lair_session([MAP_2X2, MAP_2X2, FORK])
    prepare_run(sw)
    long_map_timeout(sw, monkeypatch)
    second_row_maps(sw)
    picture = sw.log.directory / "maps" / "2x2-4.jpg"
    picture.parent.mkdir(parents=True)
    picture.write_bytes(b"old")
    module._select_path(sw, False)
    assert picture.read_bytes() == b"old"


def test_select_path_reads_map_type_raises_timeout_error_when_screen_stays_black(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, fake_images: ImageFactory
) -> None:
    """开场黑屏一直不结束：抛 TimeoutError，报错里有「开场黑屏结束」。"""
    sw = make_lair_session([black(fake_images)])
    prepare_run(sw)
    with pytest.raises(TimeoutError, match="开场黑屏结束"):
        module._select_path(sw, False)


def test_select_path_reads_map_type_raises_timeout_error_when_route_screen_never_appears(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """一直看到的是地图类型画面，「要走哪条路」一直不出现：抛 TimeoutError，报错里有「路线图一直没有出现」。"""
    sw = make_lair_session([MAP_2X2])
    prepare_run(sw)
    second_row_maps(sw)
    with pytest.raises(TimeoutError, match="路线图一直没有出现"):
        module._select_path(sw, False)


def test_select_path_reads_map_type_raises_runtime_error_when_no_type_was_read(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """路线图出现之前一张认出地图类型的图都没有（直接就是「要走哪条路」）：抛 RuntimeError，报错里有「没读到路线图类型」。"""
    sw = make_lair_session([FORK])
    prepare_run(sw)
    with pytest.raises(RuntimeError, match="没读到路线图类型"):
        module._select_path(sw, False)


# ---------------------------------------------------------------- run_plan.matching_lair


def test_matching_lair_returns_lair_when_first_three_match(
    make_lair_session: SessionFactory,
) -> None:
    """按 seed 算的前 3 只租借和界面上的一样：返回不多取随机数的 Lair。"""
    sw = make_lair_session()
    lair = run_plan_module().matching_lair(sw, SEED, ["pangoro", "galvantula", "maractus"])
    assert lair.candidates()[:3] == ["pangoro", "galvantula", "maractus"]


def test_matching_lair_draws_extra_random_numbers_when_first_try_does_not_match(
    make_lair_session: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """界面上的 3 只是多取 1 个随机数算出来的（galvantula、maractus、cofagrigus）：对上之后返回那个 Lair，
    日志里有「开头多取 1 个随机数后对上了」的警告。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    shown = ["galvantula", "maractus", "cofagrigus"]
    lair = run_plan_module().matching_lair(sw, SEED, shown)
    assert lair.candidates()[:3] == shown
    assert any("开头多取 1 个随机数后对上了" in message for message in logged(caplog))


def test_matching_lair_raises_runtime_error_when_nothing_matches(
    make_lair_session: SessionFactory,
) -> None:
    """多取 0 到 lair_extra_max 个随机数都对不上界面上的 3 只：抛 RuntimeError，报错里有「对不上」。"""
    sw = make_lair_session()
    with pytest.raises(RuntimeError, match="对不上"):
        run_plan_module().matching_lair(sw, SEED, ["没有", "这三", "只"])


# ---------------------------------------------------------------- _path_diagram、_name、_display_width


def test_path_diagram_draws_four_lines_with_chosen_route_marked(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """路线图画成 4 行：中文名，选的路线上的节点前面加 *，中间是 2x2 的连线，最后是首领。"""
    sw = make_lair_session()
    prepare_run(sw)
    assert module._path_diagram(sw) == [
        "     ┌心蝙蝠─────┬──冻原熊──────┬─爆炸头水牛─┐",
        "起点─┤           └──肯泰罗─────┐╞═*狃拉──────┼─卡璞・蝶蝶",
        "     └*斧牙龙────┬──*龟足巨铠──┼┼─煤炭龟─────┤",
        "                 └──堵拦熊─────┘└─战舞郎─────┘",
    ]


@pytest.mark.parametrize("map_type", ["2x3", "3x2"])
def test_path_diagram_uses_link_lines_of_the_map_type(
    make_lair_session: SessionFactory, prepare_run: PrepareRun, map_type: str
) -> None:
    """地图类型是 2x3、3x2 时连线和 2x2 的不一样：画出来还是 4 行，起点那一段不变，连线不是 2x2 的那一套。"""
    sw = make_lair_session()
    prepare_run(sw)
    default = module._path_diagram(sw)
    assert sw.game.maps is not None
    sw.game.maps["type"] = cast(MapType, map_type)
    lines = module._path_diagram(sw)
    assert len(lines) == 4
    assert lines != default
    assert [line[:5] for line in lines] == [line[:5] for line in default]


def test_name_adds_form_in_brackets_for_regional_forms(make_lair_session: SessionFactory) -> None:
    """_name：宝可梦的中文名；name_id 以 -galar 结尾的在后面标「（伽勒尔）」，-alola 标「（阿罗拉）」，
    其他的不标。
    """
    sw = make_lair_session()
    plain_name = sw.data.pokemon_object("raichu").name(sw.config.language)
    assert module._name(sw, "raichu") == plain_name
    assert module._name(sw, "raichu-alola").endswith("（阿罗拉）")
    assert module._name(sw, "weezing-galar").endswith("（伽勒尔）")


@pytest.mark.parametrize(
    ("text", "width"), [("ab", 2), ("斧牙龙", 6), ("a斧", 3), ("ｘ", 2), ("", 0)]
)
def test_display_width_counts_wide_characters_as_two_columns(text: str, width: int) -> None:
    """_display_width：中文和全角字符算 2 列，半角字符算 1 列，空字符串是 0。"""
    assert module._display_width(text) == width
