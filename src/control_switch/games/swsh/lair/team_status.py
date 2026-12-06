"""战斗开始时读到的队伍数据。"""

from dataclasses import dataclass

# game.team 里自己带的是谁还不知道时（没破解的机器，研究员换了之后画面上不显示给的是哪只），名字记成这个，
# 下一场战斗读队伍时再从画面上认（见 screen_battle.read_team）
UNKNOWN_POKEMON = "不知道"


@dataclass(frozen=True)
class TeamStatus:
    """team 是 [(name_id, 血量比例), ...]，第一只是自己；own_pp 是自己四个招式剩的 PP。"""

    team: list[tuple[str, float]]
    own_pp: list[int]
