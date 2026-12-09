"""control_switch.games.swsh.verify.menu_last_item：读菜单最后一项（或指定一项）的文字。

期望值取自搬迁前 menu_last_item 在真机截图上的运行结果。
研究员那张图 OCR 读出两项 ['>是', '定否']（和画面上的字不一样）。
"""

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from control_switch.actions.wait_until import wait_until
from control_switch.games.swsh.verify import menu_last_item
from control_switch.types import Rect
from control_switch.verify import ImageChecker

SessionFactory = Callable[..., Any]

IMAGES = Path(__file__).resolve().parents[3] / "images"
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()
BACKPACKER = (IMAGES / "路线上的界面-遇到了背包客.jpg").read_bytes()

MENU_AREA: Rect = ((0.60, 0.45), (0.90, 0.79))
EMPTY_DIALOG: Rect = ((0.0, 0.0), (0.2, 0.1))


def test_menu_last_item_returns_last_option_text() -> None:
    """有菜单的图：默认返回最后一项的文字。"""
    assert menu_last_item(ImageChecker(RESEARCHER), MENU_AREA) == "定否"


def test_menu_last_item_returns_option_at_given_index() -> None:
    """指定序号时返回那一项。"""
    assert menu_last_item(ImageChecker(RESEARCHER), MENU_AREA, 0) == ">是"


def test_menu_last_item_returns_empty_string_without_menu() -> None:
    """没有菜单的图：返回空字符串。"""
    assert menu_last_item(ImageChecker(BACKPACKER), MENU_AREA) == ""


def test_menu_last_item_returns_empty_string_when_dialog_has_no_text() -> None:
    """传了对话区域而那里没有文字：即使有菜单也返回空字符串。"""
    screen = ImageChecker(RESEARCHER)
    assert screen.read_text(EMPTY_DIALOG, label="对话") == ""
    assert menu_last_item(screen, MENU_AREA, dialog=EMPTY_DIALOG) == ""


def test_menu_last_item_with_index_beyond_options_does_not_break_wait_until(
    make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """防的是：菜单只读出一项（还没出全、或者范围里是别的白框）时，menu_last_item(..., 1) 抛 IndexError。

    join.py 在 wait_until 的条件里写 menu_last_item(screen, rects.lobby_menu, 1) == solo，
    IndexError 会直接穿出 wait_until 让整局出错，而不是接着等菜单出全、到时间抛 TimeoutError。
    文档写的是「没有菜单返回空字符串」，读不到第 index 项也应该当作没有。
    """
    one_option: tuple[Rect, list[tuple[str, Rect]]] = (
        ((0.66, 0.49), (0.83, 0.80)),
        [("发起挑战", ((0.67, 0.50), (0.80, 0.55)))],
    )
    monkeypatch.setattr(
        sys.modules["control_switch.games.swsh.verify.menu_last_item"],
        "find_menu",
        lambda image, area, *, label: one_option,
    )
    sw = make_session([RESEARCHER])
    with pytest.raises(TimeoutError, match="大厅的菜单"):
        wait_until(
            sw,
            lambda screen: menu_last_item(screen, MENU_AREA, 1) == "发起单人挑战！",
            "大厅的菜单",
            timeout=0.3,
        )
