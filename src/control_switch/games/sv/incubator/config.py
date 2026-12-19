"""IncubatorConfig：孵蛋刷闪的配置。"""

from control_switch.config import BaseConfig


class IncubatorConfig(BaseConfig):
    """孵蛋刷闪的固定值：盒子和队伍的大小、野餐队伍里的百变怪、拿蛋时收几个蛋、评定页的判定词。"""

    # 一共有多少个盒子，最后一个往后是第一个
    box_count = 32
    # 盒子有多少行多少列
    box_rows = 5
    box_columns = 6
    # 队伍一共有多少个
    party_rows = 6
    # 野餐队伍里的百变怪（不是亲代），盒子面板上读到的种类名
    ditto_name = "百变怪"
    # 一次野餐收几个蛋，收蛋最多等几秒（三明治的效果 30 分钟）
    max_eggs = 30
    fetch_limit = 1800
    # 评定页上的判定词和对应的个体值：最棒 31、了不起 30、非常好 26~29、相当好 16~25、一般般 1~15、也许不行 0
    judgements = ("最棒", "了不起", "非常好", "相当好", "一般般", "也许不行")
