"""从标题画面进游戏，等到回到野外。"""

from control_switch.actions import enter_game, wait_until
from control_switch.games.sv import verify

from ..session import OutbreakSession


def enter_game_to_overworld(sw: OutbreakSession) -> None:
    """从标题画面进游戏，等到回到野外（最多 enter_timeout 秒）。"""
    config = sw.config
    enter_game(sw)
    wait_until(
        sw,
        lambda s: verify.is_overworld(s, config),
        "进游戏之后回到野外",
        timeout=config.enter_timeout,
    )
