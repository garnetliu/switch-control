"""大量出现刷闪的配置。"""

from control_switch.games.sv.config import SvConfig


class OutbreakConfig(SvConfig):
    """大量出现刷闪的配置。"""

    # 存档块表的指针链：main+... → ...，照 Eppin/Sysbot.NET（朱紫 4.0.0）的 PokeDataOffsetsSV
    block_key_pointer = (0x47350D8, 0xD8, 0x0, 0x0, 0x30, 0x0)
    # 日志和出错时的截图
    log_dir = SvConfig.root / "runs" / "logs" / "sv-outbreak"

    # ---- 刷哪一个 ----
    # 用哪张地图的第几个大量出现（从 0 数）：「帕底亚」「北上乡」「蓝莓学园」。人要在这张地图上
    region = "北上乡"
    index = 0
    # 要刷的宝可梦，写简体中文名。重启时在标题画面把这个大量出现的种类改成它；空着就不改种类
    species = "斯魔茶"
    # 形态编号，和种类一起改。斯魔茶 0 是冒牌货、1 是真品。species 空着时不改
    form = 1
    # 把这个大量出现挪到哪里，x、y、z。重启时在标题画面把它的中心和人的坐标都改成这里，进游戏人就站在中心；
    # None 就不挪，人要自己站到中心。要挑环境对得上的刷新点，不然刷不出来：斯魔茶只在竹林刷，
    # 这是北上乡竹林里的一个刷新点（北上乡的竹林刷新点都在 x 1354~1742、z -746~-530 之间）
    center: tuple[float, float, float] | None = (1554.752, 107.916, -657.982)
    # 人比中心高多少（也是抓的时候人比闪光高多少），免得卡进地里
    center_height = 0.5
    # 只有这些种类的闪光才去抓，写简体中文名；空着就是任何闪光都抓（有没有证章、体型多大都抓）
    targets: tuple[str, ...] = ()

    # ---- 标题画面 ----
    # initialize 要不要重启一次游戏，在标题画面改种类、位置和击败数
    setup = True
    # 击败数达到 knockout_enough 就不改；不够的改成 knockout_count，但不超过这个大量出现的总数减 1
    knockout_enough = 60
    knockout_count = 64
    # 重启游戏后，开场的彩色画面出现再等几秒才改，等存档读进内存
    title_wait = 19.0
    # 从标题画面进游戏，画面变黑之后最多等几秒回到野外，回到之后再等几秒让人能动
    enter_timeout = 120.0
    enter_wait = 5.0

    # ---- 三明治 ----
    # 做哪个三明治：食力里除了闪耀力、称号力之外的那一种（「遭遇力」「大大力」「小小力」），和食力的属性。
    # 属性要和刷的宝可梦一样。做法在 data/sandwiches.json 里。sandwich_power 空着就不做三明治
    sandwich_power = "小小力"
    sandwich_type = "草"
    # 三明治的效果 30 分钟，吃了多少秒之后重新做
    sandwich_seconds = 28 * 60

    # ---- 抓 ----
    # 刷到闪光之后要不要自己去抓；不抓就推送完停下
    capture = True
    # 丢哪种球，写简体中文名
    throw_ball = "大师球"
    # 抓到之后把球改成哪种，写简体中文名；空着就不改
    keep_ball = "究极球"
    # 重启后把人放在闪光旁边多远（方向挑离别的宝可梦最远的）；高度比闪光高 center_height。
    # 放 3 米时体型 0 的那只连着 3 次没碰上（它个头小、会走开，旁边别的斯魔茶先撞上来），放 1 米一次就碰上了
    capture_distance = 1.0
    # 进游戏后朝闪光走，从开始走到出战斗菜单最多几秒，还没进战斗就算失败
    battle_timeout = 60.0
    # 人现在的坐标（实时的，3 个 float）的指针链，照 shinyhuntet/Sysbot.NET 的 CollisionPointer
    player_pointer = (0x4734F78, 0x70, 0x48, 0x0, 0x08, 0x80)
    # 朝闪光走的时候每次推多少秒摇杆，推完等多少秒再读坐标
    walk_push = 0.25
    walk_settle = 0.35
    # 丢了球之后最多等几秒回到野外
    caught_timeout = 180.0
    # 队伍里第 0 只宝可梦数据的指针链，第 3 级每往后一只加 8；队伍一共几只
    party_pointer = (0x4763C98, 0x8, 0x30, 0x30, 0x0)
    party_size = 6
    # 第 1 个盒子第 1 格宝可梦数据的指针链，盒子和格子都是连着放的，照 Eppin/Sysbot.NET 的 BoxStartPokemonPointer；
    # 一共几个盒子，一行几格
    box_pointer = (0x47350D8, 0xD8, 0x8, 0xB8, 0x30, 0x9D0, 0x0)
    box_count = 32
    box_columns = 6

    # ---- 刷新和读 ----
    # 收起野餐之后先等几秒再存档，让身边的宝可梦生成完。真机上不等只读到 4~6 只，等 3 秒 10 只左右，
    # 等 6 秒就是满的 15 只，再多等没有用
    spawn_wait = 6.0
    # 在主菜单里按了「是」存档之后，最多等几秒存档块变成新的
    save_timeout = 10.0
