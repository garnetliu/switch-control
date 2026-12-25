"""LobbyJoinedGone：按了「准备就绪！」。"""

from control_switch.clients import Screenshot

from .lobby_joined import LobbyJoined


class LobbyJoinedGone(LobbyJoined):
    """菜单不是「准备就绪！ / 退出」，或者变灰、没有箭头了。"""

    description = "按了准备就绪"
    # 偶尔一张图认不出来不算
    stable_for = 0.5

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
