"""朱紫存档块的 key。值来自 PKHeX.Core 的 SaveBlockAccessor9SV。"""

from dataclasses import dataclass

# 身边已经生成的宝可梦，存档时写入。一共 OVERWORLD_SLOTS 格，每格 OVERWORLD_SLOT_SIZE 字节，开头是 PK9
OVERWORLD = 0x173304D8
OVERWORLD_SLOTS = 20
OVERWORLD_SLOT_SIZE = 0x1D4

# 玩家：读档时人站的坐标（3 个 float），现在在哪张地图（1 字节：0 帕底亚、1 北上乡、2 蓝莓学园）
PLAYER_POSITION = 0x708D1511
PLAYER_FIELD = 0xF17EB014
FIELDS = ("帕底亚", "北上乡", "蓝莓学园")

# 大量出现：每张地图正在发生几个（1 字节）
OUTBREAK_ACTIVE = {
    "帕底亚": 0x6C375C8A,
    "北上乡": 0xBD7C2A04,
    "蓝莓学园": 0x19A98811,
}


@dataclass(frozen=True)
class OutbreakKeys:
    """一个大量出现的各个块的 key。"""

    # 种类（4 字节，游戏内部的编号）、形态（1 字节）、发现了没有（布尔）
    species: int
    form: int
    found: int
    # 击败数和总数（各 4 字节）、中心的坐标（3 个 float）
    knockouts: int
    total: int
    center: int


# 每张地图里每一个大量出现的块，按它在这张地图上的顺序
OUTBREAK_KEYS: dict[str, tuple[OutbreakKeys, ...]] = {
    "帕底亚": (
        OutbreakKeys(
            species=0x76A2F996,
            form=0x29B4615D,
            found=0x7E203623,
            knockouts=0x4B16FBC2,
            total=0xB7DC495A,
            center=0x2ED42F4D,
        ),
        OutbreakKeys(
            species=0x76A0BCF3,
            form=0x29B84368,
            found=0x7E22DF86,
            knockouts=0x4B14BF1F,
            total=0xB7DA0CB7,
            center=0x2ED5F198,
        ),
        OutbreakKeys(
            species=0x76A97E38,
            form=0x29AF8223,
            found=0x7E25155D,
            knockouts=0x4B1CA6E4,
            total=0xB7E1F47C,
            center=0x2ECE09D3,
        ),
        OutbreakKeys(
            species=0x76A6E26D,
            form=0x29B22B86,
            found=0x7E28F768,
            knockouts=0x4B1A77D9,
            total=0xB7DFC571,
            center=0x2ED04676,
        ),
        OutbreakKeys(
            species=0x76986F3A,
            form=0x29A9D701,
            found=0x7E13F8C7,
            knockouts=0x4B23391E,
            total=0xB7E886B6,
            center=0x2EC78531,
        ),
        OutbreakKeys(
            species=0x76947F97,
            form=0x29AB994C,
            found=0x7E16A22A,
            knockouts=0x4B208FBB,
            total=0xB7E49713,
            center=0x2ECB673C,
        ),
        OutbreakKeys(
            species=0x769D40DC,
            form=0x29A344C7,
            found=0x7E1A8B01,
            knockouts=0x4B28E440,
            total=0xB7EE31D8,
            center=0x2EC1CC77,
        ),
        OutbreakKeys(
            species=0x769B11D1,
            form=0x29A5EE2A,
            found=0x7E1C4D4C,
            knockouts=0x4B256EF5,
            total=0xB7EABC8D,
            center=0x2EC5BC1A,
        ),
    ),
    "北上乡": (
        OutbreakKeys(
            species=0x37E55F64,
            form=0x69A930AB,
            found=0x7B688081,
            knockouts=0xB29D7978,
            total=0x9E16873C,
            center=0x411A0C07,
        ),
        OutbreakKeys(
            species=0x37E33059,
            form=0x69AD204E,
            found=0x7B6A42CC,
            knockouts=0xB29ADDAD,
            total=0x9E12A531,
            center=0x411CB56A,
        ),
        OutbreakKeys(
            species=0x37DFB442,
            form=0x69AEE965,
            found=0x7B61EE47,
            knockouts=0xB298A7D6,
            total=0x9E10DC1A,
            center=0x411EEB41,
        ),
        OutbreakKeys(
            species=0x37DD779F,
            form=0x69B2CB70,
            found=0x7B6497AA,
            knockouts=0xB294B833,
            total=0x9E0CEC77,
            center=0x4122608C,
        ),
    ),
    "蓝莓学园": (
        OutbreakKeys(
            species=0xB8E99C8D,
            form=0xEFA6983A,
            found=0x32074910,
            knockouts=0x4EF9BC25,
            total=0x4385E0AD,
            center=0xCE463C0C,
        ),
        OutbreakKeys(
            species=0xB8ED11D8,
            form=0xEFA2A897,
            found=0x32051A05,
            knockouts=0x4EFBEB30,
            total=0x43887C78,
            center=0xCE42C6C1,
        ),
        OutbreakKeys(
            species=0xB8E37713,
            form=0xEFAB69DC,
            found=0x3202776E,
            knockouts=0x4EF4036B,
            total=0x437FBB33,
            center=0xCE4090EA,
        ),
        OutbreakKeys(
            species=0xB8E766B6,
            form=0xEFA93AD1,
            found=0x31FE87CB,
            knockouts=0x4EF6400E,
            total=0x4383AAD6,
            center=0xCE3DE787,
        ),
        OutbreakKeys(
            species=0xB8DEA571,
            form=0xEFB12296,
            found=0x31FCBEB4,
            knockouts=0x4EED7EC9,
            total=0x437A1011,
            center=0xCE513328,
        ),
    ),
}
