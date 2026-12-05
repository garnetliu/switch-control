"""control_switch.games.swsh.lair.screen_readers：没破解的机器看画面认游戏里的数据。

read_rentals 在选宝可梦界面认三只租借宝可梦。素材是 tests/games/swsh/lair/samples/rentals/ 下的样本：
同名的 .png（对话框消失后的截图）和 .json（当时内存读到的三只 name_id），每个样本一条。
样本是破解的机器上开 collect_samples 跑出来的，目录里没有样本时这些测试一条都不会跑。
"""

import copy
import importlib
import json
import logging
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType

import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.session import LairSession
from control_switch.settings import build_settings

RatioRect = tuple[float, float, float, float]
PaintWhite = Callable[[bytes, Sequence[RatioRect]], bytes]


screen_readers: ModuleType = importlib.import_module(
    "control_switch.games.swsh.lair.screen_readers"
)

SAMPLES = sorted((Path(__file__).parent / "samples" / "rentals").glob("*.png"))

# 三张卡片的比例范围：整张卡片、名字（卡片之间的间距是 0.258）
CARD_LEFT = 0.47
CARD_TOPS = (0.14, 0.395, 0.655)
CARD_HEIGHT = 0.25
NAME_TOPS = (0.285, 0.285 + 0.258, 0.285 + 0.258 * 2)
NAME_HEIGHT = 0.047
NAME_LEFT = 0.48
NAME_RIGHT = 0.70


def name_areas() -> list[RatioRect]:
    """三张卡片的名字区域（一行字，不含它下面的特性）。"""
    return [(NAME_LEFT, top, NAME_RIGHT, top + NAME_HEIGHT) for top in NAME_TOPS]


def card_area(index: int) -> RatioRect:
    """第 index 张卡片的整张范围：属性、图标、名字、特性、招式全在里面。"""
    return (CARD_LEFT, CARD_TOPS[index], 1.0, CARD_TOPS[index] + CARD_HEIGHT)


def answer_of(sample: Path) -> list[str]:
    """样本里内存读到的三只 name_id。"""
    return json.loads(sample.with_suffix(".json").read_text(encoding="utf-8"))


@pytest.fixture
def make_screen_session(
    lair_root: Path, make_screen: Callable[..., object], controller: object
) -> Callable[[bytes], LairSession]:
    """返回一个函数：传入截图字节，返回没破解的机器（has_memory 是 False）上的 LairSession，屏幕一直是这张图。"""

    def factory(picture: bytes) -> LairSession:
        devices = Devices(make_screen([picture]), controller, None)  # type: ignore[arg-type]
        sw = LairSession(build_settings({"memory": "none"}), devices)
        assert sw.has_memory is False
        return sw

    return factory


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample.stem)
def test_read_rentals_matches_the_name_ids_read_from_memory(
    make_screen_session: Callable[[bytes], LairSession], paint_white: PaintWhite, sample: Path
) -> None:
    """样本的截图读出来的三只（顺序和界面一样），和样本里内存读到的 name_id 一样；同名不同样子的也分得出来。"""
    sw = make_screen_session(sample.read_bytes())
    assert screen_readers.read_rentals(sw) == answer_of(sample)


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample.stem)
def test_read_rentals_recognizes_by_types_ability_and_moves_when_names_are_unreadable(
    make_screen_session: Callable[[bytes], LairSession], paint_white: PaintWhite, sample: Path
) -> None:
    """三张卡片的名字区域都涂白（名字认不出来）：按属性 + 特性 + 招式照样认出一样的三只。"""
    sw = make_screen_session(paint_white(sample.read_bytes(), name_areas()))
    assert screen_readers.read_rentals(sw) == answer_of(sample)


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample.stem)
def test_read_rentals_returns_empty_string_and_warns_when_a_card_matches_nothing(
    make_screen_session: Callable[[bytes], LairSession],
    paint_white: PaintWhite,
    caplog: pytest.LogCaptureFixture,
    sample: Path,
) -> None:
    """第二张卡片整张涂白（名字、属性、特性、招式都认不出）：这一格是 ""，另外两格不受影响，记了警告。"""
    sw = make_screen_session(paint_white(sample.read_bytes(), [card_area(1)]))
    with caplog.at_level(logging.WARNING):
        result = screen_readers.read_rentals(sw)
    expected = answer_of(sample)
    assert result == [expected[0], "", expected[2]]
    assert [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(list((sw.config.log_dir / "rentals-unrecognized").iterdir())) == 1


def test_read_rentals_returns_empty_string_warns_and_saves_screenshot_when_two_pokemon_match(
    make_screen_session: Callable[[bytes], LairSession],
    paint_white: PaintWhite,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """第一张卡片的名字涂白，全表里又有两只属性、特性、招式完全一样的（数据里给第一张卡片的那只加一个
    除了 name_id 全一样的副本，真实数据里 sudowoodo 和 boldore 就是这样）：挑出来不止一只，
    这一格是 ""，另外两格不受影响，记了警告，log_dir/rentals-unrecognized/ 下存了一张截图。
    """
    sample = SAMPLES[0]
    expected = answer_of(sample)
    sw = make_screen_session(paint_white(sample.read_bytes(), name_areas()[:1]))
    rentals = dict(sw.data.rental_pokemon())
    rentals["clone-of-first"] = copy.deepcopy(rentals[expected[0]])
    monkeypatch.setattr(sw.data, "rental_pokemon", lambda: rentals)
    with caplog.at_level(logging.WARNING):
        result = screen_readers.read_rentals(sw)
    assert result == ["", *expected[1:]]
    assert [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(list((sw.config.log_dir / "rentals-unrecognized").iterdir())) == 1
