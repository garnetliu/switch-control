"""control_switch.games.swsh.lair.memory：读内存的做法。

前半是从 LairSession 挪过来的几个方法（任务 10 改成第一个参数是 sw 的函数）：读极矿石、球的数量、
抓过的神兽、另一个版本的神兽，断言和挪之前一样。后半是从步骤里挪过来的几段：读 Lair note、seed、
租借的三只、队伍、对手和回合数据，日志文字和挪之前一样。

用假设备创建 LairSession（tests/games/swsh/lair/conftest.py 的 make_lair_session），
GameConfig.game_state_file 等路径指到临时目录。假 Memory 按地址返回事先给定的字节，记下读过的地址；
内存记录（PK8）用假的 Pk8Reader（conftest 的 make_pk8）。
道具口袋每格 4 字节小端：道具编号 | 数量 << 15。
"""

import logging
from collections.abc import Callable, Sequence
from typing import Any

import pytest

from control_switch.clients import PokemonRecord
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.memory import (
    _scramble,
    ball_counts,
    caught_legends,
    log_battle_data,
    ore_count,
    other_version,
    read_hps_after_battle,
    read_lair_notes,
    read_opponent,
    read_rentals,
    read_seed,
    read_team,
)
from control_switch.games.swsh.lair.session import LairSession

ADDRESSES = GameConfig.addresses
ITEM_POUCH = ADDRESSES.items + ADDRESSES.item_pouch_offset
BALL_POUCH = ADDRESSES.items + ADDRESSES.ball_pouch_offset
DYNITE_ORE = GameConfig.dynite_ore_item
ULTRA_BALL = GameConfig.ball_items["究极球"]
MASTER_BALL = GameConfig.ball_items["大师球"]

NOT_SWSH = "0100000000000000"
SWORD = "0100ABF008968000"
SHIELD = "01008DB008C2C000"
SEED = 3076008315599927110
# 四个 Lair note 里的 species：tapu-koko、tapu-lele、xerneas 的编号，最后一个不是首领
NOTES = [785, 786, 716, 0]
TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]
OPPONENT = "fraxure"
# 内存记录里用不会和真的重复的 species 编号（10001 起），name_id 认到它们时返回对应的宝可梦
SPECIES = {10001 + index: name for index, name in enumerate([*TEAM, OPPONENT])}
BATTLE_DATA_SIZE = 0x2C8

SessionFactory = Callable[..., LairSession]
MakeRecord = Callable[..., PokemonRecord]
MakePk8 = Callable[..., Any]


def pouch(slots: int, items: dict[int, int]) -> bytes:
    """一个口袋的字节：每格 4 字节小端，items 是 {道具编号: 数量}，按顺序放在开头几格，其余是空格。"""
    values = [item | count << 15 for item, count in items.items()]
    values += [0] * (slots - len(values))
    return b"".join(value.to_bytes(4, "little") for value in values)


def item_pouch(items: dict[int, int]) -> bytes:
    return pouch(ADDRESSES.item_pouch_slots, items)


def ball_pouch(items: dict[int, int]) -> bytes:
    return pouch(ADDRESSES.ball_pouch_slots, items)


# ---------------------------------------------------------------- ore_count


def test_ore_count_returns_count_of_dynite_ore_in_item_pouch(
    make_lair_session: SessionFactory,
) -> None:
    """道具口袋里有极矿石（道具编号 dynite_ore_item，数量 37）：ore_count(sw) 是 37，读的是道具口袋的地址。"""
    sw = make_lair_session(data={ITEM_POUCH: item_pouch({50: 3, DYNITE_ORE: 37, 60: 9})})
    assert ore_count(sw) == 37
    memory: Any = sw.memory
    assert memory.reads == [("peek", ITEM_POUCH, ADDRESSES.item_pouch_slots * 4)]


def test_ore_count_is_zero_when_pouch_has_no_dynite_ore(
    make_lair_session: SessionFactory,
) -> None:
    """道具口袋里没有极矿石：ore_count(sw) 是 0。"""
    sw = make_lair_session(data={ITEM_POUCH: item_pouch({50: 3, 60: 9})})
    assert ore_count(sw) == 0


# ---------------------------------------------------------------- ball_counts


def test_ball_counts_has_one_entry_when_base_ball_and_legendary_ball_are_the_same(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """base_ball 和 legendary_ball 一样（都是究极球）：结果只有一项，数量和球口袋里的一样，读的是球口袋的地址。"""
    monkeypatch.setattr(GameConfig, "base_ball", "究极球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "究极球")
    sw = make_lair_session(data={BALL_POUCH: ball_pouch({MASTER_BALL: 2, ULTRA_BALL: 25})})
    assert ball_counts(sw) == {"究极球": 25}
    memory: Any = sw.memory
    assert memory.reads[0] == ("peek", BALL_POUCH, ADDRESSES.ball_pouch_slots * 4)


def test_ball_counts_has_two_entries_when_balls_differ(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """base_ball 是究极球、legendary_ball 是大师球：两项，数量各自和球口袋里的一样。"""
    monkeypatch.setattr(GameConfig, "base_ball", "究极球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "大师球")
    sw = make_lair_session(data={BALL_POUCH: ball_pouch({MASTER_BALL: 2, ULTRA_BALL: 25})})
    assert ball_counts(sw) == {"究极球": 25, "大师球": 2}


def test_ball_counts_leaves_out_ball_whose_name_is_not_in_ball_items(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """legendary_ball 的球名不在 ball_items 里：不在结果里，另一种球照常有。"""
    monkeypatch.setattr(GameConfig, "base_ball", "究极球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "没有这种球")
    sw = make_lair_session(data={BALL_POUCH: ball_pouch({ULTRA_BALL: 25})})
    assert ball_counts(sw) == {"究极球": 25}


def test_ball_counts_leaves_out_base_ball_whose_name_is_not_in_ball_items(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """base_ball 的球名不在 ball_items 里：不在结果里，legendary_ball 照常有。"""
    monkeypatch.setattr(GameConfig, "base_ball", "没有这种球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "大师球")
    sw = make_lair_session(data={BALL_POUCH: ball_pouch({MASTER_BALL: 2})})
    assert ball_counts(sw) == {"大师球": 2}


# ---------------------------------------------------------------- caught_legends

TABLE_START, TABLE_END = ADDRESSES.caught_table
# 存档数据块里各神兽开关的数据地址：每只隔 3 个字节，不挨在一起
LEGEND_DATA = 0x60000000
ULTRA_DATA = 0x61000000
KEYS = GameConfig.lair_caught_keys
ULTRA_KEY = GameConfig.lair_ultra_beasts_key


def entry(key: int, pointer: int) -> bytes:
    """表里的一项（0x20 字节）：开头 4 字节编号，+8 处 8 字节数据地址。"""
    return key.to_bytes(4, "little") + bytes(4) + pointer.to_bytes(8, "little") + bytes(16)


def legend_pointer(name: str) -> int:
    return LEGEND_DATA + list(KEYS).index(name) * 3


def caught_memory(
    caught: set[str],
    *,
    skip: str | None = None,
    plain: dict[str, int] | None = None,
    ultra_key: int = ULTRA_KEY,
    ultra_plain: int = 2,
) -> dict[int, bytes]:
    """存档数据块的表，和各个开关的数据，都按「还原后 1 是否、2 是是」放好，值用 _scramble 打乱。

    caught 是抓到的神兽；skip 是表里不放的那一只；plain 里写了的神兽，还原后是这个值
    （不是 1 或 2 就是读不出来）；ultra_key 是 ultra_beasts_entry 那一项里的编号。
    """
    table = b"".join(entry(key, legend_pointer(name)) for name, key in KEYS.items() if name != skip)
    table = table.ljust(TABLE_END - TABLE_START, b"\0")
    size = (len(KEYS) - 1) * 3 + 1
    values = bytearray(size)
    for name, key in KEYS.items():
        value = (plain or {}).get(name, 2 if name in caught else 1)
        values[legend_pointer(name) - LEGEND_DATA] = value ^ _scramble(key)
    return {
        TABLE_START: table,
        LEGEND_DATA: bytes(values),
        ADDRESSES.ultra_beasts_entry: entry(ultra_key, ULTRA_DATA)[:0x10],
        ULTRA_DATA: bytes([ultra_plain ^ _scramble(ULTRA_KEY)]),
    }


def test_caught_legends_reads_caught_legends_and_ultra_beasts_flag(
    make_lair_session: SessionFactory,
) -> None:
    """正常读出：已抓的神兽按 lair_caught_keys 的顺序，究极异兽解锁了。读内存走的都是 sw.memory：
    表（peek）、神兽开关（peek_absolute，从最低地址到最高地址整段）、究极异兽那一项（peek）和它的开关（peek_absolute）。
    """
    names = list(KEYS)
    caught = {names[5], names[0], names[20]}
    sw = make_lair_session(data=caught_memory(caught, ultra_plain=2))
    result = caught_legends(sw)
    assert result == ((names[0], names[5], names[20]), True)
    memory: Any = sw.memory
    assert memory.reads == [
        ("peek", TABLE_START, TABLE_END - TABLE_START),
        ("peek_absolute", LEGEND_DATA, (len(KEYS) - 1) * 3 + 1),
        ("peek", ADDRESSES.ultra_beasts_entry, 0x10),
        ("peek_absolute", ULTRA_DATA, 1),
    ]


def test_caught_legends_with_nothing_caught_and_ultra_beasts_locked(
    make_lair_session: SessionFactory,
) -> None:
    """一只都没抓、究极异兽没解锁（还原后是 1）：返回 ((), False)。"""
    sw = make_lair_session(data=caught_memory(set(), ultra_plain=1))
    assert caught_legends(sw) == ((), False)


def test_caught_legends_unscrambles_ultra_beasts_flag_with_known_value(
    make_lair_session: SessionFactory,
) -> None:
    """究极异兽的开关用固定的字节 0x5D：它的编号 0xB99A1E28 的打乱值是 0x5F（照改动前的代码算出来的），
    0x5D 还原后是 2，解锁了。
    """
    data = caught_memory(set())
    data[ULTRA_DATA] = bytes([0x5D])
    sw = make_lair_session(data=data)
    assert caught_legends(sw) == ((), True)


def test_caught_legends_raises_when_a_legend_key_is_missing_from_table(
    make_lair_session: SessionFactory,
) -> None:
    """表里找不到某只神兽的编号：抛 RuntimeError，报错里有这只神兽的名字。"""
    name = list(KEYS)[3]
    sw = make_lair_session(data=caught_memory(set(), skip=name))
    with pytest.raises(RuntimeError, match=name):
        caught_legends(sw)


def test_caught_legends_raises_when_ultra_beasts_entry_has_wrong_key(
    make_lair_session: SessionFactory,
) -> None:
    """ultra_beasts_entry 那一项的编号不对：抛 RuntimeError，报错里有「编号不对」。"""
    sw = make_lair_session(data=caught_memory(set(), ultra_key=ULTRA_KEY + 1))
    with pytest.raises(RuntimeError, match="编号不对"):
        caught_legends(sw)


@pytest.mark.parametrize("plain", [0, 3])
def test_caught_legends_raises_when_legend_flag_is_neither_1_nor_2(
    make_lair_session: SessionFactory, plain: int
) -> None:
    """某只神兽的开关值还原后是 0 或 3（不是 1 或 2）：抛 RuntimeError，报错里有这只神兽的名字和还原后的值。"""
    name = list(KEYS)[7]
    sw = make_lair_session(data=caught_memory(set(), plain={name: plain}))
    with pytest.raises(RuntimeError, match=name) as error:
        caught_legends(sw)
    assert f"是 {plain}" in str(error.value)


@pytest.mark.parametrize("plain", [0, 3])
def test_caught_legends_raises_when_ultra_beasts_flag_is_neither_1_nor_2(
    make_lair_session: SessionFactory, plain: int
) -> None:
    """究极异兽的开关值还原后是 0 或 3：抛 RuntimeError，报错里有「究极异兽解锁了没有」。"""
    sw = make_lair_session(data=caught_memory(set(), ultra_plain=plain))
    with pytest.raises(RuntimeError, match="究极异兽解锁了没有"):
        caught_legends(sw)


# ---------------------------------------------------------------- other_version


@pytest.mark.parametrize(
    ("title_id", "own_title_id"),
    [(SWORD, SHIELD), (SHIELD, SWORD)],
    ids=["sword", "shield"],
)
def test_other_version_returns_exclusives_of_the_other_game(
    make_lair_session: SessionFactory, title_id: str, own_title_id: str
) -> None:
    """Title ID 是剑（盾）：other_version(sw) 是 lair_version_exclusives 里这个 Title ID 对应的 8 只，
    和另一个版本的那 8 只不一样。
    """
    sw = make_lair_session(title_id=title_id)
    result = other_version(sw)
    assert result == GameConfig.lair_version_exclusives[title_id]
    assert len(result) == 8
    assert result != GameConfig.lair_version_exclusives[own_title_id]


def test_other_version_raises_with_title_id_when_not_sword_or_shield(
    make_lair_session: SessionFactory,
) -> None:
    """Title ID 不在 lair_version_exclusives 里：other_version(sw) 抛 RuntimeError，报错里有「不是剑或盾」和这个 Title ID。"""
    sw = make_lair_session(title_id=NOT_SWSH)
    with pytest.raises(RuntimeError, match=f"不是剑或盾.*{NOT_SWSH}"):
        other_version(sw)


# ---------------------------------------------------------------- read_lair_notes


def test_read_lair_notes_returns_species_of_four_notes_in_order(
    make_lair_session: SessionFactory,
) -> None:
    """四个 Lair note 开头 2 字节是 species（小端）：返回 [785, 786, 716, 0]，按 lair_notes 的地址顺序，
    每个地址读 2 字节，各读一次。
    """
    data = {
        address: number.to_bytes(2, "little")
        for address, number in zip(ADDRESSES.lair_notes, NOTES, strict=True)
    }
    sw = make_lair_session(data=data)
    assert read_lair_notes(sw) == NOTES
    memory: Any = sw.memory
    assert memory.reads == [("peek", address, 2) for address in ADDRESSES.lair_notes]


# ---------------------------------------------------------------- read_seed


def test_read_seed_reads_eight_bytes_little_endian_and_logs_it(
    make_lair_session: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """读 seed 地址的 8 个字节，按小端转成整数；日志里有「读取到的 seed 是 …」。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session(data={ADDRESSES.seed: SEED.to_bytes(8, "little")})
    assert read_seed(sw) == SEED
    memory: Any = sw.memory
    assert memory.reads == [("peek", ADDRESSES.seed, 8)]
    assert f"读取到的 seed 是 {SEED}" in [record.getMessage() for record in caplog.records]


def test_read_seed_raises_runtime_error_when_length_is_wrong(
    make_lair_session: SessionFactory,
) -> None:
    """读到的不是 8 个字节：抛 RuntimeError，报错里有「路线 seed 读取长度错误」和读到的长度。"""
    sw = make_lair_session(data={ADDRESSES.seed: b"\x01\x02\x03"})
    with pytest.raises(RuntimeError, match="路线 seed 读取长度错误：3"):
        read_seed(sw)


# ---------------------------------------------------------------- 读内存记录用的假数据


def install_names(sw: LairSession, monkeypatch: pytest.MonkeyPatch) -> None:
    """GameData.name_id 换成：SPECIES 里的编号返回对应的宝可梦，其他的照常。"""
    real_name_id = sw.data.name_id
    monkeypatch.setattr(
        sw.data,
        "name_id",
        lambda species, form: SPECIES.get(species) or real_name_id(species, form),
    )


def max_hp_of(
    sw: LairSession, name: str, level: int, ivs: tuple[int, ...], evs: tuple[int, ...]
) -> int:
    """按公式算血量上限：floor((2 × 种族值 + 个体值 + 努力值 // 4) × 等级 / 100) + 等级 + 10。"""
    base = sw.data.pokemon_object(name).base_stats[0]
    return (2 * base + ivs[0] + evs[0] // 4) * level // 100 + level + 10


def party_records(
    sw: LairSession,
    make_record: MakeRecord,
    *,
    level: int = 50,
    ivs: tuple[int, ...] = (31,) * 6,
    evs: tuple[int, ...] = (0,) * 6,
    hps: Sequence[int | None] = (None,) * 4,
    pps: Sequence[tuple[int, ...]] = ((10, 10, 10, 10),) * 4,
    items: Sequence[tuple[int, str]] = ((0, ""),) * 4,
) -> dict[int, PokemonRecord]:
    """队伍四只的内存记录，地址是 party。hps 里是 None 的就满血；记录里的最大血量故意写成 9999（不能用）。"""
    records: dict[int, PokemonRecord] = {}
    for index, (address, name) in enumerate(zip(ADDRESSES.party, TEAM, strict=True)):
        hp = hps[index]
        records[address] = make_record(
            species=10001 + index,
            form=0,
            level=level,
            ivs=ivs,
            evs=evs,
            hp=max_hp_of(sw, name, level, ivs, evs) if hp is None else hp,
            max_hp=9999,
            item=items[index][0],
            item_name=items[index][1],
            ability_name="特性",
            ability_number=1,
            pp=pps[index],
        )
    return records


def opponent_record(make_record: MakeRecord) -> PokemonRecord:
    return make_record(
        species=10005,
        form=0,
        ability_name="压迫感",
        ability_number=1,
        nature_id=3,
        gender=0,
        ivs=(31,) * 6,
        level=50,
        hp=100,
        max_hp=100,
        moves=(1, 2, 3, 4),
        item_name="",
    )


def messages_of(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


# ---------------------------------------------------------------- read_rentals


def test_read_rentals_returns_name_ids_of_three_candidates_in_screen_order(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """选宝可梦界面三只的内存记录：返回按种类和形态认出来的三个 name_id，顺序和 starter_candidates 的地址顺序一样；
    读的就是 starter_candidates 这三个地址。
    """
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    records = {
        address: make_record(species=10001 + index, form=0)
        for index, address in enumerate(ADDRESSES.starter_candidates)
    }
    pk8 = make_pk8(records)
    monkeypatch.setattr(sw, "pk8", pk8)
    assert read_rentals(sw) == TEAM[: len(ADDRESSES.starter_candidates)]
    assert pk8.reads == [list(ADDRESSES.starter_candidates)]


# ---------------------------------------------------------------- read_team


def test_read_team_returns_full_hp_ratios_and_own_pp_of_first_pokemon(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """队伍四只都满血：team 是 [(name_id, 1.0), ...]，第一只是自己；own_pp 是第一只的 4 个招式的剩余 PP
    （别的队友的 PP 不算）；读的是 party 的四个地址，读一次。
    """
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    pps = [(10, 9, 8, 7), (1, 1, 1, 1), (2, 2, 2, 2), (3, 3, 3, 3)]
    pk8 = make_pk8(party_records(sw, make_record, pps=pps))
    monkeypatch.setattr(sw, "pk8", pk8)
    status = read_team(sw)
    assert status.team == [(name, 1.0) for name in TEAM]
    assert status.own_pp == [10, 9, 8, 7]
    assert pk8.reads == [list(ADDRESSES.party)]


def test_read_team_computes_hp_ratio_from_level_ivs_and_evs_not_from_record_max_hp(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """记录里的最大血量不对（9999）：血量上限按记录里的等级 100、个体值 31、努力值 252 算；
    当前血量是上限的一半时比例就是一半，当前血量用记录里的值。
    """
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    level, ivs, evs = 100, (31,) * 6, (252, 0, 0, 0, 0, 0)
    ceilings = [max_hp_of(sw, name, level, ivs, evs) for name in TEAM]
    hps = [ceilings[0] // 2, ceilings[1], ceilings[2] // 4, 0]
    pk8 = make_pk8(party_records(sw, make_record, level=level, ivs=ivs, evs=evs, hps=hps))
    monkeypatch.setattr(sw, "pk8", pk8)
    status = read_team(sw)
    assert [name for name, _ in status.team] == TEAM
    assert [ratio for _, ratio in status.team] == pytest.approx(
        [hps[index] / ceilings[index] for index in range(4)]
    )


def test_read_team_logs_hp_items_and_abilities(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """日志里有三行：队伍血量（名字 当前血量/上限）、队伍道具（带了的写道具名，没带的写「无」）、
    队伍特性（名字和编号）。「队伍: …，自己的 PP」那一行不在这里打。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    items = [(0, ""), (123, "讲究围巾"), (0, ""), (0, "")]
    records = party_records(sw, make_record, items=items)
    monkeypatch.setattr(sw, "pk8", make_pk8(records))
    read_team(sw)
    ceilings = [max_hp_of(sw, name, 50, (31,) * 6, (0,) * 6) for name in TEAM]
    shown = [sw.data.pokemon_object(name).name(sw.config.language) for name in TEAM]
    hp_line = "，".join(f"{name} {hp}/{hp}" for name, hp in zip(shown, ceilings, strict=True))
    messages = messages_of(caplog)
    assert f"队伍血量: {hp_line}" in messages
    assert "队伍道具: 无，讲究围巾，无，无" in messages
    assert "队伍特性: 特性（1），特性（1），特性（1），特性（1）" in messages
    assert not any(message.startswith("队伍: ") for message in messages)


# ---------------------------------------------------------------- read_opponent


def test_read_opponent_returns_name_id_recognized_from_record_and_logs_record(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """不是第 4 场：返回按对手内存记录的种类认出来的 name_id（斧牙龙）；读的是 opponent 这一个地址；
    日志里有「对手 …」一行：种类、特性、性格、性别、个体值、等级、血量、招式、道具。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    pk8 = make_pk8({ADDRESSES.opponent: opponent_record(make_record)})
    monkeypatch.setattr(sw, "pk8", pk8)
    assert read_opponent(sw) == OPPONENT
    assert pk8.reads == [[ADDRESSES.opponent]]
    assert (
        "对手 fraxure（种类 10005）：特性 压迫感（编号 1），性格 3，性别 0，个体值 [31, 31, 31, 31, 31, 31]，"
        "等级 50，记录里的血量 100/100，招式 [1, 2, 3, 4]，道具 无"
    ) in messages_of(caplog)


def test_read_opponent_returns_current_boss_in_fourth_battle(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """第 4 场（已经抓了 3 只）：返回这一局的首领 tapu-lele，不看内存记录里的种类；
    日志里的名字也是首领，种类还是内存记录里的编号。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    sw.game.num_caught = 3
    monkeypatch.setattr(sw, "pk8", make_pk8({ADDRESSES.opponent: opponent_record(make_record)}))
    assert read_opponent(sw) == sw.game.boss == "tapu-lele"
    assert any(
        message.startswith("对手 tapu-lele（种类 10005）：") for message in messages_of(caplog)
    )


# ---------------------------------------------------------------- read_hps_after_battle


def battle_hp(species: int, max_hp: int, hp: int) -> bytes:
    """战斗数据开头 6 字节：种类、战斗里的最大血量、当前血量，各 2 字节小端。"""
    return b"".join(value.to_bytes(2, "little") for value in (species, max_hp, hp))


def after_battle_session(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[LairSession, list[int]]:
    """队伍四只的内存记录（满血，等级 50）加上战斗数据（普通状态满血，用例里再改某一只）；
    返回 session 和四只的普通最大血量。
    """
    sw = make_lair_session()
    install_names(sw, monkeypatch)
    ceilings = [max_hp_of(sw, name, 50, (31,) * 6, (0,) * 6) for name in TEAM]
    monkeypatch.setattr(sw, "pk8", make_pk8(party_records(sw, make_record)))
    memory: Any = sw.memory
    for index, address in enumerate(ADDRESSES.party):
        memory.data[address - ADDRESSES.battle_data] = battle_hp(
            10001 + index, ceilings[index], ceilings[index]
        )
    return sw, ceilings


def test_read_hps_after_battle_uses_current_hp_from_battle_data(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """没极巨化：血量比例是战斗数据里的当前血量 ÷ 普通最大血量（不是队伍内存记录里那个满血的值）；
    名字按队伍内存记录认，顺序和 party 一样。
    """
    sw, ceilings = after_battle_session(make_lair_session, make_pk8, make_record, monkeypatch)
    memory: Any = sw.memory
    memory.data[ADDRESSES.party[2] - ADDRESSES.battle_data] = battle_hp(
        10003, ceilings[2], ceilings[2] // 2
    )
    team = read_hps_after_battle(sw)
    assert [name for name, _ in team] == TEAM
    assert [ratio for _, ratio in team] == pytest.approx(
        [1.0, 1.0, (ceilings[2] // 2) / ceilings[2], 1.0]
    )


def test_read_hps_after_battle_converts_dynamaxed_hp_back_to_normal(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """自己极巨化着（战斗里的最大血量比普通的大）：当前血量按「普通最大 ÷ 极巨化的最大」换回普通状态，
    比例按换回来的血量算；日志写出极巨化的血量和换算后的血量。
    """
    caplog.set_level(logging.DEBUG)
    sw, ceilings = after_battle_session(make_lair_session, make_pk8, make_record, monkeypatch)
    ceiling = ceilings[0]
    battle_max = round(ceiling * 1.9)
    current = battle_max // 3
    memory: Any = sw.memory
    memory.data[ADDRESSES.party[0] - ADDRESSES.battle_data] = battle_hp(10001, battle_max, current)
    normal = round(current * ceiling / battle_max)
    team = read_hps_after_battle(sw)
    assert team[0] == (TEAM[0], pytest.approx(normal / ceiling))
    assert [ratio for _, ratio in team[1:]] == [1.0, 1.0, 1.0]
    assert any(
        f"{current}/{battle_max}（极巨化，换算成 {normal}/{ceiling}）" in message
        for message in messages_of(caplog)
    )


def test_read_hps_after_battle_counts_fainted_pokemon_as_full_hp(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """这一场倒下的（当前血量 0，极巨化着倒下的也一样）：下一场回来是满血，比例按 1.0 算，日志里写明。"""
    caplog.set_level(logging.DEBUG)
    sw, ceilings = after_battle_session(make_lair_session, make_pk8, make_record, monkeypatch)
    memory: Any = sw.memory
    memory.data[ADDRESSES.party[0] - ADDRESSES.battle_data] = battle_hp(
        10001, round(ceilings[0] * 1.9), 0
    )
    memory.data[ADDRESSES.party[1] - ADDRESSES.battle_data] = battle_hp(10002, ceilings[1], 0)
    team = read_hps_after_battle(sw)
    assert [ratio for _, ratio in team] == [1.0, 1.0, 1.0, 1.0]
    assert sum(message.count("倒下，下一场回来是满血") for message in messages_of(caplog)) == 2


def test_read_hps_after_battle_raises_when_battle_data_species_differs_from_party(
    make_lair_session: SessionFactory,
    make_pk8: MakePk8,
    make_record: MakeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """战斗数据里的种类和队伍内存记录对不上（比如到了换不换的界面，战斗数据已经清掉）：抛 RuntimeError，
    报错里写出两边的种类。
    """
    sw, _ = after_battle_session(make_lair_session, make_pk8, make_record, monkeypatch)
    memory: Any = sw.memory
    memory.data[ADDRESSES.party[3] - ADDRESSES.battle_data] = battle_hp(0, 65280, 0)
    with pytest.raises(RuntimeError, match="战斗数据里的种类是 0，队伍内存里是 10004"):
        read_hps_after_battle(sw)


# ---------------------------------------------------------------- log_battle_data


def test_log_battle_data_reads_battle_data_through_memory_and_logs_each_pokemon(
    make_lair_session: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """对手和队伍四只的战斗数据都是用 sw.memory.peek 读的（地址是 PK8 记录的地址往前 battle_data，
    长度 0x2C8），每只一行日志：种类、血量、能力值、能力变化、招式和剩余 PP。
    """
    caplog.set_level(logging.DEBUG)
    addresses = [ADDRESSES.opponent, *ADDRESSES.party]
    sw = make_lair_session(
        data={address - ADDRESSES.battle_data: bytes(BATTLE_DATA_SIZE) for address in addresses}
    )
    move = sw.data.pokemon_object(OPPONENT).moves[0]
    data = bytearray(BATTLE_DATA_SIZE)
    data[0:6] = (
        (321).to_bytes(2, "little") + (200).to_bytes(2, "little") + (150).to_bytes(2, "little")
    )
    for index, stat in enumerate([11, 22, 33, 44, 55]):
        data[0x232 + 2 * index : 0x234 + 2 * index] = stat.to_bytes(2, "little")
    data[0x244:0x24B] = bytes([6, 7, 5, 6, 6, 6, 6])
    data[0x258:0x25A] = move.id_num.to_bytes(2, "little")
    data[0x25C], data[0x25D] = 9, 15
    data[0x258 + 28 : 0x25A + 28] = (9999).to_bytes(2, "little")
    data[0x25C + 28], data[0x25D + 28] = 3, 5
    memory: Any = sw.memory
    memory.data[ADDRESSES.opponent - ADDRESSES.battle_data] = bytes(data)
    log_battle_data(sw, [OPPONENT, *TEAM])
    assert memory.reads == [
        ("peek", address - ADDRESSES.battle_data, BATTLE_DATA_SIZE) for address in addresses
    ]
    messages = messages_of(caplog)
    assert (
        f"回合数据 对手 {OPPONENT}（种类 321）：血量 150/200，能力 [11, 22, 33, 44, 55]，"
        f"变化 [0, 1, -1, 0, 0, 0, 0]，招式 {move.name(sw.config.language)} 9/15、9999 3/5"
    ) in messages
    assert sum(message.startswith("回合数据 ") for message in messages) == 5
    assert any(message.startswith(f"回合数据 队友3 {TEAM[3]}（种类 0）") for message in messages)
