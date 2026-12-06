"""screen_readers.read_caught：换不换的界面上读刚抓到的那只的名字，同名不同样子的按路线图这一关的属性挑。

用假截图（fake_images）：caught_name 区域读出什么文字由用例定。
"""

import importlib
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair.session import LairSession

screen_readers: ModuleType = importlib.import_module(
    "control_switch.games.swsh.lair.screen_readers"
)

SessionFactory = Callable[..., LairSession]


def caught_image(fake_images: Any, sw: LairSession, text: str) -> Any:
    return fake_images.image(fake_images.add(texts={sw.config.rects.caught_name: text}))


def stage_with_type(sw: LairSession, type_id: str) -> None:
    """路线图上现在这一关的属性是 type_id。"""
    sw.game.maps = {  # type: ignore[typeddict-item]
        "type": "2x2",
        "layout": None,
        "rows": {"1": [{"col": 0, "type": type_id, "encounter": ""}]},
        "route": [[1, 0]],
        "current_index": 0,
    }


def test_read_caught_returns_pokemon_with_that_name(
    make_lair_session_without_memory: SessionFactory, fake_images: Any
) -> None:
    """名字区域读出「古空棘鱼」：返回 relicanth。"""
    sw = make_lair_session_without_memory()
    assert screen_readers.read_caught(sw, caught_image(fake_images, sw, "古空棘鱼")) == "relicanth"


def test_read_caught_returns_none_when_name_is_empty(
    make_lair_session_without_memory: SessionFactory, fake_images: Any
) -> None:
    """名字区域什么都读不出（空字符串）：返回 None。"""
    sw = make_lair_session_without_memory()
    assert screen_readers.read_caught(sw, caught_image(fake_images, sw, "")) is None


def test_read_caught_returns_none_when_name_matches_no_pokemon(
    make_lair_session_without_memory: SessionFactory, fake_images: Any
) -> None:
    """名字区域读出的不是任何一只租借宝可梦的名字：返回 None。"""
    sw = make_lair_session_without_memory()
    assert screen_readers.read_caught(sw, caught_image(fake_images, sw, "不存在的名字")) is None


@pytest.mark.parametrize(
    ("type_id", "expected"), [("ice", "sandslash-alola"), ("ground", "sandslash")]
)
def test_read_caught_picks_form_by_stage_type_when_name_is_shared(
    make_lair_session_without_memory: SessionFactory,
    fake_images: Any,
    type_id: str,
    expected: str,
) -> None:
    """名字「穿山王」有两种样子（sandslash 是地面，sandslash-alola 是冰、钢）：按路线图这一关的属性挑。"""
    sw = make_lair_session_without_memory()
    stage_with_type(sw, type_id)
    assert screen_readers.read_caught(sw, caught_image(fake_images, sw, "穿山王")) == expected


def test_read_caught_returns_none_when_shared_name_and_no_stage_type(
    make_lair_session_without_memory: SessionFactory, fake_images: Any
) -> None:
    """名字有两种样子、路线图上又没有这一关的属性：分不出，返回 None。"""
    sw = make_lair_session_without_memory()
    sw.game.maps = None
    assert screen_readers.read_caught(sw, caught_image(fake_images, sw, "穿山王")) is None
