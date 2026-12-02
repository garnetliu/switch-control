"""initialize 步骤：退回野外、存档、重启游戏，在标题画面改大量出现的种类、位置和击败数，再进游戏。

重启游戏、进游戏、存档、退回野外换成假的（记在 log 里）；存档块读写用真的，跑在假内存的块表上。
"""

from typing import Any

import pytest

from control_switch.games.sv.outbreak.steps import initialize

SPECIES_SMOOCHUM = 91


def start(ob: Any, actual_field: int | None = None) -> None:
    """摆好：这些操作都换成假的，进游戏之后马上认到野外。

    actual_field：人实际在哪张地图（0 帕底亚、1 北上乡）。内存里的存档块只在存档时才更新，
    所以 save_game 被调用时才把存档块里的地图改成它；不给就不改。
    """
    for name in ("exit_to_overworld", "restart_to_title", "enter_game"):
        ob.stub(name)
    ob.stub(
        "save_game",
        (lambda: ob.store.set_byte(ob.keys.PLAYER_FIELD, actual_field))
        if actual_field is not None
        else None,
    )
    ob.stage.set_verify(is_overworld=lambda: True)


def test_initialize_exits_to_overworld_then_saves_then_restarts_then_returns_sandwich(
    ob: Any,
) -> None:
    """开头先退回野外再存档（启动时可能停在主菜单、盒子、野餐里），然后重启游戏、进游戏；返回 "sandwich"。"""
    start(ob)
    assert initialize(ob.sw) == "sandwich"
    names = [
        entry[0]
        for entry in ob.log
        if entry[0] in ("exit_to_overworld", "save_game", "restart_to_title", "enter_game")
    ]
    assert names == ["exit_to_overworld", "save_game", "restart_to_title", "enter_game"]


def test_initialize_does_not_restart_when_setup_is_off(ob: Any) -> None:
    """config.setup 关着：不重启游戏、不进游戏，直接返回 "sandwich"，内存里什么都不改。"""
    start(ob)
    ob.sw.config.setup = False
    assert initialize(ob.sw) == "sandwich"
    assert ob.calls("restart_to_title") == []
    assert ob.calls("enter_game") == []
    assert ob.memory.writes == []


def test_initialize_writes_species_form_and_center_and_player_position(ob: Any) -> None:
    """改完：这个大量出现的种类、形态是 config 里写的，中心是 config.center，人的坐标也是那里（高度加 center_height）。"""
    start(ob)
    config = ob.sw.config
    initialize(ob.sw)
    assert ob.store.get_int(ob.keys.SPECIES) == SPECIES_SMOOCHUM
    assert ob.store.get_byte(ob.keys.FORM) == config.form
    x, y, z = config.center
    assert ob.store.get_floats(ob.keys.CENTER) == pytest.approx((x, y, z), abs=0.01)
    assert ob.store.get_floats(ob.keys.PLAYER_POSITION) == pytest.approx(
        (x, y + config.center_height, z), abs=0.01
    )


def test_initialize_does_not_write_species_when_it_is_already_right(ob: Any) -> None:
    """种类和形态已经是要刷的：不写种类、形态这两个块。"""
    start(ob)
    ob.store.set_int(ob.keys.SPECIES, SPECIES_SMOOCHUM)
    ob.store.set_byte(ob.keys.FORM, ob.sw.config.form)
    initialize(ob.sw)
    written = {address for address, _ in ob.memory.writes}
    assert ob.store.address(ob.keys.SPECIES) not in written
    assert ob.store.address(ob.keys.FORM) not in written


def test_initialize_raises_when_species_does_not_stick(ob: Any) -> None:
    """种类写进去之后读回来不一样（写不进去）：抛 RuntimeError。"""
    start(ob)
    ob.memory.freeze(ob.store.address(ob.keys.SPECIES))
    with pytest.raises(RuntimeError):
        initialize(ob.sw)


def test_initialize_raises_when_center_does_not_stick(ob: Any) -> None:
    """中心的坐标写进去之后读回来不一样：抛 RuntimeError。"""
    start(ob)
    ob.memory.freeze(ob.store.address(ob.keys.CENTER))
    with pytest.raises(RuntimeError):
        initialize(ob.sw)


def test_initialize_raises_when_player_position_does_not_stick(ob: Any) -> None:
    """人的坐标写进去之后读回来不一样：抛 RuntimeError。"""
    start(ob)
    ob.memory.freeze(ob.store.address(ob.keys.PLAYER_POSITION))
    with pytest.raises(RuntimeError):
        initialize(ob.sw)


def test_initialize_leaves_center_alone_when_none(ob: Any) -> None:
    """config.center 是 None（不挪）：中心和人的坐标都不改。"""
    start(ob)
    ob.sw.config.center = None
    initialize(ob.sw)
    assert ob.store.get_floats(ob.keys.CENTER) == (1000.0, 100.0, -600.0)
    assert ob.store.get_floats(ob.keys.PLAYER_POSITION) == (1.0, 2.0, 3.0)


def test_initialize_leaves_species_alone_when_species_is_empty(ob: Any) -> None:
    """species 空着：不改种类。"""
    start(ob)
    ob.sw.config.species = ""
    initialize(ob.sw)
    assert ob.store.get_int(ob.keys.SPECIES) == 94


def test_initialize_fills_knockouts_up_to_configured_count(ob: Any) -> None:
    """击败数不够 knockout_enough（60）：改成 knockout_count（64）。"""
    start(ob)
    initialize(ob.sw)
    assert ob.store.get_int(ob.keys.KNOCKOUTS) == 64


def test_initialize_does_not_touch_knockouts_when_already_enough(ob: Any) -> None:
    """击败数已经够了（80）：不动。"""
    start(ob)
    ob.store.set_int(ob.keys.KNOCKOUTS, 80)
    initialize(ob.sw)
    assert ob.store.get_int(ob.keys.KNOCKOUTS) == 80
    assert ob.store.address(ob.keys.KNOCKOUTS) not in {a for a, _ in ob.memory.writes}


def test_initialize_does_not_touch_knockouts_when_total_is_too_small(ob: Any) -> None:
    """总数只有 40：改也改不到 60，不改。"""
    start(ob)
    ob.store.set_int(ob.keys.TOTAL, 40)
    initialize(ob.sw)
    assert ob.store.get_int(ob.keys.KNOCKOUTS) == 10


def test_initialize_caps_knockouts_at_total_minus_one(ob: Any) -> None:
    """总数是 63（比 64 小）：改成总数减 1，也就是 62。"""
    start(ob)
    ob.store.set_int(ob.keys.TOTAL, 63)
    initialize(ob.sw)
    assert ob.store.get_int(ob.keys.KNOCKOUTS) == 62


def test_initialize_raises_when_knockouts_do_not_stick(ob: Any) -> None:
    """击败数写进去之后读回来不一样：抛 RuntimeError。"""
    start(ob)
    ob.memory.freeze(ob.store.address(ob.keys.KNOCKOUTS))
    with pytest.raises(RuntimeError):
        initialize(ob.sw)


def test_initialize_raises_when_player_is_not_on_the_region_map(ob: Any) -> None:
    """人不在 config.region 这张地图上：抛 RuntimeError（只改坐标换不了地图）。"""
    start(ob)
    ob.store.set_byte(ob.keys.PLAYER_FIELD, 0)
    with pytest.raises(RuntimeError, match="北上乡"):
        initialize(ob.sw)


# ---- 用户填的值在开头检查：错了马上报错，不要等存档、关游戏、重启之后 ----

BAD_CONFIGS = [
    ("region", "北上乡乡", "region"),
    ("index", -1, "index"),
    ("index", 5, "index"),
    ("species", "不存在的宝可梦", "species"),
    ("throw_ball", "不存在的球", "throw_ball"),
    ("throw_ball", "", "throw_ball"),
    ("keep_ball", "不存在的球", "keep_ball"),
]


@pytest.mark.parametrize(
    ("name", "value", "field"),
    BAD_CONFIGS,
    ids=[f"{name}={value!r}" for name, value, _ in BAD_CONFIGS],
)
def test_initialize_rejects_a_bad_config_value_before_saving_or_restarting(
    ob: Any, name: str, value: Any, field: str
) -> None:
    """config 里这一项填错了：initialize 一开始就抛错（不是存档、关游戏、重启、等了 19 秒之后才抛），
    报错里写明是哪一项。没有关游戏、没有存档。
    """
    start(ob)
    setattr(ob.sw.config, name, value)
    with pytest.raises(ValueError, match=field):
        initialize(ob.sw)
    assert ob.calls("restart_to_title") == []
    assert ob.calls("save_game") == []


def test_initialize_rejects_player_on_wrong_map_before_restarting(ob: Any) -> None:
    """人不在要刷的那张地图上：重启之前就抛错，报错里有地图名，没有关游戏。"""
    start(ob)
    ob.store.set_byte(ob.keys.PLAYER_FIELD, 0)
    with pytest.raises(RuntimeError, match="北上乡"):
        initialize(ob.sw)
    assert ob.calls("restart_to_title") == []


def test_initialize_checks_the_map_after_saving_not_from_the_stale_save_block(ob: Any) -> None:
    """存档块里的地图只在存档时才更新。上次在北上乡存的档，之后人去了帕底亚没存档：存档之前读到的还是北上乡，
    不能就此放行；存档之后读到帕底亚，要在重启之前抛 RuntimeError。
    """
    start(ob, actual_field=0)
    ob.store.set_byte(ob.keys.PLAYER_FIELD, 1)
    with pytest.raises(RuntimeError, match="北上乡"):
        initialize(ob.sw)
    assert ob.calls("save_game") != []
    assert ob.calls("restart_to_title") == []


def test_initialize_does_not_complain_about_a_stale_map_that_saving_fixes(ob: Any) -> None:
    """上次在帕底亚存的档，之后人去了北上乡没存档：存档之前读到的是帕底亚，不能误报；存档之后是北上乡，
    照常重启、返回 "sandwich"。
    """
    start(ob, actual_field=1)
    ob.store.set_byte(ob.keys.PLAYER_FIELD, 0)
    assert initialize(ob.sw) == "sandwich"
    assert ob.calls("restart_to_title") != []
