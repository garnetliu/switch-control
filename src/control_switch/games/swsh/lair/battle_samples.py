"""战斗数据的采样本：破解的机器读完队伍、对手之后，把战斗菜单、招式菜单的截图和内存读到的值存下来。

答案的格式（样本在 runs/samples/swsh-lair/ 下，见 samples.py）：
- battle/：战斗菜单出来时的截图。{"team": [[name_id, 血量比例] × 4，第一只是自己], "opponent": 对手的 name_id,
  "num_caught": 这时已抓到几只, "boss": 这一局的首领}。队伍读完先存，对手读完补进 opponent。
- moves/：招式菜单出来时的截图。自己四个招式剩的 PP（整数列表）。
- opponent_list/：按 Y 打开的宝可梦列表（上面一张对手的卡片，卡片上有对手的小图标）。
  答案是 {"opponent": 对手的 name_id, "type_ids": 对手的属性}。
采样本只是收集素材，菜单没等到、没打开都只记警告（没打开招式菜单就不存 moves 样本），不影响脚本往下跑。
"""

import logging

from . import battle_menus, samples, screen_battle
from .session import LairSession
from .team_status import TeamStatus


def record_team(sw: LairSession, status: TeamStatus) -> None:
    """collect_samples 开着时：在战斗菜单上存 battle 样本，再打开招式菜单存 moves 样本；关着什么都不做。"""
    if not sw.config.collect_samples:
        return
    image = screen_battle.wait_battle_screen(sw)
    answer = {
        "team": status.team,
        "opponent": None,
        "num_caught": sw.game.num_caught,
        "boss": sw.game.boss,
    }
    sample = samples.record(sw, "battle", answer, image)
    sw.game.battle_sample = sample
    if not battle_menus.battle_menu_shown(sw, image):
        logging.warning("现在不在战斗菜单上，不存 moves 样本")
        return
    moves_image = screen_battle.open_move_list(sw)
    if moves_image is None:
        logging.warning("招式列表没打开，不存 moves 样本")
        return
    samples.record(sw, "moves", status.own_pp, moves_image)
    try:
        screen_battle.close_move_list(sw)
    except TimeoutError as error:
        logging.warning(str(error))


def record_opponent(sw: LairSession, name_id: str) -> None:
    """collect_samples 开着时：把对手补进刚存的 battle 样本；关着或者还没存过 battle 样本什么都不做。"""
    sample = sw.game.battle_sample
    if not sw.config.collect_samples or sample is None:
        return
    samples.add_to_answer(sample, "opponent", name_id)
    sw.game.battle_sample = None
    list_image = screen_battle.open_opponent_list(sw)
    if list_image is None:
        logging.warning("宝可梦列表没打开，不存 opponent_list 样本")
        return
    answer = {"opponent": name_id, "type_ids": sw.data.pokemon_object(name_id).type_ids}
    samples.record(sw, "opponent_list", answer, list_image)
    try:
        screen_battle.close_opponent_screens(sw)
    except TimeoutError as error:
        logging.warning(str(error))
