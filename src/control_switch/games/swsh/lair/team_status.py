"""战斗开始时读到的队伍数据。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class TeamStatus:
    """team 是 [(name_id, 血量比例), ...]，第一只是自己；own_pp 是自己四个招式剩的 PP。"""

    team: list[tuple[str, float]]
    own_pp: list[int]
