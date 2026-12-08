"""control_switch.games.registry：按「游戏/脚本」的名字找到脚本。"""

import pytest

from control_switch.games.registry import SCRIPTS, check_script, load_script
from control_switch.session import Session


@pytest.mark.parametrize("name", ["swsh/lair", "sv/outbreak", "sv/incubator"])
def test_load_script_returns_module_with_steps_including_first_step(name: str) -> None:
    """load_script：返回的模块有 STEPS，里面有每个脚本都从它开始跑的那一步（Session.FIRST_STEP）；
    模块不再有 START（起点由 Session.FIRST_STEP 定）。
    """
    script = load_script(name)
    assert isinstance(script.STEPS, dict)
    assert Session.FIRST_STEP in script.STEPS
    assert not hasattr(script, "START")


@pytest.mark.parametrize("name", ["swsh/lair", "sv/outbreak", "sv/incubator"])
def test_load_script_has_session_subclass_and_no_connect(name: str) -> None:
    """load_script：返回的模块有 SESSION，它是 Session 的子类（不是 Session 本身）；没有 connect。"""
    script = load_script(name)
    assert isinstance(script.SESSION, type)
    assert issubclass(script.SESSION, Session)
    assert script.SESSION is not Session
    assert not hasattr(script, "connect")


@pytest.mark.parametrize("name", ["swsh/lair", "sv/outbreak", "sv/incubator"])
def test_load_script_requires_is_frozenset_of_known_devices(name: str) -> None:
    """load_script：返回的模块有 REQUIRES，是 frozenset，是 {"screen", "controller", "memory"} 的子集。"""
    requires = load_script(name).REQUIRES
    assert isinstance(requires, frozenset)
    assert requires <= {"screen", "controller", "memory"}


@pytest.mark.parametrize("name", ["swsh/lair", "sv/outbreak", "sv/incubator"])
def test_load_script_has_non_empty_title_ids(name: str) -> None:
    """load_script：返回的模块有 TITLE_IDS，不为空。"""
    assert len(load_script(name).TITLE_IDS) > 0


def test_scripts_table_has_all_game_scripts() -> None:
    """SCRIPTS 里正好是 swsh/lair、swsh/lair-samples、sv/outbreak、sv/incubator 四个名字。"""
    assert set(SCRIPTS) == {"swsh/lair", "swsh/lair-samples", "sv/outbreak", "sv/incubator"}


def test_sv_incubator_loads_with_session_class_and_same_title_ids() -> None:
    """sv/incubator 能加载：SESSION 是 IncubatorSession，TITLE_IDS 和 sv/outbreak 一样。"""
    script = load_script("sv/incubator")
    assert script.SESSION.__name__ == "IncubatorSession"
    assert script.TITLE_IDS == load_script("sv/outbreak").TITLE_IDS


def test_sv_incubator_requires_screen_and_controller_but_not_memory() -> None:
    """sv/incubator 的 REQUIRES 正好是 {"screen", "controller"}，没有 memory。"""
    requires = load_script("sv/incubator").REQUIRES
    assert requires == frozenset({"screen", "controller"})
    assert "memory" not in requires


def test_sv_incubator_steps_are_the_four_steps() -> None:
    """sv/incubator 的 STEPS 正好是 initialize、fetch、hatch、release 四步，每一步都能调用。"""
    script = load_script("sv/incubator")
    assert set(script.STEPS) == {"initialize", "fetch", "hatch", "release"}
    assert all(callable(step) for step in script.STEPS.values())


def test_swsh_lair_steps_are_the_six_steps_and_callable() -> None:
    """swsh/lair 的 STEPS 正好是六步（起点 initialize 在里面），每一步都是能调用的函数。"""
    script = load_script("swsh/lair")
    assert Session.FIRST_STEP == "initialize"
    assert set(script.STEPS) == {
        "initialize",
        "join",
        "path",
        "battle",
        "catch",
        "select_pokemon",
    }
    assert all(callable(step) for step in script.STEPS.values())


def test_load_script_unknown_name_exits_listing_available_names() -> None:
    """load_script：不认识的名字抛 SystemExit，报错里列出所有可以用的名字。"""
    with pytest.raises(SystemExit) as error:
        load_script("没有/这个")
    message = str(error.value)
    assert "没有/这个" in message
    assert "swsh/lair" in message
    assert "sv/outbreak" in message
    assert "sv/incubator" in message


def test_check_script_accepts_every_name_in_scripts() -> None:
    """check_script：脚本表里的每个名字都不抛。"""
    for name in SCRIPTS:
        check_script(name)


def test_check_script_unknown_name_exits_listing_available_names() -> None:
    """check_script：不认识的名字抛 SystemExit，报错里有这个名字和所有可以用的名字。"""
    with pytest.raises(SystemExit) as error:
        check_script("没有/这个")
    message = str(error.value)
    assert "没有/这个" in message
    for name in SCRIPTS:
        assert name in message


def test_check_script_does_not_import_the_script_module(monkeypatch: pytest.MonkeyPatch) -> None:
    """check_script 只查名字，不导入脚本（入口在开日志之前先调它）：importlib.import_module 一次都没被调。"""
    imported: list[str] = []
    monkeypatch.setattr(
        "control_switch.games.registry.importlib.import_module", lambda name: imported.append(name)
    )
    check_script("swsh/lair")
    assert imported == []
