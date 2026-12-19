"""极巨大冒险的配置：路径、界面区域、游戏参数。"""

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import ClassVar

from control_switch.config import BaseConfig
from control_switch.types import Hsv, Rect

# 岔路口的光标区域：{(出发层号, 出发列号): (能走到的每一列的光标区域, ...)}
PathCursors = dict[tuple[int, int], tuple[Rect, ...]]


@dataclass(frozen=True)
class RentalCardRects:
    """选宝可梦界面右侧一张租借宝可梦卡片上要读的几块区域。"""

    name: Rect
    types: Rect
    ability: Rect
    moves: tuple[Rect, Rect, Rect, Rect]


def _rental_card(index: int) -> RentalCardRects:
    """第 index 张卡片（0 到 2）：三张卡片每张往下 0.258，上面的区域都是照第一张量的。"""
    shift = index * 0.258

    def at(left: float, top: float, right: float, bottom: float) -> Rect:
        return ((left, top + shift), (right, bottom + shift))

    # 招式四行，每行往下 0.0588，招式名在图标右边，不含右边的 PP
    first, second, third, fourth = (
        at(0.708, 0.159 + 0.0588 * row, 0.88, 0.197 + 0.0588 * row) for row in range(4)
    )
    return RentalCardRects(
        name=at(0.485, 0.285, 0.665, 0.330),
        # 属性标签有一或两个，区域留到标签往下两个的高度；左边不含宝可梦的图标
        types=at(0.55, 0.155, 0.69, 0.27),
        ability=at(0.485, 0.337, 0.665, 0.372),
        moves=(first, second, third, fourth),
    )


class Addresses:
    """游戏内存地址。"""

    # 当前冒险 seed，8 字节
    seed = 0x4514A4B0
    # 目标首领 PK8 指针链：main+... → ...
    boss_pointer = (0x26365B8, 0x68, 0x78, 0x88, 0xD08, 0x950, 0xD0)
    # 租借候选 1–3，各 0x158 字节
    starter_candidates = (0x83E93070, 0x83E93300, 0x83E93590)
    # 队伍 P1–P4，各 0x158 字节；P1 是自己
    party = (0x886B67C8, 0x886BC348, 0x886B9588, 0x886BF108)
    # 当前对手，0x158 字节
    opponent = 0x886A95B8
    # 队伍和对手的 PK8 记录往前这么多字节起是战斗用的数据：血量、能力值、能力变化、招式和 PP（见 battle._log_turn）
    battle_data = 0x4E8
    # LairSpeciesNote 1–4，每项开头 2 字节是 species
    lair_notes = (0x50B12278, 0x50B122B0, 0x50B122E8, 0x50B12320)
    # 冒险界面状态
    interface = 0x16E498
    # 冒险辅助界面状态（main）
    aux_interface = 0x2955BA0
    # 招式数据，下一条 +0xC
    moves = 0x840A5B10
    # 团体战大厅
    raid_lobby = 0xAF285118
    # 团体战房主所选宝可梦 species；形态 +0x4、性别 +0x8、闪光 +0xC、锁定 +0x1C
    raid_owner_species = 0x8398A294
    # 团体战首领
    raid_boss = 0x8398A25C
    # 背包的道具块，里面每格 4 字节小端：低 11 位是道具编号，第 15 位起 10 位是数量
    items = 0x45067A98
    # 精灵球口袋在道具块的 0xF0，30 格
    ball_pouch_offset = 0xF0
    ball_pouch_slots = 30
    # 普通道具口袋在道具块的 0x2F8，550 格
    item_pouch_offset = 0x2F8
    item_pouch_slots = 550
    # 存档数据块的表里放神兽「抓过没有」那一段的范围（见 memory.caught_legends），每项 0x20 字节
    caught_table = (0x4504C848, 0x4504CEA8)
    # 表里「极巨大冒险的究极异兽解锁了没有」那一项
    ultra_beasts_entry = 0x45042208
    # 战斗状态（剑）：0 不在战斗，0x40/0x41 在战斗
    battle_state_sword = 0x3F128624
    # 战斗状态（盾）
    battle_state_shield = 0x3F128626


class Rects:
    """画面上的坐标范围。"""

    # 画面底部的文字面板一共三种：黑色占满左右的、黑色只在中间的、白色在中间的。
    # 每种面板的文字行一个范围：上下到文字的间距一样，左边从文字开头往左留一点。
    # 黑色占满面板（战斗文字、「×××出现了！」、战败）的第一行和第二行；
    # 右边按见过最长的一行（13 个字，「夜暮林夕的沙铃仙人掌使出了」）再多留三分之一
    black_full_line1: Rect = ((0.087, 0.815), (0.586, 0.884))
    black_full_line2: Rect = ((0.087, 0.888), (0.586, 0.958))
    # 黑色中间面板（「要走哪条路？」、「遇到了背包客！」、换不换的结果）的第一行
    black_center_line1: Rect = ((0.277, 0.815), (0.72, 0.884))
    # 同一个面板的第二行，位置照着占满的那个面板的第二行定的
    black_center_line2: Rect = ((0.277, 0.888), (0.72, 0.958))
    # 白色中间面板（科学家的对话）的第一行
    white_center_line1: Rect = ((0.21, 0.815), (0.80, 0.884))
    # 找对话菜单时的搜索范围，比菜单大一圈
    menu_search: Rect = ((0.60, 0.45), (0.90, 0.79))
    # 极巨大冒险大厅右下角的菜单
    lobby_menu: Rect = ((0.6, 0.65), (0.98, 0.92))
    # 选初始宝可梦界面左上角的「按顺序选择」
    starter_hint: Rect = ((0.015, 0.068), (0.14, 0.122))
    # 选初始宝可梦界面右侧三张租借宝可梦卡片上的名字、属性、特性和招式
    rental_cards: tuple[RentalCardRects, RentalCardRects, RentalCardRects] = (
        _rental_card(0),
        _rental_card(1),
        _rental_card(2),
    )
    # 选初始宝可梦界面左下角的对话框（「你可以租用宝可梦，并带上它去探险！」），比实际的小一圈
    rental_dialog: Rect = ((0.26, 0.80), (0.74, 0.93))
    # 选初始宝可梦界面右侧三个候选的名字区域，选中的是黑底
    starter_candidates: tuple[Rect, Rect, Rect] = (
        ((0.485, 0.150), (0.665, 0.385)),
        ((0.485, 0.395), (0.665, 0.645)),
        ((0.485, 0.655), (0.665, 0.907)),
    )
    # 路线图第 2、3 层四列的左右范围：(左, 右)。上下范围由用的地方自己定
    path_columns: tuple[tuple[float, float], ...] = (
        (0.14, 0.32),
        (0.38, 0.55),
        (0.61, 0.78),
        (0.84, 1.0),
    )
    # 读地图类型时最左一列的左右范围，比 path_columns 的第一列窄：三种地图类型第 2 层
    # 最左的图标都在 0.170–0.209 之间，两边各留 0.012（720 行的画面上 15 像素）
    path_first_column: tuple[float, float] = (0.158, 0.221)
    # 战斗界面的结算标题
    result_title: Rect = ((0.58, 0.20), (0.95, 0.29))
    # 战斗菜单第一项的文字：平时是「战斗」，自己倒下时是「助威」
    battle_menu_text: Rect = ((0.815, 0.685), (0.895, 0.76))
    # 战斗菜单出来时：自己的血条；左上角三个队友的图标和血条（三个队友从上往下）。
    # 坐标起初取自 PokemonAutomation 的 BattleMenuReader，血条按我们 1280x720 的样本重新量过：
    # 血条上下各缩进一行像素，左右正好是满血时绿色的两端
    own_hp_bar: Rect = ((0.0672, 0.9111), (0.2758, 0.9194))
    # 战斗菜单出来时左下角自己的名字（性别符号在名字右边，不在框里）
    own_name: Rect = ((0.060, 0.862), (0.150, 0.906))
    ally_icons: tuple[Rect, Rect, Rect] = (
        ((0.010, 0.040), (0.062, 0.101)),
        ((0.010, 0.136), (0.062, 0.197)),
        ((0.010, 0.232), (0.062, 0.293)),
    )
    ally_hp_bars: tuple[Rect, Rect, Rect] = (
        ((0.0711, 0.0931), (0.1289, 0.1014)),
        ((0.0711, 0.1889), (0.1289, 0.1972)),
        ((0.0711, 0.2847), (0.1289, 0.2931)),
    )
    # 招式列表上每个招式右边的「现在/上限」PP，取自 PokemonAutomation；光标停着的那一行整体往左移，所以左边放宽
    move_pp: tuple[Rect, Rect, Rect, Rect] = (
        ((0.885, 0.613), (0.972, 0.676)),
        ((0.885, 0.710), (0.972, 0.773)),
        ((0.885, 0.807), (0.972, 0.870)),
        ((0.885, 0.904), (0.972, 0.967)),
    )
    # 战斗菜单出来时顶部中间的对手名字，正好一行字，不含下面的血条
    opponent_name: Rect = ((0.30, 0.02), (0.70, 0.105))
    # 按 Y 打开的宝可梦列表上，对手卡片左边的图标：上游小图整格放大 8/3 倍，720 行的画面上是 181×149，
    # 格子左上角在 (456, 180)，底边和宽度固定，高的宝可梦往上伸。框比格子四周各大 8 个像素，
    # 比的时候图标在框里滑动对齐（快拳郎比别的低 5 个像素）
    opponent_list_icon: Rect = ((448 / 1280, 172 / 720), (645 / 1280, 337 / 720))
    # 招式列表每一行左边的光标「>」
    move_cursor_rects: tuple[Rect, Rect, Rect, Rect] = (
        ((0.645, 0.60), (0.68, 0.69)),
        ((0.645, 0.70), (0.68, 0.79)),
        ((0.645, 0.80), (0.68, 0.88)),
        ((0.645, 0.89), (0.68, 0.98)),
    )
    # 招式列表正上方的「Y 招式说明」：招式列表在的时候才有，战斗菜单上同一个位置是「Y 信息」，
    # 选目标界面上没有字
    move_hint: Rect = ((0.875, 0.485), (1.0, 0.54))
    # 招式列表左边的「极巨化」按钮和它左边的光标
    dynamax_button: Rect = ((0.575, 0.80), (0.61, 0.84))
    dynamax_cursor: Rect = ((0.515, 0.83), (0.55, 0.92))
    # 选目标界面：对手卡片和四张我方卡片左边的光标，五个框一样大
    target_cursor: Rect = ((0.358, 0.36), (0.398, 0.435))
    ally_target_cursor_rects: tuple[Rect, Rect, Rect, Rect] = (
        ((0.003, 0.553), (0.043, 0.628)),
        ((0.2382, 0.553), (0.2782, 0.628)),
        ((0.4734, 0.553), (0.5134, 0.628)),
        ((0.7086, 0.553), (0.7486, 0.628)),
    )
    # 选目标界面：光标右边那张卡片中间的一段，用来看这张卡片能不能选
    target_card: Rect = ((0.458, 0.36), (0.548, 0.435))
    ally_target_card_rects: tuple[Rect, Rect, Rect, Rect] = (
        ((0.103, 0.553), (0.193, 0.628)),
        ((0.3382, 0.553), (0.4282, 0.628)),
        ((0.5734, 0.553), (0.6634, 0.628)),
        ((0.8086, 0.553), (0.8986, 0.628)),
    )
    # 捕捉菜单：「捕捉 / 不捕捉」，选中项黑底、另一项白底
    catch_black: Rect = ((0.82, 0.845), (0.95, 0.855))
    catch_white: Rect = ((0.82, 0.925), (0.95, 0.935))
    # 「捕捉」这一项的黑色选项框，不含左边的光标
    catch_option: Rect = ((0.82, 0.835), (0.99, 0.905))
    # 选球界面的「使用」按钮，不含左边的光标
    ball_use: Rect = ((0.71, 0.835), (0.885, 0.9))
    # 和科学家对话时右上角的极矿石数量：上面一条橙色的细条（出现说明这时显示着极矿石），和条下面的数字。
    # 坐标取自 PokemonAutomation 的 enter_lobby，用 5 份真机样本核对过
    ore_bar: Rect = ((0.930, 0.052), (0.995, 0.060))
    ore_count: Rect = ((0.945, 0.010), (0.9975, 0.060))
    # 选球界面顶部的球名和数量
    ball_name: Rect = ((0.70, 0.62), (0.88, 0.69))
    ball_count: Rect = ((0.88, 0.62), (0.97, 0.69))
    # 抓到后换不换的界面：两个选项、光标、队伍血量、新卡片、玩家名字
    swap_options: tuple[Rect, Rect] = (
        ((0.56, 0.765), (0.90, 0.83)),
        ((0.56, 0.845), (0.90, 0.905)),
    )
    swap_cursors: tuple[Rect, Rect] = (
        ((0.525, 0.76), (0.565, 0.83)),
        ((0.525, 0.84), (0.565, 0.91)),
    )
    swap_hp: Rect = ((0.20, 0.33), (0.34, 0.68))
    caught_name: Rect = ((0.48, 0.60), (0.665, 0.65))
    caught_ability: Rect = ((0.48, 0.645), (0.60, 0.70))
    swap_players: tuple[Rect, Rect, Rect, Rect] = (
        ((0.0, 0.345), (0.15, 0.40)),
        ((0.0, 0.435), (0.15, 0.49)),
        ((0.0, 0.525), (0.15, 0.58)),
        ((0.0, 0.615), (0.15, 0.665)),
    )
    # 结算：列表、左侧预览、弹出菜单、资料页、闪光标志、是否确认
    result_rows: tuple[Rect, Rect, Rect, Rect] = (
        ((0.60, 0.32), (0.905, 0.44)),
        ((0.60, 0.455), (0.905, 0.57)),
        ((0.60, 0.59), (0.905, 0.705)),
        ((0.60, 0.725), (0.905, 0.84)),
    )
    result_preview: Rect = ((0.02, 0.18), (0.55, 0.86))
    result_menu: Rect = ((0.55, 0.30), (1.0, 0.90))
    # 在列表第一只上按 A 弹出的「选择 / 查看能力 / 取消」菜单，和里面「查看能力」这一项
    result_option_menu: Rect = ((0.735, 0.375), (0.895, 0.585))
    result_view_ability: Rect = ((0.75, 0.455), (0.87, 0.515))
    summary_name_label: Rect = ((0.05, 0.11), (0.17, 0.19))
    # 资料页「名字」那一格：左边从名字开头起，只框白格，不框到上面的红色区域；
    # 右边按最长的 5 个字的名字（比如「索尔迦雷欧」）留了余量
    summary_name: Rect = ((0.23, 0.12), (0.421, 0.175))
    summary_sprite: Rect = ((0.60, 0.22), (0.97, 0.88))
    shiny: Rect = ((0.075, 0.53), (0.105, 0.58))
    yes_no: tuple[Rect, Rect] = (
        ((0.68, 0.645), (0.82, 0.705)),
        ((0.68, 0.705), (0.82, 0.765)),
    )
    # 背包客的蓝色道具面板，和面板上五个道具名字
    backpacker: Rect = ((0.75, 0.2), (0.95, 0.6))
    backpacker_items: tuple[Rect, ...] = (
        ((0.549, 0.11), (0.745, 0.16)),
        ((0.549, 0.19), (0.745, 0.24)),
        ((0.549, 0.27), (0.745, 0.32)),
        ((0.549, 0.35), (0.745, 0.40)),
        ((0.549, 0.43), (0.745, 0.48)),
    )
    # 岔路口的光标区域：{地图类型: {(出发层号, 出发列号): (光标区域, ...)}}
    # 镜头跟着玩家移动，同一个节点从不同的节点出发时在画面上的位置不一样，所以按出发节点分开记。
    # 每个出发节点只记它能走到的那几列，顺序和 next_columns(地图类型, 出发层号, 出发列号)
    # 返回的列一致（行尾注释写了是第几排的哪几列）；走不到的列光标永远不会过去，不记也不检测。
    # 起点是 (0, 0)。坐标都是真机上采样得到的。
    path_cursors: ClassVar[dict[str, PathCursors]] = {
        "2x3": PathCursors(
            {
                (0, 0): (  # 第 1 排第 0, 1 列
                    ((0.3464, 0.4185), (0.4036, 0.5167)),
                    ((0.6505, 0.4491), (0.7047, 0.5454)),
                ),
                (1, 0): (  # 第 2 排第 0, 1 列
                    ((0.1849, 0.3046), (0.2469, 0.4019)),
                    ((0.3729, 0.2731), (0.4359, 0.3694)),
                ),
                (1, 1): (  # 第 2 排第 1, 2, 3 列
                    ((0.4682, 0.2213), (0.5276, 0.3185)),
                    ((0.6432, 0.2519), (0.7057, 0.3481)),
                    ((0.8365, 0.4139), (0.8953, 0.512)),
                ),
                (2, 0): (  # 第 3 排第 0, 1, 2 列
                    ((0.2193, 0.3926), (0.2797, 0.4907)),
                    ((0.3807, 0.4), (0.4437, 0.4944)),
                    ((0.5719, 0.4741), (0.6255, 0.5694)),
                ),
                (2, 1): (  # 第 3 排第 0, 1, 2 列
                    ((0.2193, 0.3926), (0.2797, 0.4907)),
                    ((0.3797, 0.4083), (0.4432, 0.5037)),
                    ((0.5698, 0.4778), (0.6234, 0.5731)),
                ),
                (2, 2): (  # 第 3 排第 2, 3 列
                    ((0.6586, 0.375), (0.7211, 0.4694)),
                    ((0.8578, 0.2889), (0.9172, 0.3861)),
                ),
                (2, 3): (  # 第 3 排第 2, 3 列
                    ((0.6562, 0.3611), (0.7193, 0.4556)),
                    ((0.8568, 0.2954), (0.9167, 0.3926)),
                ),
            }
        ),
        "3x2": PathCursors(
            {
                (0, 0): (  # 第 1 排第 0, 1 列
                    ((0.3667, 0.3954), (0.4292, 0.4917)),
                    ((0.6458, 0.3806), (0.7021, 0.4778)),
                ),
                (1, 0): (  # 第 2 排第 0, 1, 2 列
                    ((0.1974, 0.3667), (0.2583, 0.4639)),
                    ((0.3635, 0.3907), (0.4276, 0.4843)),
                    ((0.5677, 0.3528), (0.625, 0.4509)),
                ),
                (1, 1): (  # 第 2 排第 2, 3 列
                    ((0.6526, 0.3454), (0.7156, 0.4407)),
                    ((0.8302, 0.4046), (0.8901, 0.5028)),
                ),
                (2, 0): (  # 第 3 排第 0, 1 列
                    ((0.2161, 0.4519), (0.276, 0.5491)),
                    ((0.3927, 0.4778), (0.4562, 0.5704)),
                ),
                (2, 1): (  # 第 3 排第 0, 1 列
                    ((0.2161, 0.4528), (0.276, 0.55)),
                    ((0.3927, 0.4843), (0.4557, 0.5778)),
                ),
                (2, 2): (  # 第 3 排第 0, 1 列
                    ((0.2161, 0.4519), (0.276, 0.5491)),
                    ((0.3932, 0.4685), (0.4562, 0.562)),
                ),
                (2, 3): (  # 第 3 排第 1, 2, 3 列
                    ((0.4781, 0.4648), (0.5312, 0.5611)),
                    ((0.6568, 0.3676), (0.7182, 0.4648)),
                    ((0.8359, 0.3991), (0.8974, 0.4963)),
                ),
            }
        ),
        "2x2": PathCursors(
            {
                (0, 0): (  # 第 1 排第 0, 1 列
                    ((0.3734, 0.3926), (0.4349, 0.4898)),
                    ((0.6651, 0.3731), (0.7193, 0.4694)),
                ),
                (1, 0): (  # 第 2 排第 0, 1 列
                    ((0.2104, 0.2843), (0.2714, 0.3824)),
                    ((0.3833, 0.3676), (0.4464, 0.463)),
                ),
                (1, 1): (  # 第 2 排第 2, 3 列
                    ((0.6625, 0.3269), (0.7255, 0.4231)),
                    ((0.8406, 0.4009), (0.901, 0.4981)),
                ),
                (2, 0): (  # 第 3 排第 0, 1 列
                    ((0.1792, 0.3898), (0.2417, 0.4861)),
                    ((0.3859, 0.3352), (0.4432, 0.4324)),
                ),
                (2, 1): (  # 第 3 排第 1, 2, 3 列
                    ((0.4807, 0.3898), (0.538, 0.487)),
                    ((0.6604, 0.4204), (0.724, 0.5139)),
                    ((0.8396, 0.3722), (0.8984, 0.4694)),
                ),
                (2, 2): (  # 第 3 排第 1, 2, 3 列
                    ((0.4755, 0.3741), (0.5328, 0.4713)),
                    ((0.6604, 0.412), (0.7234, 0.5046)),
                    ((0.8344, 0.388), (0.8938, 0.4861)),
                ),
                (2, 3): (  # 第 3 排第 1, 2, 3 列
                    ((0.4797, 0.3819), (0.5359, 0.4778)),
                    ((0.6609, 0.4208), (0.7242, 0.5125)),
                    ((0.8344, 0.3847), (0.893, 0.4819)),
                ),
            }
        ),
    }


class GameConfig(BaseConfig):
    """极巨大冒险的配置。"""

    # 要找的传说宝可梦，数据文件里的 name_id；None 是在研究员那里选「不指定」，首领从 seed 算（Lair.boss）
    boss: str | None = "kyogre"
    # 数据文件和图片资源
    data_dir = Path(str(files("control_switch.games.swsh") / "data"))
    # 运行状态快照放的目录，每台机器一个 YAML 文件：runs/state/game.机器名.yaml
    game_state_dir = BaseConfig.root / "runs" / "state"
    # 游戏的语言，对应数据文件里 names 的键
    language = "zh-Hans"
    # 游戏内存地址
    addresses = Addresses()
    # 画面上的坐标范围
    rects = Rects()
    # 闪光的战果截图，几个脚本、几台机器共用这一个目录
    shiny_dir = BaseConfig.root / "runs" / "shinys"
    # 路线图第 2 层四个标签里最高和最低的间距对应的地图类型，间距是占画面高度的比例。
    # 三种都是真机实测：换算到 1080 行的画面上，2x2 是 143 像素，2x3 是 180 像素，3x2 是 67 像素
    path_types: ClassVar[dict[float, str]] = {0.132: "2x2", 0.167: "2x3", 0.062: "3x2"}
    # 路线图第 2、3 层四个标签（图标左边缘）相邻两个的横向间距，占画面宽度的比例：{地图类型: {层号: (三个间距)}}。
    # 同一种地图类型里第 2、3 层的间距不一样，按它认一排标签是第几层、是哪种地图类型。
    # 7 份真机开场镜头样本量的（1280 行宽的画面上的像素 ÷ 1280），同一种类型同一层各个样本差不超过 3 像素
    path_row_gaps: ClassVar[dict[str, dict[int, tuple[float, float, float]]]] = {
        "2x2": {2: (0.2227, 0.2469, 0.2141), 3: (0.2625, 0.2227, 0.2164)},
        "2x3": {2: (0.2477, 0.2227, 0.2297), 3: (0.2109, 0.2426, 0.2379)},
        "3x2": {2: (0.2109, 0.2375, 0.2305), 3: (0.2258, 0.2258, 0.2234)},
    }
    # 量到的三个间距和标准值的平均差超过这个（占画面宽度的比例，约 25 像素）就不算一排路线图的标签
    path_row_gap_tolerance = 0.02
    # 读地图类型时，另外三列只在最左列标签往上 label_rise、往下 label_drop 的范围里找
    # （占画面高度的比例），超出画面的部分不找。
    # 实测另外三列相对最左列（720 行的画面上的像素）：3x2 是低 25、高 13、低 31，
    # 2x2 是低 63、低 37、低 92，2x3 是高 29、高 28、低 90。三种里最高 29、最低 92，
    # 上下各多留 15 像素：往上 44，往下 107
    label_rise = 0.061
    label_drop = 0.148
    # 属性图标匹配：白色范围、最低匹配度、同一层允许的最大高度差（占画面高度的比例）
    label_icon_lower: Hsv = (0, 0, 200)
    label_icon_upper: Hsv = (180, 50, 255)
    label_icon_score = 0.80
    row_max_spread = 0.2
    # 岔路口光标是白色，白色占比超过这个值才算选中
    cursor_white_lower: Hsv = (0, 0, 220)
    cursor_white_upper: Hsv = (180, 40, 255)
    cursor_white_ratio = 0.02
    # 背包客道具面板的蓝色范围和占比阈值
    backpacker_lower: Hsv = (80, 230, 230)
    backpacker_upper: Hsv = (120, 255, 255)
    backpacker_ratio = 240 / 255
    # 队伍栏血条的颜色范围和精灵图最低匹配度
    team_hp_lower: Hsv = (0, 50, 0)
    team_hp_upper: Hsv = (180, 255, 255)
    team_sprite_score = 0.75
    # 普通对手和首领用的球，是否抓首领
    base_ball = "究极球"
    legendary_ball = "究极球"
    catch_boss = True
    # 捕捉菜单黑底/白底的亮度范围和最低占比
    catch_black_lower: Hsv = (0, 0, 0)
    catch_black_upper: Hsv = (180, 10, 10)
    catch_white_lower: Hsv = (0, 0, 250)
    catch_white_upper: Hsv = (180, 10, 255)
    catch_ratio = 200 / 255
    # 资料页闪光框的高饱和像素占比范围
    shiny_lower: Hsv = (0, 100, 20)
    shiny_upper: Hsv = (180, 255, 255)
    shiny_min = 10
    shiny_max = 100
    # 资料页右边的宝可梦画出来了：区域里边缘像素的占比超过这个值
    summary_sprite_edge = 0.002
    # 带走列表左边的预览：粉色背景的范围，不是粉色的像素占比超过 result_preview_ratio 就是宝可梦画出来了
    result_preview_lower: Hsv = (140, 80, 0)
    result_preview_upper: Hsv = (180, 255, 255)
    result_preview_ratio = 0.02
    # 菜单光标「>」的白边和黑底范围，以及最低占比
    marker_white_lower: Hsv = (0, 0, 220)
    marker_white_upper: Hsv = (180, 40, 255)
    marker_dark_lower: Hsv = (0, 0, 0)
    marker_dark_upper: Hsv = (180, 255, 40)
    marker_white_ratio = 0.08
    marker_dark_ratio = 0.15
    # 选目标界面能选的卡片是不透明的白底或黑底，不能选的是半透明的灰底。
    # 半透明的卡片在亮的粉红背景上 V 有 244、S 有 20 左右，白色范围要比它严。
    # 按以前出错存下来的截图量：白色占比能选的最低 0.58，不能选的最高 0.08；黑色能选的最低 0.62，不能选的最高 0.08
    target_card_white_lower: Hsv = (0, 0, 240)
    target_card_white_upper: Hsv = (180, 12, 255)
    target_card_ratio = 0.3
    # 极巨化按钮上白色标志的范围和最低占比
    dynamax_lower: Hsv = (0, 0, 200)
    dynamax_upper: Hsv = (180, 50, 255)
    dynamax_ratio = 10 / 255
    # 一局开头第一次抽数是在还没抓到的神兽里挑一只：把这个存档能遇到的神兽按遭遇表的顺序排，去掉抓到的，
    # 抽到几就是第几只（从 0 数）。在研究员那里选「不指定」时打的就是它；指定了要打哪只也照样抽，只是不用。
    # 抽数的上限 = 还没抓到的只数 − 1，抽到比它大的游戏会重抽，多用掉随机数，后面的租借和遭遇就全变了。
    # 验证：还剩 25 只时 85 张图、抓了超梦后 36 张图、抓了卡璞・哞哞后 14 张图的租借全部对得上；
    # 11-19 选「不指定」打了两局，首领是艾姆利多（第 12 只）和卡璞・蝶蝶（第 22 只），都和算的一样。
    #
    # 剑、盾各自遇不到的神兽：另一个版本限定的 8 只，按 Title ID 取
    lair_version_exclusives: ClassVar[dict[str, tuple[str, ...]]] = {
        # 剑遇不到盾限定的
        "0100ABF008968000": (
            "lugia",
            "latias",
            "kyogre",
            "palkia",
            "thundurus-incarnate",
            "zekrom",
            "yveltal",
            "lunala",
        ),
        # 盾遇不到剑限定的
        "01008DB008C2C000": (
            "ho-oh",
            "latios",
            "groudon",
            "dialga",
            "tornadus-incarnate",
            "reshiram",
            "xerneas",
            "solgaleo",
        ),
    }
    # 这个存档遇不到的那 8 只：join 的 _read_legends 经 readers.read_legends 调 memory.other_version 时读游戏的 Title ID，从 lair_version_exclusives 取；
    # 这里写的只在读不出来时用（比如 scripts/find_lair_seed.py），按盾
    lair_other_version: tuple[str, ...] = lair_version_exclusives["01008DB008C2C000"]
    # 究极异兽 9 只和奈克洛兹玛：没解锁时遇不到，奈克洛兹玛是跟究极异兽一起解锁的
    lair_ultra_beasts: tuple[str, ...] = (
        "necrozma",
        "nihilego",
        "buzzwole",
        "pheromosa",
        "xurkitree",
        "kartana",
        "celesteela",
        "guzzlord",
        "blacephalon",
        "stakataka",
    )
    # 下面两项每局开头从存档读出来覆盖（join._read_legends），这里写的只在读不出来时用。
    # 究极异兽解锁了没有
    lair_ultra_beasts_unlocked = False
    # 已经抓到（带走）的神兽，按抓到的先后
    lair_caught: tuple[str, ...] = (
        "latias",
        "heatran",
        "thundurus-incarnate",
        "zekrom",
        "yveltal",
        "lunala",
    )
    # 存档里每只神兽「抓过没有」那个数据块的编号（PKHeX 的 SaveBlockAccessor8SWSH.KCaptured…）
    lair_caught_keys: ClassVar[dict[str, int]] = {
        "articuno": 0xF75E52CF,
        "zapdos": 0xF75E5635,
        "moltres": 0xF75E511C,
        "mewtwo": 0xF75E4DB6,
        "raikou": 0xF75E4C03,
        "entei": 0xF75E4A50,
        "suicune": 0xF75E4F69,
        "lugia": 0xF75E621A,
        "ho-oh": 0xF75E63CD,
        "latias": 0xF760948B,
        "latios": 0xF76092D8,
        "kyogre": 0xF760963E,
        "groudon": 0xF76097F1,
        "rayquaza": 0xF7609B57,
        "uxie": 0xF76099A4,
        "mesprit": 0xF7609D0A,
        "azelf": 0xF7609EBD,
        "dialga": 0xF76086F3,
        "palkia": 0xF7608540,
        "heatran": 0xF7582323,
        "giratina-altered": 0xF7582170,
        "cresselia": 0xF75824D6,
        "tornadus-incarnate": 0xF7582689,
        "thundurus-incarnate": 0xF758283C,
        "reshiram": 0xF7582BA2,
        "zekrom": 0xF7582D55,
        "landorus-incarnate": 0xF75829EF,
        "kyurem": 0xF7582F08,
        "xerneas": 0xF75830BB,
        "yveltal": 0xF75B3AF9,
        "zygarde-50": 0xF75B3946,
        "tapu-koko": 0xF75B3793,
        "tapu-lele": 0xF75B35E0,
        "tapu-bulu": 0xF75B41C5,
        "tapu-fini": 0xF75B4012,
        "solgaleo": 0xF75B3E5F,
        "lunala": 0xF75B3CAC,
        "nihilego": 0xF75B46DE,
        "buzzwole": 0xF769AAC6,
        "pheromosa": 0xF769AC79,
        "xurkitree": 0xF769A760,
        "celesteela": 0xF769B192,
        "kartana": 0xF769A913,
        "guzzlord": 0xF769B345,
        "necrozma": 0xF75B4891,
        "stakataka": 0xF769B85E,
        "blacephalon": 0xF769AFDF,
    }
    # 「极巨大冒险的究极异兽解锁了没有」那个数据块的编号（KUnlockedUBsInMaxLair）
    lair_ultra_beasts_key = 0xB99A1E28
    # 第一次抽数的上限。None 是按上面的名单算；分析以前的日志时可以直接填当时的值
    lair_first_draw_top: int | None = None
    # 按上面的上限算出的前 3 只租借和选宝可梦界面对不上时，开头最多多取几个随机数重算
    lair_extra_max = 3
    # 极巨化的轮换：一局的第 1 个回合轮到自己，极巨化持续 dynamax_turns 个回合（这一场打完也结束），
    # 这期间不计回合；结束后再过 dynamax_wait 个回合又轮到自己。日志里 176 局 1874 个回合，
    # 按这个规则算的和实际一致的占 96.6%
    dynamax_turns = 3
    dynamax_wait = 3
    # 自己极巨化之后血量是原来的几倍。日志里极巨化之后读到的最大血量 ÷ 这一场开头的最大血量，
    # 60 多个读数都是 1.90（比如 323/170、427/225）
    dynamax_hp = 1.9
    # 对手战斗里的最大血量是它不极巨化时的几倍（内存实测，见 docs/实测-对手的真实血量.md）：
    # 路上三关是 1.9 × 2 = 3.8，首领是 1.9 × 2.2 = 4.18。scripts/make_lair_damage.py 生成伤害表时用
    stage_hp = 3.8
    boss_hp = 4.18
    # 前三关一场打几个回合，按自己这个回合的伤害（一回合打掉对手血量的比例）分三档，见 plan.fight。
    # 伤害表 11-20 按实测血量重新生成后，用日志重新统计（docs/打分算法探索脚本/版本12-按实测血量重定门槛.py）：
    # 不低于 stage_sure_damage 的算这个回合打完：日志里 143 场，131 场是 1 回合（92%）；同样的对局只算一份是 94%。
    # 不低于 stage_likely_damage 的算一回合半：0.6 到 1.0 之间同样的对局只算一份，1 回合打完的约一半；
    # 0.5 到 0.6 之间只有两成多。旧表（对手血量按 2 倍、个体值 15）时是 2.0 和 1.3
    stage_sure_damage = 1.0
    stage_likely_damage = 0.6
    # 再低的：每回合对手掉的血 = stage_own_rate × 自己这回合的伤害
    # + stage_team_rate × 三个队友普通招式的平均伤害合计 + stage_base_rate，掉完为止，最多 stage_max_turns 个回合。
    # 日志里 1313 场打赢的前三关重新拟合，三档合起来预测的整数回合数和实际完全一样的占 64%。
    # 旧表时是 0.4、0.6、0.1（534 场，63%）
    stage_own_rate = 1.0
    stage_team_rate = 1.4
    stage_base_rate = 0.05
    stage_max_turns = 10
    # 伤害不到 stage_likely_damage、上面的式子却说第 1 个回合对手的血就掉完的，算这么多个回合。
    # 日志里 107 场，1 回合 47 场、2 回合 58 场、3 回合 2 场，平均 1.58（旧表时 12 场，平均 1.75）
    stage_weak_turns = 1.58
    # 首领战四只的进攻合计（自己第 1 回合的 + 三个队友普通招式的）不低于这个值，算能一回合打死，首领分不看挨打。
    # 新表：日志里赢的首领战，合计不低于 1.0 的 20 局里 13 局 1 回合（65%）；0.9 以上只有 31%。
    # 旧表时是 2.3（9004205710319247536 那张图合计 2.35，18 局里 12 局首领战 1 回合）
    boss_kill_attack = 1.0
    # 首领战打几个回合 = 1 ÷（boss_turn_rate × 四只的进攻合计），最少 1 个回合，最多 boss_max_turns 个。
    # 新表：日志里赢的 293 局（超梦、哞哞、龙卷云、蝶蝶等）拟合出来是 0.678（相关 0.63）。
    # 旧表时是 0.36（超梦、哞哞赢的 144 局拟合 0.35，相关 0.86）
    # 合计里自己的进攻取前 boss_turns 个回合的平均
    boss_turn_rate = 0.68
    boss_turns = 3
    boss_max_turns = 10
    # 不能一回合打死时，首领分 = 1 ÷ 回合数 ÷（1 + 预计倒下几只 ÷ boss_hurt_scale）** boss_hurt_exponent。
    # 预计倒下几只 = 四只各自倒下的机会相加（plan.faint_chance）。一只的机会 = x ** n ÷（x ** n + boss_faint_half ** n），
    # x 是回合数 × 这只的挨打，n 是 boss_faint_power：x 到 boss_faint_half 时是一半，再低很快到 0，再高很快到 1。
    # 日志里 198 场首领战，用开打前就知道的数预测倒下次数，这个式子和「回合数 × 挨打合计」合起来一样准
    # （相关 0.51 和 0.50）：超梦 125 场一样（都是 0.39），哞哞 73 场差一些（0.47 和 0.64）。
    # 这四个数是按超梦基准图（seed 3076008315599927110）选对路线、哞哞几张图的先后、
    # 日志里的输赢和用时一起定的，日志本身分不出哪组更好；两个指数要是整数
    boss_faint_half = 0.8
    boss_faint_power = 4
    boss_hurt_scale = 3.0
    boss_hurt_exponent = 3
    # 总分里第 1、2、3 关的权重，首领是 1 减三关合计。越早的关权重越高：首发打得慢拖整局，
    # 后面的关可以靠抓到的换上来。三关合计 0.6 和首领 0.4 是上游的 3:2
    stage_weights = (0.3, 0.2, 0.1)
    # 抓到之后自己不换时，新抓到的那只没有队友换的概率，其余平均分给三个队友。日志里实测约 15%
    no_swap_probability = 1 / 8
    # 开不开 keep path：True 时一局没刷到闪光、打赢并且倒下次数和用时在下面的范围内，就重启游戏保留这张图。
    # 重启要付极矿石，矿石不够时不要开
    keep_path = True
    # 没锁定的图：打赢、倒下不超过 lock_max_faints 次、用时不超过 lock_max_minutes 分钟，就锁定这张图（keep path）
    lock_max_faints = 1
    lock_max_minutes = 10.0
    # 锁定的图：打满 lock_window_rounds 局之前，输 lock_early_fails 局就解锁；
    # 打满之后看锁定以来的总胜率，低于 lock_min_win_rate 就解锁
    lock_window_rounds = 10
    # 极矿石的道具编号；极矿石不多于 lock_min_ore 个时取消锁定（锁定的图每局重启游戏，要付极矿石）
    dynite_ore_item = 1604
    # 各种精灵球的道具编号
    ball_items: ClassVar[dict[str, int]] = {
        "大师球": 1,
        "高级球": 2,
        "超级球": 3,
        "精灵球": 4,
        "狩猎球": 5,
        "捕网球": 6,
        "潜水球": 7,
        "巢穴球": 8,
        "重复球": 9,
        "计时球": 10,
        "豪华球": 11,
        "纪念球": 12,
        "黑暗球": 13,
        "治愈球": 14,
        "先机球": 15,
        "贵重球": 16,
        "速度球": 492,
        "等级球": 493,
        "诱饵球": 494,
        "沉重球": 495,
        "甜蜜球": 496,
        "友友球": 497,
        "月亮球": 498,
        "竞赛球": 499,
        "梦境球": 576,
        "究极球": 851,
    }
    lock_min_ore = 10
    lock_early_fails = 2
    lock_min_win_rate = 0.9
