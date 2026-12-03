"""scan 步骤：开着主菜单存档、读身边的宝可梦，没闪光就开收野餐刷新，有闪光就推送并去抓。

存档（save_in_menu、close_save_dialog）用真的，跑在一个主菜单的画面模型上；开收野餐、开主菜单、
退回野外换成假的（它们自己的行为在 sv 的 test_actions.py 里测），假的会改画面模型的状态。
"""

from collections.abc import Callable
from typing import Any

import pytest

from control_switch.games.sv.outbreak.steps import scan

PokemonFactory = Callable[..., dict[str, Any]]


def set_outbreak_as_configured(ob: Any) -> None:
    """把存档块里要刷的那个大量出现摆成 config 里的种类、形态、中心（initialize 改完之后的样子）。"""
    config = ob.sw.config
    ob.store.set_int(ob.keys.SPECIES, ob.sw.blocks.species_id(config.species))
    ob.store.set_byte(ob.keys.FORM, config.form)
    ob.store.set_floats(ob.keys.CENTER, config.center)


def start(
    ob: Any,
    make_save_menu: Callable[..., Any],
    found: list[dict[str, Any]],
    sandwich_age: float | None = 0.0,
    phase: str = "menu",
) -> Any:
    """摆好：主菜单开着；身边读到 found；三明治是 sandwich_age 秒之前吃的（None 是还没吃过）。"""
    world = make_save_menu(phase=phase)

    def set_phase(phase: str) -> Callable[[], None]:
        return lambda: setattr(world, "phase", phase)

    ob.stub("open_picnic", set_phase("picnic"))
    ob.stub("close_picnic", set_phase("overworld"))
    ob.stub("main_menu_open", set_phase("menu"))
    ob.stub("exit_to_overworld", set_phase("overworld"))
    ob.put_overworld(found)
    set_outbreak_as_configured(ob)
    ob.sw.sandwich_at = None if sandwich_age is None else ob.stage.clock.now - sandwich_age
    ob.sw.blocks.locate()
    return world


def test_scan_without_shiny_refreshes_and_returns_scan_with_main_menu_open(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """身边没有闪光：开野餐、收野餐、再开主菜单，开着主菜单等 spawn_wait 秒，返回 "scan"；结束时主菜单开着，
    不推送。
    """
    world = start(ob, make_save_menu, [make_pokemon(), make_pokemon("百变怪", ec=5)])
    assert scan(ob.sw) == "scan"
    names = [
        entry[0]
        for entry in ob.log
        if entry[0] in ("open_picnic", "close_picnic", "main_menu_open")
    ]
    assert names == ["open_picnic", "close_picnic", "main_menu_open"]
    assert ("sleep", ob.sw.config.spawn_wait, True) in ob.log
    assert world.menu_open()
    assert world.phase == "menu"
    assert ob.sent == []


@pytest.mark.parametrize(
    ("ribbons", "scale"),
    [("稀有证章", 128), ("", 128), ("", 0), ("", 255), ("午后证章、稀有证章", 3)],
    ids=["with-mark", "no-mark", "smallest", "largest", "two-marks"],
)
def test_scan_goes_to_capture_for_any_shiny_whatever_its_marks_and_scale(
    ob: Any,
    make_save_menu: Callable[..., Any],
    make_pokemon: PokemonFactory,
    get_field: Callable[[Any, str], Any],
    ribbons: str,
    scale: int,
) -> None:
    """身边有闪光：不管有没有证章、体型是多少，都返回 "capture"，把它记成 sw.target；这时不开野餐。"""
    start(
        ob,
        make_save_menu,
        [make_pokemon(), make_pokemon(shiny=True, ec=777, ribbons=ribbons, scale=scale)],
    )
    assert scan(ob.sw) == "capture"
    assert ob.sw.target is not None
    assert get_field(ob.sw.target, "ec") == 777
    assert ob.calls("open_picnic") == []


def test_scan_waits_for_save_dialog_before_going_to_capture(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """刷到闪光去抓之前，要等到「存好了」的对话出来（存档真的存完了）才返回，不能存档块一变就走
    （capture 一开头就关游戏，存档写到一半关掉会丢）。
    """
    world = start(ob, make_save_menu, [make_pokemon(shiny=True)])
    assert scan(ob.sw) == "capture"
    assert ob.stage.clock.now >= world.dialog_at


def test_scan_shiny_push_has_marks_and_scale_and_no_picture(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """关了自动抓时刷到闪光的推送：文字里有证章的名字和体型的数值，不带图（这时停在主菜单上，画面里没有那只宝可梦）。"""
    ob.sw.config.capture = False
    start(ob, make_save_menu, [make_pokemon("斯魔茶", shiny=True, ribbons="稀有证章", scale=201)])
    scan(ob.sw)
    assert len(ob.sent) == 1
    text = ob.sent[0].text
    assert "稀有证章" in text
    assert "体型" in text
    assert "201" in text
    assert "斯魔茶" in text
    assert not ob.sent[0].files


def test_scan_shiny_sends_nothing_when_going_to_capture(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """要去抓的时候刷到闪光不推送：抓到之后 capture 推送一条就够了。"""
    start(ob, make_save_menu, [make_pokemon(shiny=True)])
    assert scan(ob.sw) == "capture"
    assert not ob.sent


def test_scan_shiny_push_says_no_mark_when_it_has_none(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """没有奖章的闪光：推送里也写奖章（没有），体型照写。"""
    ob.sw.config.capture = False
    start(ob, make_save_menu, [make_pokemon(shiny=True, ribbons="", scale=7)])
    scan(ob.sw)
    text = ob.sent[0].text
    assert "奖章：没有" in text
    assert "体型" in text
    assert "7" in text


def test_scan_targets_filter_by_species_name(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """config.targets 写了种类名：只有这些种类的闪光才去抓；别的种类的闪光当没看见，照常刷新。"""
    ob.sw.config.targets = ("斯魔茶",)
    start(ob, make_save_menu, [make_pokemon("百变怪", shiny=True, ec=5)])
    assert scan(ob.sw) == "scan"
    assert ob.sw.target is None
    assert ob.sent == []


def test_scan_targets_filter_lets_the_wanted_species_through(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """targets 里有的种类的闪光：去抓。"""
    ob.sw.config.targets = ("斯魔茶",)
    start(
        ob,
        make_save_menu,
        [make_pokemon("百变怪", shiny=True, ec=5), make_pokemon("斯魔茶", shiny=True, ec=6)],
    )
    assert scan(ob.sw) == "capture"


def test_scan_exits_to_overworld_before_going_to_sandwich_when_it_expired(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """三明治吃了超过 sandwich_seconds：先退回野外（做三明治要从野外开始），返回 "sandwich"；不开野餐。"""
    start(ob, make_save_menu, [make_pokemon()], sandwich_age=ob.sw.config.sandwich_seconds + 1)
    assert scan(ob.sw) == "sandwich"
    assert [entry[0] for entry in ob.log if entry[0].startswith(("exit", "open"))] == [
        "exit_to_overworld"
    ]


def test_scan_goes_to_sandwich_when_none_was_made_yet(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """还没做过三明治（sandwich_at 是 None）：先退回野外，返回 "sandwich"。"""
    start(ob, make_save_menu, [make_pokemon()], sandwich_age=None)
    assert scan(ob.sw) == "sandwich"
    assert ob.calls("exit_to_overworld") == [("exit_to_overworld",)]


def test_scan_never_goes_to_sandwich_when_sandwich_power_is_empty(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """sandwich_power 空着（不做三明治）：三明治再久也不去做，照常刷新返回 "scan"。"""
    ob.sw.config.sandwich_power = ""
    start(ob, make_save_menu, [make_pokemon()], sandwich_age=None)
    assert scan(ob.sw) == "scan"
    assert ob.calls("exit_to_overworld") == []


def test_scan_logs_the_scale_of_the_shiny_it_found(
    ob: Any,
    make_save_menu: Callable[..., Any],
    make_pokemon: PokemonFactory,
    log_messages: list[str],
) -> None:
    """找到闪光时写的日志里有体型的数值（和证章写在一起）。"""
    start(ob, make_save_menu, [make_pokemon(shiny=True, ribbons="稀有证章", scale=201)])
    scan(ob.sw)
    assert any("体型" in line and "201" in line and "稀有证章" in line for line in log_messages)


def test_scan_opens_the_main_menu_first_when_it_starts_in_the_overworld(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """进来时主菜单没开（刚启动、刚做完三明治）：先开主菜单，再按 R 存档。"""
    start(ob, make_save_menu, [make_pokemon()], phase="overworld")
    scan(ob.sw)
    opened = ob.log.index(("main_menu_open",))
    assert opened < ob.log.index(("click", "R"))


def test_scan_goes_back_to_initialize_when_the_game_replaced_the_outbreak(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """过了零点游戏把大量出现换了一批（种类变了）：没有闪光时不再开收野餐，返回 "initialize" 重新设。"""
    start(ob, make_save_menu, [make_pokemon("百变怪", ec=5)])
    ob.store.set_int(ob.keys.SPECIES, 94)
    assert scan(ob.sw) == "initialize"
    assert ob.calls("open_picnic") == []
    assert ob.sent == []


def test_scan_goes_back_to_initialize_when_the_outbreak_moved(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """种类没变但中心换了地方，也回 "initialize"。"""
    start(ob, make_save_menu, [make_pokemon()])
    ob.store.set_floats(ob.keys.CENTER, (1500.0, 108.0, -429.0))
    assert scan(ob.sw) == "initialize"


def test_scan_catches_a_shiny_first_even_if_the_outbreak_was_replaced(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """大量出现被换掉的那一轮身边正好有闪光：先去抓。"""
    start(ob, make_save_menu, [make_pokemon(shiny=True)])
    ob.store.set_int(ob.keys.SPECIES, 94)
    assert scan(ob.sw) == "capture"


def test_scan_ignores_the_outbreak_when_setup_is_off(
    ob: Any, make_save_menu: Callable[..., Any], make_pokemon: PokemonFactory
) -> None:
    """config.setup 关着（没让改大量出现）：不比，照常刷新。"""
    start(ob, make_save_menu, [make_pokemon()])
    ob.sw.config.setup = False
    ob.store.set_int(ob.keys.SPECIES, 94)
    assert scan(ob.sw) == "scan"
