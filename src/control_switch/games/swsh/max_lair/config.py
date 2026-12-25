"""MaxLairConfig：极巨大冒险的配置。"""

from control_switch.config import BaseConfig


class MaxLairConfig(BaseConfig):
    """极巨大冒险的配置。"""

    # 极矿石少于几个时提醒，也不再用 keep path
    min_ore = 50
    # 球少于几个时提醒
    min_balls = 10
    # 一个队伍几个人，人不够的由电脑队友补上
    players = 4
    # 一局里整个队伍一共倒下几次就输
    lives = 4
