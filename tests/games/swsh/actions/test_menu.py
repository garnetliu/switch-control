"""control_switch.games.swsh.actions.menu：把光标移到目标。

期望值取自搬迁前 move_menu_option 在真机截图上的运行结果。
研究员那张图 OCR 读出两项 ['>是', '定否']（和画面上的字不一样），光标在第 0 项。
"""

import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from control_switch.games.swsh.actions.menu import move_menu_option
from control_switch.types import Rect
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[3] / "images"
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()
BACKPACKER = (IMAGES / "路线上的界面-遇到了背包客.jpg").read_bytes()

MENU_AREA: Rect = ((0.60, 0.45), (0.90, 0.79))

SessionFactory = Callable[..., Any]

ARROW_ROW_RECT: Rect = ((0.67, 0.50), (0.70, 0.55))
ARROW_MENU: tuple[Rect, list[tuple[str, Rect]]] = (
    ((0.66, 0.49), (0.83, 0.80)),
    [
        (">", ARROW_ROW_RECT),
        ("是", ((0.67, 0.60), (0.72, 0.65))),
        ("否", ((0.67, 0.70), (0.72, 0.75))),
    ],
)


def nothing() -> None:
    """不移动光标。"""


def test_move_menu_option_index_target_already_selected_does_not_move(
    make_session: SessionFactory,
    controller: Any,
) -> None:
    """目标是序号 0 且光标已经在第 0 项：返回 0，不移动。"""
    sw = make_session([RESEARCHER])
    moves: list[int] = []
    result = move_menu_option(
        sw,
        ImageChecker(RESEARCHER),
        0,
        lambda: moves.append(1),
        "研究员的菜单",
        MENU_AREA,
    )
    assert result == 0
    assert moves == []
    assert controller.pressed == []


def test_move_menu_option_text_target_already_selected_does_not_move(
    make_session: SessionFactory,
) -> None:
    """目标是文字 ">是"（OCR 读出来的原样）且光标已经在这项：返回 0，不移动。"""
    sw = make_session([RESEARCHER])
    moves: list[int] = []
    result = move_menu_option(
        sw,
        ImageChecker(RESEARCHER),
        ">是",
        lambda: moves.append(1),
        "研究员的菜单",
        MENU_AREA,
    )
    assert result == 0
    assert moves == []


def test_move_menu_option_text_target_off_by_one_character_still_matches(
    make_session: SessionFactory,
) -> None:
    """目标文字 ">是吗" 和读出的 ">是" 差一个字，3 个字允许差 1：能对上第 0 项。"""
    sw = make_session([RESEARCHER])
    result = move_menu_option(
        sw, ImageChecker(RESEARCHER), ">是吗", nothing, "研究员的菜单", MENU_AREA
    )
    assert result == 0


def test_move_menu_option_text_target_not_in_menu_raises_runtime_error(
    make_session: SessionFactory,
) -> None:
    """目标文字和所有选项都差得远：抛 RuntimeError，报错里有目标文字和读到的选项。"""
    sw = make_session([RESEARCHER])
    with pytest.raises(RuntimeError, match="找不到「完全不相干的文字」.*定否"):
        move_menu_option(
            sw,
            ImageChecker(RESEARCHER),
            "完全不相干的文字",
            nothing,
            "研究员的菜单",
            MENU_AREA,
        )


def test_move_menu_option_without_menu_raises_runtime_error(make_session: SessionFactory) -> None:
    """图里没有菜单：抛 RuntimeError，报错里有传进去的说明。"""
    sw = make_session([BACKPACKER])
    with pytest.raises(RuntimeError, match="背包客的画面里找不到菜单"):
        move_menu_option(
            sw,
            ImageChecker(BACKPACKER),
            0,
            nothing,
            "背包客的画面",
            MENU_AREA,
        )


@pytest.mark.parametrize("arrow", [">", "＞", " > ", "›", "》", "〉"])
def test_move_menu_option_arrow_only_row_is_not_an_option_for_text_target(
    make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch, arrow: str
) -> None:
    """光标的箭头被单独认成一行时不算选项：目标「否」是第 1 项，不是第 2 项。"""
    menu = (ARROW_MENU[0], [(arrow, ARROW_ROW_RECT), *ARROW_MENU[1][1:]])
    monkeypatch.setattr(
        sys.modules["control_switch.games.swsh.verify.menu_options"],
        "find_menu",
        lambda image, area, *, label: menu,
    )
    seen: list[list[Rect]] = []

    def fake_selected(image: ImageChecker, rects: Sequence[Rect], *, label: str) -> int:
        seen.append(list(rects))
        return 1

    monkeypatch.setattr("control_switch.games.swsh.actions.menu.menu_selected", fake_selected)
    sw = make_session([RESEARCHER])
    result = move_menu_option(
        sw, ImageChecker(RESEARCHER), "否", nothing, "带箭头行的菜单", MENU_AREA
    )
    assert result == 1
    assert seen == [[menu[1][1][1], menu[1][2][1]]]


def test_move_menu_option_arrow_only_row_is_not_counted_in_option_count(
    make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """箭头单独一行时，选项个数是 2（不是 3）：移满 2 次没到目标就报错。"""
    monkeypatch.setattr(
        sys.modules["control_switch.games.swsh.verify.menu_options"],
        "find_menu",
        lambda image, area, *, label: ARROW_MENU,
    )
    results = iter([0, 1] * 4)
    monkeypatch.setattr(
        "control_switch.games.swsh.actions.menu.menu_selected",
        lambda image, rects, *, label: next(results),
    )
    sw = make_session([RESEARCHER])
    with pytest.raises(RuntimeError, match="移了 2 次"):
        move_menu_option(sw, ImageChecker(RESEARCHER), 9, nothing, "带箭头行的菜单", MENU_AREA)


def test_move_menu_option_keeps_regular_option_starting_with_arrow_symbol(
    make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """'>是' 去掉符号后不是空的，照常算选项：研究员那张图有 2 个选项，移满 2 次报错。"""
    results = iter([0, 1] * 4)
    monkeypatch.setattr(
        "control_switch.games.swsh.actions.menu.menu_selected",
        lambda image, rects, *, label: next(results),
    )
    sw = make_session([RESEARCHER])
    with pytest.raises(RuntimeError, match="移了 2 次"):
        move_menu_option(sw, ImageChecker(RESEARCHER), 9, nothing, "研究员的菜单", MENU_AREA)


def test_move_menu_option_raises_when_cursor_moves_every_time_but_never_reaches_target(
    make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """光标每次都换了位置（轮流 0、1），移满选项个数那么多次还没到目标：抛 RuntimeError，有「还是没到」。"""
    results = iter([0, 1] * 4)
    monkeypatch.setattr(
        "control_switch.games.swsh.actions.menu.menu_selected",
        lambda image, rects, *, label: next(results),
    )
    sw = make_session([RESEARCHER])
    with pytest.raises(RuntimeError, match="还是没到第 6 项"):
        move_menu_option(sw, ImageChecker(RESEARCHER), 5, nothing, "研究员的菜单", MENU_AREA)
