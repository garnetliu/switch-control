"""MaxLairSwitch：极巨大冒险的一台机器。"""

from control_switch.clients import Switch

from ..types import Game


class MaxLairSwitch(Switch):
    """极巨大冒险的一台机器，带着只有这台自己用的数据。"""

    game: Game | None = None
