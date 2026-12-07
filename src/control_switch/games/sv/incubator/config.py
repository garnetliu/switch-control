"""孵蛋刷闪的配置：玩法、走路路线、坐标、颜色阈值、等待时间。

坐标是占画面宽高的比例，720p（botbase）和 1080p（采集卡）通用；
照 PokemonAutomation（Arduino-Source）的 PokemonSV 孵蛋流程，真机上和上游不同的在 README 里写明。
几个脚本共用的画面判断（对话框、野外、野餐、主菜单）的配置在 SvConfig。
"""

from control_switch.games.sv.config import SvConfig


class IncubatorConfig(SvConfig):
    """孵蛋刷闪的配置。"""

    log_dir = SvConfig.root / "runs" / "logs" / "incubator"
    # 孵出闪光时的截图，几个脚本、几台机器共用这一个目录
    shiny_dir = SvConfig.root / "runs" / "shinys"

    # ---- 玩法 ----
    # 野餐队伍里的百变怪（不是亲代），盒子面板上读到的种类名
    ditto_name = "百变怪"
    # 做的三明治：超级花生酱三明治的食谱编号
    recipe_number = 17
    # 一次野餐最多收几个蛋，收蛋最多等几秒（三明治的效果 30 分钟）
    max_eggs = 30
    fetch_limit = 1800
    # 一共有多少个盒子，最后一个往后是第一个
    box_count = 32
    # 盒子有多少行多少列
    box_rows = 5
    box_columns = 6
    # 队伍一共有多少个
    party_rows = 6
    # 要孵的个体：评定页上六项要的判定词，顺序是 HP、攻击、防御、特攻、特防、速度。
    # 判定词和个体值：最棒 31、了不起 30、非常好 26~29、相当好 16~25、一般般 1~15、也许不行 0
    iv_target = ("最棒", "最棒", "最棒", "最棒", "最棒", "最棒")
    # 要孵的性格，评定页「性格」那一格的字
    nature_target = "固执"
    # 要孵的特性，能力页「特性」那一格的字；空的是不管特性。设置了的话换亲代时特性最优先
    ability_target = "顺手牵羊"
