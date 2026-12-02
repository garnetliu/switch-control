"""sandwich 步骤：开野餐、走到桌子前、做三明治吃掉、收野餐、开主菜单等刷新。

开收野餐、桌子前的操作、做三明治都换成假的（它们自己的行为在 sv 的测试里），这里验步骤的衔接和顺序。
"""

from typing import Any

import pytest

from control_switch.games.sv.outbreak.steps import sandwich

POWERS = ["闪耀力：草", "称号力：草", "小小力：草"]


def stub_all(ob: Any, recipe_list_opens: bool = True) -> None:
    ob.stub("open_picnic")
    ob.stub("clear_mons_in_front")
    ob.stub("enter_recipe_list", recipe_list_opens)
    ob.stub("make_free_sandwich", POWERS)
    ob.stub("close_picnic")
    ob.stub("main_menu_open")


def test_sandwich_returns_scan_without_pressing_anything_when_no_sandwich_wanted(ob: Any) -> None:
    """sandwich_power 空着：直接返回 "scan"，不按键、不开野餐。"""
    stub_all(ob)
    ob.sw.config.sandwich_power = ""
    assert sandwich(ob.sw) == "scan"
    assert ob.log == []


def test_sandwich_makes_the_configured_sandwich_and_returns_scan(ob: Any) -> None:
    """默认配置（草、小小力）：用生菜和两份酸味秘传做，做完返回 "scan"，并记下吃三明治的时间。"""
    stub_all(ob)
    assert ob.sw.sandwich_at is None
    assert sandwich(ob.sw) == "scan"
    assert ob.calls("make_free_sandwich") == [
        ("make_free_sandwich", "生菜", ["秘传：酸味料", "秘传：酸味料"])
    ]
    assert ob.sw.sandwich_at is not None


def test_sandwich_order_is_picnic_table_make_close_picnic_then_main_menu_then_wait(
    ob: Any,
) -> None:
    """顺序：开野餐 → 桌子前清宝可梦 → 打开食谱列表 → 做 → 收野餐 → 开主菜单 → 开着主菜单等 spawn_wait 秒。"""
    stub_all(ob)
    sandwich(ob.sw)
    names = [
        entry[0]
        for entry in ob.log
        if entry[0] != "click" and entry[0] != "stick" and entry[0] != "sleep"
    ]
    assert names == [
        "open_picnic",
        "clear_mons_in_front",
        "enter_recipe_list",
        "make_free_sandwich",
        "close_picnic",
        "main_menu_open",
    ]
    last_sleep = [entry for entry in ob.log if entry[0] == "sleep"][-1]
    assert last_sleep[1] == ob.sw.config.spawn_wait
    assert ob.log.index(last_sleep) > ob.log.index(("main_menu_open",))


def test_sandwich_error_says_no_ingredients_when_recipe_list_does_not_open(ob: Any) -> None:
    """选了「做料理」之后出了对话、进不了食谱列表：原因是包包里没有材料，报错里要写明「材料」。"""
    stub_all(ob, recipe_list_opens=False)
    with pytest.raises(RuntimeError, match="材料"):
        sandwich(ob.sw)
    assert ob.calls("make_free_sandwich") == []
