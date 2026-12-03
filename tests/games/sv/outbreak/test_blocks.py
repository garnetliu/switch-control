"""outbreak 的存档块读写（sw.blocks）：用假内存里摆好的块表和假 PKHeX 服务，不连真机。

假 PKHeX（FakePkhex）的加解密是原样返回，所以内存里放的就是明文；块的格式：数值块是 1 字节类型加数值，
布尔块只有 1 字节类型（1 假 2 真），float 数组块是 1 字节类型、4 字节个数、1 字节元素类型，后面是 float。
"""

import dataclasses
import struct
from typing import Any

import pytest

from control_switch.clients import Pkhex, PokemonRecord
from control_switch.clients.pkhex import PokemonFormat
from control_switch.games.sv.outbreak.pokemon_memory import change_ball, read_position
from control_switch.games.sv.outbreak.types import BallChange

POKEMON_SIZE = 0x158
POKE_CHUNK = 0x100
OVERWORLD_SLOTS = 20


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


def test_species_id_returns_the_internal_number_of_the_name(ob: Any) -> None:
    """species_id：有这个名字，返回的是 sv_species(name=...) 的内部编号。"""
    assert ob.sw.blocks.species_id("百变怪") == 92


def test_species_id_raises_value_error_with_the_name_when_there_is_no_such_species(
    ob: Any,
) -> None:
    """species_id：没有这个名字（sv_species 返回 None），抛 ValueError，文案是「没有叫「名字」的宝可梦」。"""
    with pytest.raises(ValueError) as error:
        ob.sw.blocks.species_id("不存在的宝可梦")
    assert str(error.value) == "没有叫「不存在的宝可梦」的宝可梦"


def test_species_name_returns_the_name_of_the_internal_number(ob: Any) -> None:
    """species_name：有这个编号，返回 sv_species(internal=...) 的名字。"""
    assert ob.sw.blocks.species_name(93) == "熔岩虫"


def test_species_name_raises_value_error_with_the_number_when_there_is_no_such_species(
    ob: Any,
) -> None:
    """species_name：没有这个编号（sv_species 返回 None），抛 ValueError，报错里写明是哪个编号。"""
    with pytest.raises(ValueError, match="9999"):
        ob.sw.blocks.species_name(9999)


def test_read_overworld_returns_three_pokemon_and_drops_the_empty_slots(
    ob: Any, make_pokemon: Any
) -> None:
    """身边的块 20 格里有 3 只（第 0、3、17 格）、其余是空的：返回 3 只，按格子的顺序；
    种类、坐标、个体值、闪光都对；空格子不在结果里。
    """
    first = make_pokemon("斯魔茶", ec=11, shiny=False, position=(1.0, 2.0, 3.0))
    second = make_pokemon("百变怪", ec=22, shiny=True, position=(-4.5, 5.25, 6.0))
    third = make_pokemon("熔岩虫", ec=33, position=(7.0, 8.0, -9.0))
    second["ivs"] = [31, 0, 31, 1, 31, 30]
    ob.put_overworld({0: first, 3: second, 17: third})
    ob.sw.blocks.locate()
    result = ob.sw.blocks.read_overworld()
    assert [item.name for item in result] == ["斯魔茶", "百变怪", "熔岩虫"]
    assert [item.species for item in result] == [91, 92, 93]
    assert [item.position for item in result] == [
        (1.0, 2.0, 3.0),
        (-4.5, 5.25, 6.0),
        (7.0, 8.0, -9.0),
    ]
    assert [item.shiny for item in result] == [False, True, False]
    assert [item.ec for item in result] == [11, 22, 33]
    assert result[1].ivs == (31, 0, 31, 1, 31, 30)


def test_read_overworld_returns_nothing_when_every_slot_is_empty(ob: Any) -> None:
    """20 格都是空的：返回空列表。"""
    ob.sw.blocks.locate()
    assert ob.sw.blocks.read_overworld() == []


def test_read_overworld_decrypts_the_whole_block_then_parses_every_slot_as_pk9(
    ob: Any, make_pokemon: Any
) -> None:
    """读身边宝可梦：先用块的 key 把整个块（5 字节头加 20 格）交给 crypt_block，再把每一格的 PK9
    （每格开头 0x158 字节）一起交给一次 parse("pk9", ...)，共 20 条。
    """
    ob.put_overworld([make_pokemon()])
    ob.sw.blocks.locate()
    ob.sw.blocks.read_overworld()
    assert ob.pkhex.calls == ["crypt_block", "parse"]
    key, data = ob.pkhex.crypt_calls[0]
    assert key == ob.keys.OVERWORLD
    assert data == ob.memory.raw(ob.store.address(ob.keys.OVERWORLD), 5 + OVERWORLD_SLOTS * 0x1D4)
    format, records = ob.pkhex.parse_calls[0]
    assert format == "pk9"
    assert len(records) == OVERWORLD_SLOTS
    assert all(len(record) == POKEMON_SIZE for record in records)
    assert records[0] == data[5 : 5 + POKEMON_SIZE]
    assert records[1] == data[5 + 0x1D4 : 5 + 0x1D4 + POKEMON_SIZE]


def test_read_overworld_returns_typed_objects_not_dicts(ob: Any, make_pokemon: Any) -> None:
    """读身边的宝可梦：每只是带类型的对象（属性访问），不是字典；名字、闪不闪、加密常数、奖章、体型都读到。
    （属性名：name、shiny、ec、ribbons、scale、position。）
    """
    item = make_pokemon("斯魔茶", shiny=True, ec=4242, ribbons="稀有证章", scale=255)
    item["position"] = [1.0, 2.0, 3.0]
    ob.put_overworld([item])
    ob.sw.blocks.locate()
    result = ob.sw.blocks.read_overworld()
    assert len(result) == 1
    first = result[0]
    assert not isinstance(first, dict)
    assert (first.name, first.shiny, first.ec, first.ribbons, first.scale) == (
        "斯魔茶",
        True,
        4242,
        "稀有证章",
        255,
    )
    assert tuple(first.position) == (1.0, 2.0, 3.0)


def test_read_overworld_raises_runtime_error_when_a_pokemon_has_no_scale(
    ob: Any, make_pokemon: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """parse 返回的一只没有体型（scale 是 None，PK9 一定有体型，说明读到的不是 PK9）：读的时候就抛 RuntimeError。"""
    ob.put_overworld([make_pokemon()])
    original = ob.pkhex.parse

    def without_scale(format: PokemonFormat, records: Any) -> list[PokemonRecord]:
        return [dataclasses.replace(record, scale=None) for record in original(format, records)]

    monkeypatch.setattr(ob.pkhex, "parse", without_scale)
    ob.sw.blocks.locate()
    with pytest.raises(RuntimeError):
        ob.sw.blocks.read_overworld()


def test_read_overworld_raises_when_block_length_is_wrong(ob: Any, make_pokemon: Any) -> None:
    """块头里写的长度（解密后偏移 1 的 4 字节小端整数）和该有的不一样（指针链可能和游戏版本对不上）：
    抛 RuntimeError，报错里写明读到的长度。
    """
    address = ob.store.address(ob.keys.OVERWORLD)
    ob.memory.put(address + 1, (123).to_bytes(4, "little"))
    ob.sw.blocks.locate()
    with pytest.raises(RuntimeError, match="123"):
        ob.sw.blocks.read_overworld()


def test_read_overworld_does_not_parse_when_block_length_is_wrong(ob: Any) -> None:
    """块头里的长度不对时不用再解析宝可梦：只请求了解密，没有请求 parse。"""
    ob.memory.put(ob.store.address(ob.keys.OVERWORLD) + 1, (123).to_bytes(4, "little"))
    ob.sw.blocks.locate()
    with pytest.raises(RuntimeError):
        ob.sw.blocks.read_overworld()
    assert "parse" not in ob.pkhex.calls


def test_blocks_decrypt_numeric_blocks_with_crypt_block(ob: Any) -> None:
    """读数值块：解密请求的是 crypt_block(这一块的 key, 读到的字节)；不再有别的请求。"""
    ob.sw.blocks.locate()
    ob.sw.blocks.read_byte(ob.keys.FORM)
    assert ob.pkhex.calls == ["crypt_block"]
    assert ob.pkhex.crypt_calls[0][0] == ob.keys.FORM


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


def test_change_ball_parses_every_slot_as_pk9_in_one_request(ob: Any) -> None:
    """改球：读 count 只的数据，切成 count 条，一次 parse("pk9", ...)。"""
    ob.sw.blocks.locate()
    change_ball(ob.memory, Pkhex(), ob.box_pointer(2), 30, 901, "")
    assert ob.pkhex.calls == ["parse"]
    format, records = ob.pkhex.parse_calls[0]
    assert format == "pk9"
    assert len(records) == 30
    assert all(len(record) == POKEMON_SIZE for record in records)


def test_change_ball_writes_back_the_bytes_set_ball_returned_at_the_address_of_that_slot(
    ob: Any,
) -> None:
    """找到并改球：set_ball("pk9", 那一只的字节, 球名) 返回什么就往内存写什么，写的地址是第 index 只的地址
    （盒子里第 5 格，不是第 0 格）。
    """
    ob.put_box(2, 5, 901, "熔岩虫", "超级球")
    slot = ob.memory.raw(ob.box_address + (2 * 30 + 5) * POKEMON_SIZE, POKEMON_SIZE)
    returned = bytes(range(256)) + bytes(POKEMON_SIZE - 256)
    ob.pkhex.set_ball_result = returned
    start = ob.memory.pointers[ob.box_pointer(2)]
    ob.sw.blocks.locate()
    result = change_ball(ob.memory, Pkhex(), ob.box_pointer(2), 30, 901, "究极球")
    assert result == BallChange(5, "熔岩虫", "超级球")
    assert ob.pkhex.set_ball_calls == [("pk9", slot, "究极球")]
    assert ob.memory.writes[0][0] == start + 5 * POKEMON_SIZE
    assert b"".join(data for _, data in ob.memory.writes) == returned
    assert ob.memory.raw(start + 5 * POKEMON_SIZE, POKEMON_SIZE) == returned
    assert ob.memory.raw(start + 4 * POKEMON_SIZE, POKEMON_SIZE) == bytes(POKEMON_SIZE)


def test_change_ball_with_empty_ball_only_reports_and_does_not_call_set_ball_or_write(
    ob: Any,
) -> None:
    """ball 是空字符串：返回找到的那只（第几只、种类名、原来的球），不调 set_ball，不写内存。"""
    ob.put_box(2, 4, 900, "熔岩虫", "超级球")
    ob.put_box(2, 5, 901, "斯魔茶", "高级球")
    ob.sw.blocks.locate()
    result = change_ball(ob.memory, Pkhex(), ob.box_pointer(2), 30, 901, "")
    assert result == BallChange(5, "斯魔茶", "高级球")
    assert ob.pkhex.set_ball_calls == []
    assert ob.memory.writes == []


def test_change_ball_skips_the_slot_whose_checksum_is_wrong(ob: Any, make_pk_bytes: Any) -> None:
    """校验和不对的跳过：第 1 格和第 3 格加密常数一样，第 1 格校验和不对，找到的是第 3 格。"""
    ob.put_box(2, 1, 500, "熔岩虫", "超级球")
    ob.memory.put(
        ob.box_address + (2 * 30 + 1) * POKEMON_SIZE,
        make_pk_bytes(500, "熔岩虫", "超级球", checksum_valid=False),
    )
    ob.put_box(2, 3, 500, "斯魔茶", "高级球")
    ob.sw.blocks.locate()
    result = change_ball(ob.memory, Pkhex(), ob.box_pointer(2), 30, 500, "")
    assert result == BallChange(3, "斯魔茶", "高级球")


def test_change_ball_returns_none_when_the_only_match_has_a_wrong_checksum(
    ob: Any, make_pk_bytes: Any
) -> None:
    """加密常数对得上、但校验和不对的那一只不算找到：返回 None，不写内存。"""
    ob.memory.put(
        ob.party_addresses[0], make_pk_bytes(500, "熔岩虫", "超级球", checksum_valid=False)
    )
    ob.sw.blocks.locate()
    assert change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 500, "究极球") is None
    assert ob.memory.writes == []
    assert ob.pkhex.set_ball_calls == []


def test_change_ball_skips_the_slot_whose_species_is_zero(ob: Any, make_pk_bytes: Any) -> None:
    """种类是 0 的跳过：第 0 格加密常数对得上但种类是 0（空格子），第 2 格才是要找的。"""
    empty = bytearray(make_pk_bytes(600, "熔岩虫", "超级球"))
    empty[4] = 0
    ob.memory.put(ob.box_address + 2 * 30 * POKEMON_SIZE, bytes(empty))
    ob.put_box(2, 2, 600, "熔岩虫", "超级球")
    ob.sw.blocks.locate()
    result = change_ball(ob.memory, Pkhex(), ob.box_pointer(2), 30, 600, "")
    assert result is not None
    assert result.index == 2


def test_change_ball_returns_none_when_the_only_match_has_species_zero(
    ob: Any, make_pk_bytes: Any
) -> None:
    """只有种类是 0 的那格对得上加密常数：返回 None。"""
    empty = bytearray(make_pk_bytes(600, "熔岩虫", "超级球"))
    empty[4] = 0
    ob.memory.put(ob.party_addresses[0], bytes(empty))
    ob.sw.blocks.locate()
    assert change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 600, "究极球") is None


def test_change_ball_with_unknown_ball_sends_no_request_at_all(ob: Any) -> None:
    """球名不认识：抛 ValueError，一次请求都没发（没有 parse、set_ball、crypt_block、sv_species），内存也没写。"""
    ob.put_party(0, 111, "百变怪", "精灵球")
    ob.sw.blocks.locate()
    with pytest.raises(ValueError, match="不存在的球"):
        change_ball(ob.memory, Pkhex(), ob.party_pointer(0), 1, 111, "不存在的球")
    assert ob.pkhex.calls == []
    assert ob.memory.writes == []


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
