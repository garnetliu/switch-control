"""control_switch.games.sv.verify：几个脚本共用的画面判断，用 tests/images/sv/egg/ 里的 1080p 真机截图测。

函数只看传进来的 ImageChecker，不按键、不截图。
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from control_switch.games.sv import verify
from control_switch.games.sv.config import SvConfig
from control_switch.games.sv.types import MenuCursor
from control_switch.types import Rect
from control_switch.verify import ImageChecker

IMAGE_DIR = Path(__file__).resolve().parents[2] / "images" / "sv" / "egg"
MENU_DIR = Path(__file__).resolve().parents[2] / "images" / "sv" / "menu"
CONFIG = SvConfig()
# 选择框的箭头所在的范围，和 verify.is_prompt 里写的一样
PROMPT_AREA: Rect = ((0.7156, 0.5435), (0.762, 0.7194))
_cache: dict[str, ImageChecker] = {}
_menu_cache: dict[str, ImageChecker] = {}


def load(name: str) -> ImageChecker:
    """读真机截图，同一张图只解码一次。"""
    if name not in _cache:
        _cache[name] = ImageChecker((IMAGE_DIR / name).read_bytes())
    return _cache[name]


def load_menu(name: str) -> ImageChecker:
    """读 tests/images/sv/menu/ 里的真机截图，同一张图只解码一次。"""
    if name not in _menu_cache:
        _menu_cache[name] = ImageChecker((MENU_DIR / name).read_bytes())
    return _menu_cache[name]


Predicate = Callable[[ImageChecker], bool]

OVERWORLD = [
    "野外.jpg",
    "野外-骑着.jpg",
    "野外-野餐结束后.jpg",
    "孵化后回到野外.jpg",
    "零区闸口.jpg",
    # 720p（botbase），小地图右上角宝可梦的图标挡住了外圈的绿色那段
    "野外-外圈被图标挡住.jpg",
]
BASKET_TALK = ["篮子-看了一看.jpg", "篮子-已领走蛋.jpg", "篮子-没有蛋.jpg", "篮子-还有蛋.jpg"]
NO_DIALOG = [
    "野外.jpg",
    "野餐.jpg",
    "孵化动画.jpg",
    "食谱-17.jpg",
    "选三明治签.jpg",
    "三明治效果.jpg",
]


def test_images_exist() -> None:
    """测试用的截图都在。"""
    assert (IMAGE_DIR / "野外.jpg").is_file()


@pytest.mark.parametrize("name", BASKET_TALK)
def test_is_dialog_true_on_dialog_with_advance_arrow(name: str) -> None:
    """is_dialog：篮子前的对话（右下角有翻页的小三角，按 A 或 B 往下翻）是 True。"""
    assert verify.is_dialog(load(name), CONFIG) is True


@pytest.mark.parametrize("name", NO_DIALOG)
def test_is_dialog_false_without_dialog_box(name: str) -> None:
    """is_dialog：野外、野餐、孵化动画、食谱、做三明治的画面没有对话框，是 False。"""
    assert verify.is_dialog(load(name), CONFIG) is False


@pytest.mark.parametrize(
    "name",
    [*BASKET_TALK, "孵化-哦.jpg", "桌子菜单.jpg", "结束野餐确认.jpg", "篮子-要领走蛋吗.jpg"],
)
def test_has_dialog_box_true_on_screens_with_dialog_box(name: str) -> None:
    """has_dialog_box：下方有对话框的画面（篮子、孵化、桌子菜单、选择框）是 True。"""
    assert verify.has_dialog_box(load(name), CONFIG) is True


@pytest.mark.parametrize("name", NO_DIALOG)
def test_has_dialog_box_false_without_dialog_box(name: str) -> None:
    """has_dialog_box：没有对话框的画面是 False。"""
    assert verify.has_dialog_box(load(name), CONFIG) is False


@pytest.mark.parametrize("name", ["篮子-要领走蛋吗.jpg", "结束野餐确认.jpg", "地图-飞翔确认.jpg"])
def test_is_prompt_true_on_choice_box(name: str) -> None:
    """is_prompt：对话框带「是 / 否」选择框（要领走蛋吗、结束野餐、飞翔确认）是 True。"""
    assert verify.is_prompt(load(name), CONFIG) is True


@pytest.mark.parametrize("name", [*BASKET_TALK, "孵化-哦.jpg", "桌子菜单.jpg", *NO_DIALOG])
def test_is_prompt_false_without_choice_box(name: str) -> None:
    """is_prompt：普通对话、桌子菜单、没有对话框的画面是 False。"""
    assert verify.is_prompt(load(name), CONFIG) is False


@pytest.mark.parametrize("name", OVERWORLD)
def test_is_overworld_true_on_overworld(name: str) -> None:
    """is_overworld：野外（站着、骑着、野餐结束后、孵化后、零区闸口）右下角有小地图，是 True。"""
    assert verify.is_overworld(load(name), CONFIG) is True


@pytest.mark.parametrize(
    "name",
    [
        "野餐.jpg",
        "战斗菜单.jpg",
        "孵化动画.jpg",
        "选三明治签.jpg",
        "三明治效果.jpg",
        "食谱-17.jpg",
        "盒子-打开.jpg",
    ],
)
def test_is_overworld_false_off_the_field(name: str) -> None:
    """is_overworld：野餐、战斗、孵化动画、做三明治、食谱、盒子的画面是 False。"""
    assert verify.is_overworld(load(name), CONFIG) is False


def test_is_picnic_true_on_picnic_screen() -> None:
    """is_picnic：野餐中没有对话的画面是 True。"""
    assert verify.is_picnic(load("野餐.jpg"), CONFIG) is True


@pytest.mark.parametrize("name", [*BASKET_TALK, *OVERWORLD, "选三明治签.jpg", "三明治效果.jpg"])
def test_is_picnic_false_with_dialog_or_off_picnic(name: str) -> None:
    """is_picnic：篮子的对话（野餐中但有对话框）、野外、做三明治的画面是 False。"""
    assert verify.is_picnic(load(name), CONFIG) is False


def test_menu_row_reads_picnic_row() -> None:
    """menu_row：主菜单-野餐.jpg 光标在第 2 行。"""
    assert verify.menu_row(load("主菜单-野餐.jpg"), CONFIG) == 2


def test_menu_row_reads_box_row() -> None:
    """menu_row：主菜单-盒子-骑着.jpg 光标在第 1 行。"""
    assert verify.menu_row(load("主菜单-盒子-骑着.jpg"), CONFIG) == 1


@pytest.mark.parametrize("name", ["野外.jpg", "野餐.jpg", "盒子-打开.jpg"])
def test_menu_row_is_minus_1_when_not_main_menu(name: str) -> None:
    """menu_row：不是主菜单的画面返回 -1。"""
    assert verify.menu_row(load(name), CONFIG) == -1


@pytest.mark.parametrize("name", ["主菜单-野餐.jpg", "主菜单-盒子-骑着.jpg"])
def test_is_main_menu_true_on_main_menu(name: str) -> None:
    """is_main_menu：主菜单（光标在右边某一行）是 True。"""
    assert verify.is_main_menu(load(name), CONFIG) is True


@pytest.mark.parametrize("name", [*OVERWORLD, "野餐.jpg", "盒子-打开.jpg", "食谱-17.jpg"])
def test_is_main_menu_false_elsewhere(name: str) -> None:
    """is_main_menu：野外、野餐、盒子、食谱画面是 False。"""
    assert verify.is_main_menu(load(name), CONFIG) is False


def test_gradient_arrow_true_on_choice_box_area() -> None:
    """gradient_arrow：选择框的区域里有选中的渐变箭头：篮子-要领走蛋吗.jpg 是 True。"""
    assert (
        verify.gradient_arrow(load("篮子-要领走蛋吗.jpg"), PROMPT_AREA, CONFIG, label="选择框")
        is True
    )


def test_gradient_arrow_false_on_dialog_without_choice_box() -> None:
    """gradient_arrow：只有普通对话、没有选择框的画面，选择框的区域里没有箭头，是 False。"""
    assert (
        verify.gradient_arrow(load("篮子-还有蛋.jpg"), PROMPT_AREA, CONFIG, label="选择框") is False
    )


# 主菜单里光标在每个位置时的真机截图（living 上把光标一格一格移过去截的）
MAIN_MENU_IMAGES = [
    ("主菜单-队伍0.jpg", MenuCursor("party", 0)),
    ("主菜单-队伍1.jpg", MenuCursor("party", 1)),
    ("主菜单-队伍2.jpg", MenuCursor("party", 2)),
    ("主菜单-坐骑.jpg", MenuCursor("ride", 0)),
    ("主菜单-右0-1.jpg", MenuCursor("row", 0)),
    ("主菜单-右0-2.jpg", MenuCursor("row", 0)),
    ("主菜单-右1.jpg", MenuCursor("row", 1)),
    ("主菜单-右2.jpg", MenuCursor("row", 2)),
    ("主菜单-右3.jpg", MenuCursor("row", 3)),
    ("主菜单-右4.jpg", MenuCursor("row", 4)),
    ("主菜单-右5.jpg", MenuCursor("row", 5)),
    ("主菜单-付费新增内容-1.jpg", MenuCursor("paid", 0)),
    ("主菜单-付费新增内容-2.jpg", MenuCursor("paid", 0)),
]
# 不是主菜单、但光标那种黄色在主菜单某一项的位置上占了 0.4 以上的画面（孵蛋脚本里真的出现过）：
# 盒子里放生确认的光标在「是」上（黄色落在右边第 5 行）、盒子里光标在左边队伍栏（落在队伍第 1、2 格）、
# 做三明治选签子（落在队伍第 1 格）
NOT_MAIN_MENU_IMAGES = [
    "盒子-放生确认-光标在是-1.jpg",
    "盒子-放生确认-光标在是-2.jpg",
    "盒子-放生确认-光标在是-3.jpg",
    "盒子-光标在队伍第1格.jpg",
    "盒子-光标在队伍第2格-1.jpg",
    "盒子-光标在队伍第2格-2.jpg",
    "三明治-选签子.jpg",
]


@pytest.mark.parametrize(("name", "expected"), MAIN_MENU_IMAGES)
def test_menu_cursor_reads_the_position_of_the_cursor_on_main_menu(
    name: str, expected: MenuCursor
) -> None:
    """menu_cursor：主菜单的真机截图（队伍 0~2、坐骑、右边 0~5 行、付费新增内容）都读出光标所在的位置。"""
    assert verify.menu_cursor(load_menu(name), CONFIG) == expected


@pytest.mark.parametrize(("name", "expected"), MAIN_MENU_IMAGES)
def test_is_main_menu_true_on_every_main_menu_position(name: str, expected: MenuCursor) -> None:
    """is_main_menu：光标在主菜单的哪一项上都是 True。"""
    assert verify.is_main_menu(load_menu(name), CONFIG) is True


@pytest.mark.parametrize("name", NOT_MAIN_MENU_IMAGES)
def test_menu_cursor_is_none_on_screens_that_only_look_like_the_menu(name: str) -> None:
    """menu_cursor：盒子里放生确认（光标在「是」上）、盒子里光标在队伍栏、选三明治签子这些画面不是主菜单，
    返回 None。
    """
    assert verify.menu_cursor(load_menu(name), CONFIG) is None


@pytest.mark.parametrize("name", NOT_MAIN_MENU_IMAGES)
def test_is_main_menu_false_on_screens_that_only_look_like_the_menu(name: str) -> None:
    """is_main_menu：同上，这些画面不是主菜单，返回 False（open_box 靠它判断「进盒子了没有」）。"""
    assert verify.is_main_menu(load_menu(name), CONFIG) is False


def test_menu_cursor_is_none_right_after_releasing_a_pokemon() -> None:
    """menu_cursor：放生完的对话画面（黄色占比差一点没到）是 None，现在就判对。"""
    assert verify.menu_cursor(load_menu("盒子-放生确认-放生之后.jpg"), CONFIG) is None


@pytest.mark.parametrize("name", ["野外.jpg", "野餐.jpg", "盒子-打开.jpg", "食谱-17.jpg"])
def test_menu_cursor_is_none_on_non_menu_screens(name: str) -> None:
    """menu_cursor：野外、野餐、盒子、食谱画面返回 None。"""
    assert verify.menu_cursor(load(name), CONFIG) is None
