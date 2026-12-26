"""MaxLairConfig：极巨大冒险的配置。"""

from control_switch.config import BaseConfig


class MaxLairConfig(BaseConfig):
    """极巨大冒险的配置。"""

    # 极矿石少于几个时提醒，也不再用 keep path
    min_ore = 50
    # 球少于几个时提醒
    min_balls = 10
    # 摇杆推多少秒，光标、箭头移一格
    stick_hold = 0.08
