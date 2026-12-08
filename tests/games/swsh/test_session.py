"""control_switch.games.swsh.session：SwshSession。"""

from control_switch.games.swsh.config import SwshConfig
from control_switch.games.swsh.session import SwshSession
from control_switch.session import Session


def test_swsh_session_uses_swsh_config() -> None:
    """SwshSession 是 Session 的子类，CONFIG 是 SwshConfig。"""
    assert issubclass(SwshSession, Session)
    assert SwshSession.CONFIG is SwshConfig
