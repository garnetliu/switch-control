"""outbreak/actions：存档（save_in_menu、close_save_dialog）、选三明治（load_sandwich）、读大量出现（read_outbreak）。"""

from collections.abc import Callable
from typing import Any

import pytest

from control_switch.games.sv.outbreak.actions import (
    close_save_dialog,
    load_sandwich,
    read_outbreak,
    save_in_menu,
)
from control_switch.games.sv.outbreak.config import OutbreakConfig


def test_save_in_menu_presses_r_then_a_and_returns_as_soon_as_block_changes(
    ob: Any, make_save_menu: Callable[..., Any]
) -> None:
    """主菜单存档：按 R 出确认框，按 A；身边宝可梦那个块变成新的就返回，不等「存好了」的对话（还要 2 秒）。"""
    world = make_save_menu()
    ob.sw.blocks.locate()
    save_in_menu(ob.sw)
    assert ob.clicks() == ["R", "A"]
    assert world.saves == 1
    assert ob.stage.clock.now < world.dialog_at


def test_save_in_menu_presses_a_again_when_first_a_is_swallowed(
    ob: Any, make_save_menu: Callable[..., Any]
) -> None:
    """按「是」的那一下 A 被吞了（确认框还在、存档块没变）：再按一次 A，存上之后返回，按键是 R、A、A。"""
    world = make_save_menu(swallow_a=1)
    ob.sw.blocks.locate()
    save_in_menu(ob.sw)
    assert ob.clicks() == ["R", "A", "A"]
    assert world.saves == 1


def test_close_save_dialog_waits_for_dialog_then_presses_b_back_to_main_menu(
    ob: Any, make_save_menu: Callable[..., Any]
) -> None:
    """存好了的对话还没出来（按了「是」才 0.1 秒）：等它出来，按 B 关掉，回到主菜单，只按一下 B。"""
    world = make_save_menu(phase="prompt")
    world.press("A")
    ob.log.clear()
    close_save_dialog(ob.sw)
    assert ob.clicks() == ["B"]
    assert world.phase == "menu"
    assert ob.stage.clock.now >= world.dialog_at


def test_close_save_dialog_raises_timeout_when_dialog_never_appears(
    ob: Any, make_save_menu: Callable[..., Any]
) -> None:
    """一直没有存好了的对话：等够时间抛 TimeoutError，不按键。"""
    make_save_menu()
    with pytest.raises(TimeoutError):
        close_save_dialog(ob.sw)
    assert ob.clicks() == []


def test_load_sandwich_grass_tiny_power_gives_lettuce_and_two_sour_condiments() -> None:
    """草属性、小小力（data/sandwiches.json 里的 生菜，秘传：酸味料 + 秘传：酸味料）：
    馅料生菜，调味料是必须的秘传加另一个秘传里的第一种，没有还要加的调料。
    """
    recipe = load_sandwich("小小力", "草")
    assert recipe.filling == "生菜"
    assert recipe.condiments == ("秘传：酸味料", "秘传：酸味料")
    assert recipe.effects == ("闪耀力", "称号力", "小小力")


def test_load_sandwich_adds_first_extra_condiment_when_recipe_needs_one() -> None:
    """一般属性、大大力：要多加一种还要加的调料（列表里的第一种胡椒）：豆腐，辣味秘传、咸味秘传、胡椒。"""
    recipe = load_sandwich("大大力", "一般")
    assert recipe.filling == "豆腐"
    assert recipe.condiments == ("秘传：辣味料", "秘传：咸味料", "胡椒")


def test_load_sandwich_raises_value_error_when_no_recipe_matches() -> None:
    """没有这种属性、这种食力的三明治：抛 ValueError，报错里写明属性和食力。"""
    with pytest.raises(ValueError, match="不存在属性.*小小力"):
        load_sandwich("小小力", "不存在属性")


def test_default_sandwich_is_the_tiny_power_grass_one() -> None:
    """默认配置做的三明治是「闪耀力、称号力、小小力」那一种：sandwich_power 是小小力，属性是草。"""
    config = OutbreakConfig()
    assert (config.sandwich_power, config.sandwich_type) == ("小小力", "草")


def test_read_outbreak_reads_every_field_of_the_outbreak(ob: Any) -> None:
    """读北上乡第 0 个大量出现：种类名、形态、发现了没有、击败数、总数、中心的坐标都读出来。"""
    ob.sw.blocks.locate()
    outbreak = read_outbreak(ob.sw, "北上乡", 0)
    assert (outbreak.region, outbreak.number) == ("北上乡", 0)
    assert (outbreak.species, outbreak.form, outbreak.found) == ("鸭嘴火兽", 0, True)
    assert (outbreak.knockouts, outbreak.total) == (10, 100)
    assert outbreak.center == (1000.0, 100.0, -600.0)


def test_read_outbreak_raises_value_error_when_index_is_beyond_active_count(ob: Any) -> None:
    """北上乡现在只有 1 个大量出现，要读第 2 个（index 1）：抛 ValueError。"""
    ob.sw.blocks.locate()
    with pytest.raises(ValueError, match="只有 1 个"):
        read_outbreak(ob.sw, "北上乡", 1)
