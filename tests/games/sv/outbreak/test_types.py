"""outbreak 的 Pokemon：从 PKHeX 解析出的 PokemonRecord 转过来，和推送、日志用的 describe。"""

import dataclasses

import pytest

from control_switch.clients import PokemonRecord
from control_switch.games.sv.outbreak.types import Pokemon, describe


def make_record(**changes: object) -> PokemonRecord:
    """一条 pk9 解析出来的记录；changes 里的字段换成给的值。"""
    record = PokemonRecord(
        species=91,
        name="斯魔茶",
        form=1,
        shiny=True,
        ec=4242,
        level=50,
        gender=0,
        nature="固执",
        nature_id=5,
        ability_number=1,
        ability_name="特性",
        item=0,
        item_name="",
        ball="精灵球",
        moves=(1, 2, 3, 4),
        pp=(5, 5, 5, 5),
        hp=100,
        max_hp=100,
        ivs=(31, 0, 31, 30, 31, 1),
        evs=(0, 0, 0, 0, 0, 0),
        ribbons="拂晓之证、稀有证章",
        affixed_ribbon="",
        scale=201,
        checksum_valid=True,
    )
    return dataclasses.replace(record, **changes)


def test_from_record_maps_every_field_one_to_one() -> None:
    """from_record：种类编号、名字、形态、闪光、性格、加密常数、奖章、体型、个体值都取 record 的对应字段，
    坐标是传进去的。
    """
    pokemon = Pokemon.from_record(make_record(), (1.0, 2.5, -3.0))
    assert pokemon == Pokemon(
        species=91,
        name="斯魔茶",
        form=1,
        shiny=True,
        nature="固执",
        ec=4242,
        ribbons="拂晓之证、稀有证章",
        scale=201,
        position=(1.0, 2.5, -3.0),
        ivs=(31, 0, 31, 30, 31, 1),
    )


def test_from_record_takes_ribbons_from_the_record_ribbons() -> None:
    """ribbons 来自 record.ribbons（全部证章和奖章放在一起）；没有是空字符串。"""
    assert Pokemon.from_record(make_record(ribbons="A、B"), (0, 0, 0)).ribbons == "A、B"
    assert Pokemon.from_record(make_record(ribbons=""), (0, 0, 0)).ribbons == ""


def test_pokemon_has_ribbons_and_no_marks() -> None:
    """字段 marks 改名叫 ribbons。"""
    pokemon = Pokemon.from_record(make_record(), (0, 0, 0))
    assert hasattr(pokemon, "ribbons")
    assert not hasattr(pokemon, "marks")


def test_from_record_raises_runtime_error_when_scale_is_none() -> None:
    """record.scale 是 None（PK9 一定有体型，没有说明不是 PK9）：抛 RuntimeError。"""
    with pytest.raises(RuntimeError):
        Pokemon.from_record(make_record(scale=None), (0, 0, 0))


def test_from_record_has_no_parse_from_dict_any_more() -> None:
    """原来的 Pokemon.parse(dict) 换成了 from_record，不再有 parse。"""
    assert not hasattr(Pokemon, "parse")


def test_describe_says_ribbons_with_the_new_word() -> None:
    """describe：写「奖章：」加奖章的名字，不再写「证章：」；个体、体型照旧。"""
    text = describe(Pokemon.from_record(make_record(ribbons="稀有证章"), (0, 0, 0)))
    assert "奖章：稀有证章" in text
    assert "证章：" not in text
    assert "闪光斯魔茶" in text
    assert "个体 31/0/31/30/31/1" in text
    assert "体型：201" in text


def test_describe_says_none_when_there_are_no_ribbons() -> None:
    """没有奖章时写「奖章：没有」。"""
    text = describe(Pokemon.from_record(make_record(ribbons=""), (0, 0, 0)))
    assert "奖章：没有" in text
    assert "证章" not in text
