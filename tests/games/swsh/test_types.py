"""control_switch.games.swsh.types：Move、Pokemon、Field。

宝可梦用 src/control_switch/games/swsh/data/ 里真实的 rhydon（钻角犀兽，65 级，努力值全 0，性格系数全 1）。
期望值取自搬迁前 swsh.pokemon、swsh.field 的运行结果。
"""

from collections.abc import Callable
from dataclasses import replace

import pytest

from control_switch.games.swsh.config import SwshConfig
from control_switch.games.swsh.types import Field, Pokemon

MonFactory = Callable[[str], Pokemon]


def test_pokemon_individual_values_are_fixed_to_31(mon: MonFactory) -> None:
    """pokemon_object 取出的宝可梦个体值全是 31，不是 json 里的 15。"""
    assert mon("rhydon").ivs == (31, 31, 31, 31, 31, 31)


def test_pokemon_stats_from_level_ivs_evs_and_nature(mon: MonFactory) -> None:
    """Pokemon.stats：rhydon 的能力值是 HP 231、攻击 194、防御 181、特攻 83、特防 83、速度 77。"""
    assert mon("rhydon").stats == (231, 194, 181, 83, 83, 77)


def test_pokemon_stats_for_another_species(mon: MonFactory) -> None:
    """Pokemon.stats：glalie（65 级）的六项能力值是 199、129、129、129、129、129。"""
    assert mon("glalie").stats == (199, 129, 129, 129, 129, 129)


def test_pokemon_pp_defaults_to_each_move_pp(mon: MonFactory) -> None:
    """Pokemon.pp：不传时等于各招式的 PP。"""
    pokemon = mon("rhydon")
    assert pokemon.pp == [10, 15, 10, 10]
    assert pokemon.pp == [move.pp for move in pokemon.moves]


def test_pokemon_replace_copies_pp_list(mon: MonFactory) -> None:
    """dataclasses.replace 复制宝可梦后，改副本的 PP 不影响原来的。"""
    original = mon("rhydon")
    copy = replace(original)
    copy.pp[0] -= 3
    assert copy.pp == [7, 15, 10, 10]
    assert original.pp == [10, 15, 10, 10]


def test_pokemon_explicit_pp_is_kept_but_copied(mon: MonFactory) -> None:
    """Pokemon.pp：传了就用传的值（复制一份），改传进去的列表不影响宝可梦。"""
    pp = [1, 2, 3, 4]
    pokemon = replace(mon("rhydon"), pp=pp)
    pp[0] = 99
    assert pokemon.pp == [1, 2, 3, 4]


def test_pokemon_name_in_known_language(mon: MonFactory) -> None:
    """Pokemon.name：传 SwshConfig.language 返回中文名，指定 en 返回英文名。"""
    pokemon = mon("rhydon")
    assert pokemon.name(SwshConfig.language) == "钻角犀兽"
    assert pokemon.name("en") == "Rhydon"


def test_pokemon_name_in_unknown_language_returns_name_id(mon: MonFactory) -> None:
    """Pokemon.name：没有这种语言的名字时返回 name_id。"""
    assert mon("rhydon").name("xx") == "rhydon"


def test_pokemon_ability_in_known_language(mon: MonFactory) -> None:
    """Pokemon.ability：传 SwshConfig.language 返回中文特性名，指定 en 返回英文名。"""
    pokemon = mon("rhydon")
    assert pokemon.ability(SwshConfig.language) == "坚硬脑袋"
    assert pokemon.ability("en") == "Rock Head"


def test_pokemon_ability_in_unknown_language_returns_ability_name_id(mon: MonFactory) -> None:
    """Pokemon.ability：没有这种语言的名字时返回 ability_name_id。"""
    assert mon("rhydon").ability("xx") == "rock-head"


def test_move_power_applies_correction_factor(mon: MonFactory) -> None:
    """Move.power：威力乘修正系数，ivysaur 的 solar-beam 是 120 乘 0.5。"""
    move = next(move for move in mon("ivysaur").moves if move.name_id == "solar-beam")
    assert (move.base_power, move.correction_factor) == (120, 0.5)
    assert move.power == 60.0


def test_move_power_without_correction_equals_base_power(mon: MonFactory) -> None:
    """Move.power：修正系数是 1 时等于基础威力，rhydon 的 drill-run 是 80。"""
    move = mon("rhydon").moves[0]
    assert move.name_id == "drill-run"
    assert move.power == 80.0


def test_move_name_in_known_language(mon: MonFactory) -> None:
    """Move.name：传 SwshConfig.language 返回中文招式名，指定 en 返回英文名。"""
    move = mon("rhydon").moves[0]
    assert move.name(SwshConfig.language) == "直冲钻"
    assert move.name("en") == "Drill Run"


def test_move_name_in_unknown_language_returns_name_id(mon: MonFactory) -> None:
    """Move.name：没有这种语言的名字时返回 name_id。"""
    assert mon("rhydon").moves[0].name("xx") == "drill-run"


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("脚下的青草消失了", "clear"),
        ("脚下出现了电光", "electric"),
        ("脚下长满了青草", "grassy"),
        ("脚下雾气弥漫", "misty"),
        ("脚下变得奇妙了", "psychic"),
    ],
)
def test_change_recognizes_each_terrain(text: str, value: str) -> None:
    """Field.change：每种场地的提示文字都得到 ("terrain", 对应的场地)。"""
    assert Field.change(text) == ("terrain", value)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("日照复原了", "clear"),
        ("雨停了", "clear"),
        ("沙暴停止了", "clear"),
        ("冰雹停止了", "clear"),
        ("日照变强了", "sunlight"),
        ("开始下雨了", "rain"),
        ("开始刮沙暴了", "sandstorm"),
        ("开始下冰雹了", "hail"),
    ],
)
def test_change_recognizes_each_weather(text: str, value: str) -> None:
    """Field.change：每种天气（包括四种天气结束的提示）都得到 ("weather", 对应的天气)。"""
    assert Field.change(text) == ("weather", value)


def test_change_terrain_clear_takes_priority_over_grass_keyword() -> None:
    """Field.change：「脚下的青草消失了」里也有「青草」，要得到 clear 而不是 grassy。"""
    assert Field.change("脚下的青草消失了") == ("terrain", "clear")


def test_change_unrelated_text_returns_none() -> None:
    """Field.change：和天气、场地无关的战斗文字返回 None。"""
    assert Field.change("夜暮林夕的沙铃仙人掌使出了") is None


def test_change_terrain_text_without_known_keyword_returns_none() -> None:
    """Field.change：带「脚下」但没有认识的场地关键字时返回 None，不会去看天气。"""
    assert Field.change("脚下有点晃，开始下雨了") is None


def test_update_changes_matching_attribute() -> None:
    """Field.update：是场地提示时只改 terrain，天气不动。"""
    field = Field(weather="rain")
    field.update("脚下长满了青草")
    assert (field.weather, field.terrain) == ("rain", "grassy")


def test_update_changes_weather_attribute() -> None:
    """Field.update：是天气提示时只改 weather，场地不动。"""
    field = Field(terrain="misty")
    field.update("开始刮沙暴了")
    assert (field.weather, field.terrain) == ("sandstorm", "misty")


def test_update_with_unrelated_text_keeps_field() -> None:
    """Field.update：不是提示时天气和场地都不变。"""
    field = Field(weather="hail", terrain="electric")
    field.update("使出了十万伏特")
    assert (field.weather, field.terrain) == ("hail", "electric")


def test_update_with_same_value_keeps_value() -> None:
    """Field.update：提示的值和现在一样时，值不变。"""
    field = Field(weather="rain")
    field.update("开始下雨了")
    assert field.weather == "rain"


def test_default_field_is_clear() -> None:
    """Field 默认晴朗、无场地。"""
    field = Field()
    assert (field.weather, field.terrain) == ("clear", "clear")
