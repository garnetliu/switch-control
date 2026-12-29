"""MaxLairConfig：极巨大冒险的配置。"""

import os

from control_switch.config import BaseConfig


class MaxLairConfig(BaseConfig):
    """极巨大冒险的配置。"""

    # 等真人加入时，发组队密码的 Discord 频道的 Webhook 地址。.env 里不写是 None，不发
    link_code_webhook_url = os.environ.get("DISCORD_LINK_CODE_WEBHOOK_URL") or None
    # 极矿石少于几个时提醒，也不再用 keep path
    min_ore = 50
    # 还没用 keep path 的路线图：打赢、倒下不超过几次、不超过几分钟，就用 keep path
    keep_max_faints = 1
    keep_max_minutes = 10.0
    # 组队比单人慢，上面的分钟数乘这个倍数。实测同样的回合数，组队平均多用 17% 的时间
    keep_team_time_ratio = 1.2
    # 正在用 keep path 的路线图：打满 keep_rounds 局之前，输了 keep_max_losses 局就不再用；
    # 打满之后，胜率低于 keep_min_win_rate 就不再用
    keep_rounds = 10
    keep_max_losses = 2
    keep_min_win_rate = 0.9
    # 球少于几个时提醒
    min_balls = 10
    # 摇杆推多少秒，光标、箭头移一格
    stick_hold = 0.08
