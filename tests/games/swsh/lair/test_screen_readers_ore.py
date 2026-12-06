"""control_switch.games.swsh.lair.screen_readers 里极矿石的部分：read_ore(sw) -> int | None。

素材是 tests/games/swsh/lair/samples/ore/ 下的样本：同名的 .png（和科学家对话时、右上角显示着极矿石的截图）
和 .json（当时内存读到的极矿石数量，一个整数）。样本是破解的机器上用 swsh/lair-samples 跑出来的，
目录里没有样本时依赖样本的测试一条都不会跑。
"""

import importlib
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import cv2
import numpy as np
import pytest

from control_switch.games.swsh.lair.session import LairSession

screen_readers: ModuleType = importlib.import_module(
    "control_switch.games.swsh.lair.screen_readers"
)

SAMPLES = sorted((Path(__file__).parent / "samples" / "ore").glob("*.png"))
IMAGES = Path(__file__).resolve().parents[3] / "images"
# 右上角没有极矿石数量的真机截图
NO_ORE_PICTURES = [
    "路线上的界面-要走哪条路.jpg",
    "研究员问换不换.jpg",
    "选宝可梦的界面-有对话框.jpg",
    "地图类型-2x2.jpg",
    # 和科学家对话、不用交罚款的几句：右上角不显示极矿石
    "科学家对话-上次途中退出了吧-没有极矿石.jpg",
    "科学家对话-w00-没有极矿石.jpg",
    "科学家对话-x00-没有极矿石.jpg",
]


def noise_picture() -> bytes:
    """一张固定种子的随机噪点图：右上角什么也读不出。"""
    pixels = np.random.default_rng(0).integers(0, 256, (1080, 1920, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", pixels)
    assert ok
    return encoded.tobytes()


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample.stem)
def test_read_ore_matches_the_count_read_from_memory(
    make_screen_session: Callable[[bytes], LairSession], sample: Path
) -> None:
    """样本的截图读出来的极矿石数量，和样本里内存读到的一样。"""
    sw = make_screen_session(sample.read_bytes())
    expected = json.loads(sample.with_suffix(".json").read_text(encoding="utf-8"))
    assert screen_readers.read_ore(sw) == expected


@pytest.mark.parametrize("name", NO_ORE_PICTURES)
def test_read_ore_returns_none_when_top_right_shows_no_ore_count(
    make_screen_session: Callable[[bytes], LairSession], name: str
) -> None:
    """右上角没有极矿石数量的真机截图：返回 None，不抛错。"""
    sw = make_screen_session((IMAGES / name).read_bytes())
    assert screen_readers.read_ore(sw) is None


def test_read_ore_returns_none_on_a_noise_picture(
    make_screen_session: Callable[[bytes], LairSession],
) -> None:
    """随机噪点图（没有任何字）：返回 None，不抛错。"""
    sw = make_screen_session(noise_picture())
    assert screen_readers.read_ore(sw) is None


def test_screen_readers_read_balls_is_empty_on_a_new_session(
    make_screen_session: Callable[[bytes], LairSession],
) -> None:
    """一次选球界面都没看到过（刚建的 session）：read_balls(sw) 返回空字典。"""
    sw = make_screen_session(noise_picture())
    assert screen_readers.read_balls(sw) == {}


def test_screen_readers_read_balls_is_empty_after_start_run_even_if_game_has_balls_from_earlier_run(
    make_screen_session: Callable[[bytes], LairSession],
) -> None:
    """game.balls 里还留着上一局（存档里读回来的）的球数：开始新一局（game.start_run()）之后，
    这一局还没进过选球界面，read_balls(sw) 是空字典，不是上一局的 {"究极球": 20}。
    """
    sw = make_screen_session(noise_picture())
    sw.game.balls = {"究极球": 20}
    sw.game.start_run()
    assert screen_readers.read_balls(sw) == {}
