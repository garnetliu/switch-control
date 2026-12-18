"""OutbreakConfig：大量出现刷闪的配置。"""

from control_switch.config import BaseConfig


class OutbreakConfig(BaseConfig):
    """大量出现刷闪的固定值。做哪个三明治写在这次运行的 main.toml 里。"""

    # 朱、紫的 Title ID
    title_ids = ("0100A3D008C5C000", "01008F6008C5E000")
    # 存档块表的指针链，照 Eppin/Sysbot.NET（朱紫 4.0.0）的 PokeDataOffsetsSV
    block_pointer = (0x47350D8, 0xD8, 0x0, 0x0, 0x30, 0x0)
    # 人现在站的坐标（实时的，不用存档）的指针链，照 shinyhuntet/Sysbot.NET 的 CollisionPointer
    player_pointer = (0x4734F78, 0x70, 0x48, 0x0, 0x08, 0x80)

    # ---- 改存档 ----
    # 击败数达到 knockout_enough 就不改；不够的改成 knockout_count。
    # 大量出现一共 100～120 只（攻略的说法，没在存档里核对过），改成 64 之后还剩不少
    knockout_enough = 60
    knockout_count = 64
    # 重启游戏后等存档读进内存最多几秒
    save_load_timeout = 60.0

    # ---- 三明治 ----
    # 三明治的效果 30 分钟，吃了多少秒（游戏时间）之后重新做
    sandwich_seconds = 28 * 60
