"""outbreak 的存档块读写（sw.blocks）：用假内存里摆好的块表和假 PKHeX 服务，不连真机。

假 PKHeX 的加解密是原样返回，所以内存里放的就是明文；块的格式：数值块是 1 字节类型加数值，
布尔块只有 1 字节类型（1 假 2 真），float 数组块是 1 字节类型、4 字节个数、1 字节元素类型，后面是 float。
"""

import struct
from typing import Any

import pytest

from control_switch.clients import Pkhex
from control_switch.games.sv.outbreak.pokemon_memory import change_ball, read_position

POKEMON_SIZE = 0x158
POKE_CHUNK = 0x100


def test_blocks_find_every_key_in_a_big_table_by_binary_search(ob: Any) -> None:
    """二分找块：块表里有 61 项时，每一个 key（头、尾、中间）都能找到，读出来的是各自的值。"""
    keys = [0x00000005 + index * 0x01234567 for index in range(61)]
    ob.store.build({key: bytes([3, index]) for index, key in enumerate(keys)})
    ob.sw.blocks.locate()
    for index, key in enumerate(keys):
        assert ob.sw.blocks.read_byte(key) == index


def test_blocks_raise_runtime_error_when_key_is_not_in_the_table(ob: Any) -> None:
    """块表里没有这个 key：抛 RuntimeError，报错里写明 key。"""
    ob.sw.blocks.locate()
    with pytest.raises(RuntimeError, match="0x12345678"):
        ob.sw.blocks.read_byte(0x12345678)


def test_blocks_look_up_a_key_only_once(ob: Any) -> None:
    """找到过的块的地址记下来：同一个 key 第二次读，只读那一块的数据，不再去翻块表。"""
    ob.sw.blocks.locate()
    ob.sw.blocks.read_byte(ob.keys.FORM)
    before = len(ob.memory.read_addresses)
    ob.sw.blocks.read_byte(ob.keys.FORM)
    assert len(ob.memory.read_addresses) - before == 1


def test_blocks_locate_forgets_remembered_addresses(ob: Any) -> None:
    """locate 之后重新找：游戏重启后块表摆在别的地址、值也变了，locate 之后读到的是新地址上的值。"""
    ob.sw.blocks.locate()
    assert ob.sw.blocks.read_byte(ob.keys.FORM) == 0
    ob.store.build(
        {key: bytes([3, 7]) for key in [ob.keys.FORM, ob.keys.PLAYER_FIELD, ob.keys.SPECIES]}
    )
    ob.sw.blocks.locate()
    assert ob.sw.blocks.read_byte(ob.keys.FORM) == 7


def test_blocks_read_each_kind_of_block(ob: Any) -> None:
    """读：1 字节、4 字节、布尔、3 个 float 的块读出各自的值。"""
    ob.store.set_byte(ob.keys.FORM, 1)
    ob.store.set_int(ob.keys.TOTAL, 90210)
    ob.store.set_floats(ob.keys.CENTER, (1.5, -2.25, 300.0))
    ob.sw.blocks.locate()
    assert ob.sw.blocks.read_byte(ob.keys.FORM) == 1
    assert ob.sw.blocks.read_int(ob.keys.TOTAL) == 90210
    assert ob.sw.blocks.read_bool(ob.keys.FOUND) is True
    assert ob.sw.blocks.read_floats(ob.keys.CENTER, 3) == (1.5, -2.25, 300.0)


def test_blocks_read_bool_is_false_when_type_byte_is_1(ob: Any) -> None:
    """布尔块：类型字节是 1 是假，2 是真。"""
    ob.memory.put(ob.store.address(ob.keys.FOUND), bytes([1]))
    ob.sw.blocks.locate()
    assert ob.sw.blocks.read_bool(ob.keys.FOUND) is False


def test_blocks_write_int_keeps_the_type_byte(ob: Any) -> None:
    """写 4 字节的块：数值改了，开头的类型字节照原样写回去。"""
    ob.sw.blocks.locate()
    address = ob.store.address(ob.keys.TOTAL)
    type_byte = ob.memory.raw(address, 1)
    ob.sw.blocks.write_int(ob.keys.TOTAL, 77)
    assert ob.memory.raw(address, 1) == type_byte
    assert ob.store.get_int(ob.keys.TOTAL) == 77


def test_blocks_write_byte_keeps_the_type_byte(ob: Any) -> None:
    """写 1 字节的块：数值改了，类型字节照原样写回去。"""
    ob.sw.blocks.locate()
    address = ob.store.address(ob.keys.FORM)
    type_byte = ob.memory.raw(address, 1)
    ob.sw.blocks.write_byte(ob.keys.FORM, 1)
    assert ob.memory.raw(address, 1) == type_byte
    assert ob.store.get_byte(ob.keys.FORM) == 1


def test_blocks_write_floats_keeps_the_array_header(ob: Any) -> None:
    """写 float 数组块：只改 3 个数，类型、个数、元素类型这 6 字节的头照原样写回去。"""
    ob.sw.blocks.locate()
    address = ob.store.address(ob.keys.CENTER)
    header = ob.memory.raw(address, 6)
    ob.sw.blocks.write_floats(ob.keys.CENTER, (10.0, 20.0, 30.0))
    assert ob.memory.raw(address, 6) == header
    assert ob.store.get_floats(ob.keys.CENTER) == (10.0, 20.0, 30.0)


def test_blocks_read_raw_returns_the_start_of_the_block_as_is(ob: Any) -> None:
    """read_raw：返回块开头的几个字节，原样，不解析。"""
    ob.sw.blocks.locate()
    address = ob.store.address(ob.keys.TOTAL)
    assert ob.sw.blocks.read_raw(ob.keys.TOTAL, 5) == ob.memory.raw(address, 5)


def test_blocks_species_id_and_name_go_through_pkhex(ob: Any) -> None:
    """种类名和游戏内部编号互相换：斯魔茶换成编号再换回来；没有这个名字的抛 ValueError。"""
    ob.sw.blocks.locate()
    number = ob.sw.blocks.species_id("斯魔茶")
    assert ob.sw.blocks.species_name(number) == "斯魔茶"
    with pytest.raises(ValueError, match="不存在的宝可梦"):
        ob.sw.blocks.species_id("不存在的宝可梦")


def test_read_overworld_returns_typed_objects_not_dicts(ob: Any) -> None:
    """读身边的宝可梦：每只是带类型的对象（属性访问），不是字典；名字、闪不闪、加密常数、证章、体型都读到。
    （假定：属性名和 PKHeX 脚本返回的字段名一样：name、shiny、ec、marks、scale、position。）
    """
    ob.pkhex.overworld = [
        {
            "species": 91,
            "name": "斯魔茶",
            "form": 1,
            "shiny": True,
            "nature": "固执",
            "ec": 4242,
            "marks": "稀有证章",
            "scale": 255,
            "position": [1.0, 2.0, 3.0],
            "ivs": [31, 0, 31, 31, 31, 31],
        }
    ]
    ob.sw.blocks.locate()
    result = ob.sw.blocks.read_overworld()
    assert len(result) == 1
    first = result[0]
    assert not isinstance(first, dict)
    assert (first.name, first.shiny, first.ec, first.marks, first.scale) == (
        "斯魔茶",
        True,
        4242,
        "稀有证章",
        255,
    )
    assert tuple(first.position) == (1.0, 2.0, 3.0)


def test_read_overworld_reports_a_missing_field_where_it_reads(ob: Any) -> None:
    """PKHeX 返回的一只宝可梦少了「nature」这个字段：读的时候就报错，不是等到后面用到才出 KeyError。"""
    broken = {
        "species": 91,
        "name": "斯魔茶",
        "form": 1,
        "shiny": False,
        "ec": 1,
        "marks": "",
        "scale": 1,
        "position": [0.0, 0.0, 0.0],
        "ivs": [0, 0, 0, 0, 0, 0],
    }
    ob.pkhex.overworld = [broken]
    ob.sw.blocks.locate()
    with pytest.raises(RuntimeError):
        ob.sw.blocks.read_overworld()


def test_read_overworld_raises_when_block_length_is_wrong(ob: Any) -> None:
    """PKHeX 说身边宝可梦的块长度和该有的不一样（指针链可能和游戏版本对不上）：抛 RuntimeError。"""
    ob.pkhex.overworld_size = 123
    ob.sw.blocks.locate()
    with pytest.raises(RuntimeError, match="123"):
        ob.sw.blocks.read_overworld()


def test_change_ball_in_party_changes_only_the_ball_and_returns_what_it_found(ob: Any) -> None:
    """改球：连着放的几只里按加密常数找到那只，球改成要的，别的字节不动；返回里有种类名和原来的球。"""
    ob.put_party(0, 111, "百变怪", "精灵球")
    ob.sw.blocks.locate()
    before = ob.memory.raw(ob.party_addresses[0], POKEMON_SIZE)
    result = change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 111, "究极球")
    assert result is not None
    assert "百变怪" in str(result)
    assert "精灵球" in str(result)
    after = ob.memory.raw(ob.party_addresses[0], POKEMON_SIZE)
    assert ob.party_ball(0) == "究极球"
    assert after[:5] == before[:5]
    assert after[6:] == before[6:]


def test_change_ball_finds_the_pokemon_among_many_slots(ob: Any) -> None:
    """一个盒子 30 格：只改加密常数对得上的那一格，其他格不动。"""
    ob.put_box(2, 4, 900, "熔岩虫", "超级球")
    ob.put_box(2, 5, 901, "熔岩虫", "超级球")
    ob.sw.blocks.locate()
    result = change_ball(ob.memory, Pkhex(), ob.box_pointer(2), 30, 901, "究极球")
    assert result is not None
    assert ob.box_ball(2, 5) == "究极球"
    assert ob.box_ball(2, 4) == "超级球"


def test_change_ball_returns_none_and_writes_nothing_when_pokemon_is_not_there(ob: Any) -> None:
    """没有这只（加密常数对不上）：返回 None，不往内存里写。"""
    ob.put_party(0, 111, "百变怪", "精灵球")
    ob.sw.blocks.locate()
    assert change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 222, "究极球") is None
    assert ob.memory.writes == []


def test_change_ball_raises_value_error_for_unknown_ball(ob: Any) -> None:
    """没有叫这个名字的球：抛 ValueError，报错里写球名。"""
    ob.put_party(0, 111, "百变怪", "精灵球")
    ob.sw.blocks.locate()
    with pytest.raises(ValueError, match="不存在的球"):
        change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 111, "不存在的球")


def test_change_ball_checks_the_ball_name_even_when_pokemon_is_not_there(ob: Any) -> None:
    """球名不存在，并且这一格里也没有那只：也抛 ValueError（不能只有找到那只之后才检查球名）。"""
    ob.sw.blocks.locate()
    with pytest.raises(ValueError, match="不存在的球"):
        change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 222, "不存在的球")


def test_change_ball_writes_in_chunks_of_at_most_256_bytes(ob: Any) -> None:
    """写回去分块：一只 0x158 字节，每次最多写 0x100 字节（USB 一次写太多出过错），加起来正好一只。"""
    ob.put_party(0, 111, "百变怪", "精灵球")
    ob.sw.blocks.locate()
    change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 111, "究极球")
    assert all(len(data) <= POKE_CHUNK for _, data in ob.memory.writes)
    assert sum(len(data) for _, data in ob.memory.writes) == POKEMON_SIZE


def test_change_ball_raises_when_read_back_differs(ob: Any) -> None:
    """写完读回来和写进去的不一样（写不进去）：抛 RuntimeError。"""
    ob.put_party(0, 111, "百变怪", "精灵球")
    ob.sw.blocks.locate()
    ob.memory.freeze(ob.party_addresses[0], POKEMON_SIZE)
    with pytest.raises(RuntimeError):
        change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 111, "究极球")


def test_blocks_read_player_position_from_pointer(ob: Any) -> None:
    """读人现在的坐标：按指针链读 3 个 float。（read_position(memory, 指针链)）"""
    address = ob.memory.pointers[tuple(ob.sw.config.player_pointer)]
    ob.memory.put(address, struct.pack("<3f", 1.5, 2.5, -3.5))
    assert read_position(ob.memory, tuple(ob.sw.config.player_pointer)) == (1.5, 2.5, -3.5)


def test_save_blocks_has_no_operations_that_are_not_save_blocks(ob: Any) -> None:
    """读写存档块的类上不挂别的东西：改球、读人的实时坐标不是存档块，不在 SaveBlocks 上，
    由 pokemon_memory 里的函数做。
    """
    assert not hasattr(ob.sw.blocks, "change_ball")
    assert not hasattr(ob.sw.blocks, "read_position")
