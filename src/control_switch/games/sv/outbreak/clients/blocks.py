"""大量出现刷闪用到的存档块。key 来自 PKHeX.Core 的 SaveBlockAccessor9SV。"""

from ..types import Region
from .block import BoolBlock, ByteBlock, OverworldBlock, PlayTimeBlock, PositionBlock, UInt32Block

# 游戏时间
PLAY_TIME = PlayTimeBlock(0xEDAFF794)

# 身边已经生成的宝可梦
OVERWORLD = OverworldBlock(0x173304D8)

# 地图上的目的地标记的坐标。标记显示着的时候进了游戏写，标记马上挪过去，存档了才留得住（实测）
DESTINATION = PositionBlock(0xA9CBDEAD)

# 地图上有没有目的地标记。到了目的地标记消失，这里变成假，坐标还留着；进了游戏写成真，地图上马上出现标记（实测）
DESTINATION_SHOWN = BoolBlock(0x04DF3289)

# 大量出现：每张地图正在发生几个
OUTBREAK_ACTIVE: dict[Region, ByteBlock] = {
    Region.PALDEA: ByteBlock(0x6C375C8A),
    Region.KITAKAMI: ByteBlock(0xBD7C2A04),
    Region.BLUEBERRY: ByteBlock(0x19A98811),
}

# 每张地图里每一个大量出现的击败数，按它在这张地图上的顺序
OUTBREAK_KNOCKOUTS: dict[Region, tuple[UInt32Block, ...]] = {
    Region.PALDEA: (
        UInt32Block(0x4B16FBC2),
        UInt32Block(0x4B14BF1F),
        UInt32Block(0x4B1CA6E4),
        UInt32Block(0x4B1A77D9),
        UInt32Block(0x4B23391E),
        UInt32Block(0x4B208FBB),
        UInt32Block(0x4B28E440),
        UInt32Block(0x4B256EF5),
    ),
    Region.KITAKAMI: (
        UInt32Block(0xB29D7978),
        UInt32Block(0xB29ADDAD),
        UInt32Block(0xB298A7D6),
        UInt32Block(0xB294B833),
    ),
    Region.BLUEBERRY: (
        UInt32Block(0x4EF9BC25),
        UInt32Block(0x4EFBEB30),
        UInt32Block(0x4EF4036B),
        UInt32Block(0x4EF6400E),
        UInt32Block(0x4EED7EC9),
    ),
}
