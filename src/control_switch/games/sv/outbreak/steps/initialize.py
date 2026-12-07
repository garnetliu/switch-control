"""initialize：重启游戏，停在标题画面时改大量出现的种类、位置和击败数，再进游戏。"""

import logging
import time

from control_switch.clients.log import new_log
from control_switch.games.sv.actions import exit_to_overworld, save_game

from ..actions import (
    check_config,
    enter_game_to_overworld,
    read_outbreak,
    restart_to_title_screen,
)
from ..keys import FIELDS, OUTBREAK_ACTIVE, OUTBREAK_KEYS, PLAYER_FIELD, PLAYER_POSITION
from ..session import OutbreakSession


def initialize(sw: OutbreakSession) -> str:
    """把要刷的那个大量出现改成 config.species、挪到 config.center，人也挪过去，把所有大量出现的击败数改满。

    照 PokeViewer.NET 的做法：存档，关掉游戏重开，停在标题画面时改内存里的存档块，再进游戏。
    进了游戏之后再改不管用：游戏用的是它自己读进去的那一份，存档时还会把那一份写回来（真机上试过）。
    config.setup 关着就不重启，只找到存档块表。
    config 里填错的值一开始就抛错；人不在要刷的那张地图，存档之后、重启之前抛错。
    """
    config = sw.config
    new_log(sw.config.log_dir, sw.switch, "start")
    check_config(sw)
    # 启动时可能停在主菜单、盒子或野餐里，先退回野外：存档和做三明治都要从野外开始
    exit_to_overworld(sw)
    sw.blocks.locate()
    logging.info(f"现在：{read_outbreak(sw, config.region, config.index)}")
    if not config.setup:
        return "sandwich"
    save_game(sw)
    # 存档块要存档之后才是人现在所在的地图，所以存档之后、重启之前才查
    if config.center is not None:
        _check_player_map(sw)
    restart_to_title_screen(sw)
    if config.species:
        _write_species(sw)
    if config.center is not None:
        _write_center(sw)
    for region, active_key in OUTBREAK_ACTIVE.items():
        active = sw.blocks.read_byte(active_key)
        for index in range(min(active, len(OUTBREAK_KEYS[region]))):
            _fill_knockouts(sw, region, index)
    enter_game_to_overworld(sw)
    # 刚认出野外画面时人还动不了，马上按键会被吃掉
    time.sleep(config.enter_wait)
    sw.blocks.locate()
    logging.info(f"改完进游戏：{read_outbreak(sw, config.region, config.index)}")
    return "sandwich"


def _write_species(sw: OutbreakSession) -> None:
    """把要刷的那个大量出现的种类和形态改成 config.species、config.form，已经是了就不动。"""
    config = sw.config
    keys = OUTBREAK_KEYS[config.region][config.index]
    wanted = sw.blocks.species_id(config.species)
    current = sw.blocks.read_int(keys.species)
    current_form = sw.blocks.read_byte(keys.form)
    name = f"{config.region}第 {config.index + 1} 个大量出现"
    if (current, current_form) == (wanted, config.form):
        logging.info(f"{name}：已经是{config.species}（形态 {config.form}）")
        return
    sw.blocks.write_int(keys.species, wanted)
    sw.blocks.write_byte(keys.form, config.form)
    written = (sw.blocks.read_int(keys.species), sw.blocks.read_byte(keys.form))
    if written != (wanted, config.form):
        raise RuntimeError(f"{name}：种类和形态写成 {(wanted, config.form)}，读回来是 {written}")
    logging.info(
        f"{name}：{sw.blocks.species_name(current)}（形态 {current_form}）"
        f"改成{config.species}（形态 {config.form}）"
    )


def _check_player_map(sw: OutbreakSession) -> None:
    """人不在 config.region 这张地图上抛 RuntimeError：只改坐标换不了地图。"""
    config = sw.config
    field = FIELDS[sw.blocks.read_byte(PLAYER_FIELD)]
    if field != config.region:
        raise RuntimeError(f"人在{field}，要刷的大量出现在{config.region}，先去{config.region}再跑")


def _write_center(sw: OutbreakSession) -> None:
    """把要刷的那个大量出现的中心改成 config.center，人的坐标也改成那里（高 center_height）。

    两处都写完读回来核对（blocks.write_floats 做），不一样抛 RuntimeError。
    """
    config = sw.config
    assert config.center is not None
    x, y, z = config.center
    sw.blocks.write_floats(OUTBREAK_KEYS[config.region][config.index].center, (x, y, z))
    sw.blocks.write_floats(PLAYER_POSITION, (x, y + config.center_height, z))
    logging.info(
        f"{config.region}第 {config.index + 1} 个大量出现和人都挪到 ({x:.0f}, {y:.0f}, {z:.0f})"
    )


def _fill_knockouts(sw: OutbreakSession, region: str, index: int) -> None:
    """把 region 的第 index 个大量出现的击败数改满，已经够了就不动。"""
    name = f"{region}第 {index + 1} 个大量出现"
    keys = OUTBREAK_KEYS[region][index]
    count = sw.blocks.read_int(keys.knockouts)
    total = sw.blocks.read_int(keys.total)
    if count >= sw.config.knockout_enough:
        logging.info(f"{name}：击败数 {count}/{total}，不用改")
        return
    wanted = min(sw.config.knockout_count, total - 1)
    if wanted < sw.config.knockout_enough:
        logging.info(
            f"{name}：击败数 {count}/{total}，总数太少，改不到 {sw.config.knockout_enough}"
        )
        return
    sw.blocks.write_int(keys.knockouts, wanted)
    written = sw.blocks.read_int(keys.knockouts)
    if written != wanted:
        raise RuntimeError(f"{name}：击败数写成 {wanted}，读回来是 {written}")
    logging.info(f"{name}：击败数 {count} 改成 {wanted}，总数 {total}")
