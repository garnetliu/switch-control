"""control_switch.games.swsh.verify.menu_options：读菜单的所有选项，光标的箭头单独成行时去掉。"""

import sys
from pathlib import Path

import pytest

from control_switch.games.swsh.verify import menu_options
from control_switch.types import Rect
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[3] / "images"
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()
BACKPACKER = (IMAGES / "路线上的界面-遇到了背包客.jpg").read_bytes()

MENU_AREA: Rect = ((0.60, 0.45), (0.90, 0.79))

ARROW_ROW_RECT: Rect = ((0.67, 0.50), (0.70, 0.55))
YES_RECT: Rect = ((0.67, 0.60), (0.72, 0.65))
NO_RECT: Rect = ((0.67, 0.70), (0.72, 0.75))


def test_menu_options_returns_texts_from_top_to_bottom() -> None:
    """研究员那张图：读出两项 ['>是', '定否']，顺序从上到下。"""
    options = menu_options(ImageChecker(RESEARCHER), MENU_AREA)
    assert [text for text, _ in options] == [">是", "定否"]


def test_menu_options_returns_empty_list_without_menu() -> None:
    """没有菜单的图：返回空列表。"""
    assert menu_options(ImageChecker(BACKPACKER), MENU_AREA) == []


@pytest.mark.parametrize("arrow", [">", "＞", " > ", "›", "》", "〉"])
def test_menu_options_drops_arrow_only_row(monkeypatch: pytest.MonkeyPatch, arrow: str) -> None:
    """光标的箭头被单独认成一行时不算选项：只剩「是」「否」两项。"""
    menu = (
        ((0.66, 0.49), (0.83, 0.80)),
        [(arrow, ARROW_ROW_RECT), ("是", YES_RECT), ("否", NO_RECT)],
    )
    monkeypatch.setattr(
        sys.modules["control_switch.games.swsh.verify.menu_options"],
        "find_menu",
        lambda image, area, *, label: menu,
    )
    assert menu_options(ImageChecker(RESEARCHER), MENU_AREA) == [("是", YES_RECT), ("否", NO_RECT)]


def test_menu_options_keeps_option_starting_with_arrow_symbol() -> None:
    """'>是' 去掉符号后不是空的，照常算选项。"""
    options = menu_options(ImageChecker(RESEARCHER), MENU_AREA)
    assert options[0][0] == ">是"
