"""朱紫的存档块：在内存里找到块、解密读出来、加密写回去。

游戏运行时整个存档在内存里，按块存放，每块有一个 key，内容用 key 加密。
找块和读写的做法照 Eppin/Sysbot.NET 的 SearchSaveKey、ReadEncryptedBlock 和
PokeViewer.NET 的 WriteEncryptedBlockUint；加解密和解析宝可梦交给 PKHeX 服务。
key 的值来自 PKHeX.Core 的 SaveBlockAccessor9SV。
"""

import struct
from typing import Any

from control_switch.device import Memory
from control_switch.pkhex import Pkhex

# 身边已经生成的宝可梦，存档时写入。一共 OVERWORLD_SLOTS 格，每格 OVERWORLD_SLOT_SIZE 字节，开头是 PK9
OVERWORLD = 0x173304D8
OVERWORLD_SLOTS = 20
OVERWORLD_SLOT_SIZE = 0x1D4

# 玩家：读档时人站的坐标（3 个 float），现在在哪张地图（1 字节：0 帕底亚、1 北上乡、2 蓝莓学园）
PLAYER_POSITION = 0x708D1511
PLAYER_FIELD = 0xF17EB014
FIELDS = ("帕底亚", "北上乡", "蓝莓学园")

# 大量出现：每张地图正在发生几个（1 字节），以及每一个的各个块。key 来自 PKHeX.Core 的 SaveBlockAccessor9SV
OUTBREAK_ACTIVE = {
    "帕底亚": 0x6C375C8A,
    "北上乡": 0xBD7C2A04,
    "蓝莓学园": 0x19A98811,
}
# 每一个大量出现的块：种类（4 字节，游戏内部的编号）、形态（1 字节）、发现了没有（布尔）、
# 击败数和总数（各 4 字节）、中心的坐标（3 个 float）
OUTBREAK_KEYS: dict[str, tuple[dict[str, int], ...]] = {
    "帕底亚": (
        {
            "species": 0x76A2F996,
            "form": 0x29B4615D,
            "found": 0x7E203623,
            "knockouts": 0x4B16FBC2,
            "total": 0xB7DC495A,
            "center": 0x2ED42F4D,
        },
        {
            "species": 0x76A0BCF3,
            "form": 0x29B84368,
            "found": 0x7E22DF86,
            "knockouts": 0x4B14BF1F,
            "total": 0xB7DA0CB7,
            "center": 0x2ED5F198,
        },
        {
            "species": 0x76A97E38,
            "form": 0x29AF8223,
            "found": 0x7E25155D,
            "knockouts": 0x4B1CA6E4,
            "total": 0xB7E1F47C,
            "center": 0x2ECE09D3,
        },
        {
            "species": 0x76A6E26D,
            "form": 0x29B22B86,
            "found": 0x7E28F768,
            "knockouts": 0x4B1A77D9,
            "total": 0xB7DFC571,
            "center": 0x2ED04676,
        },
        {
            "species": 0x76986F3A,
            "form": 0x29A9D701,
            "found": 0x7E13F8C7,
            "knockouts": 0x4B23391E,
            "total": 0xB7E886B6,
            "center": 0x2EC78531,
        },
        {
            "species": 0x76947F97,
            "form": 0x29AB994C,
            "found": 0x7E16A22A,
            "knockouts": 0x4B208FBB,
            "total": 0xB7E49713,
            "center": 0x2ECB673C,
        },
        {
            "species": 0x769D40DC,
            "form": 0x29A344C7,
            "found": 0x7E1A8B01,
            "knockouts": 0x4B28E440,
            "total": 0xB7EE31D8,
            "center": 0x2EC1CC77,
        },
        {
            "species": 0x769B11D1,
            "form": 0x29A5EE2A,
            "found": 0x7E1C4D4C,
            "knockouts": 0x4B256EF5,
            "total": 0xB7EABC8D,
            "center": 0x2EC5BC1A,
        },
    ),
    "北上乡": (
        {
            "species": 0x37E55F64,
            "form": 0x69A930AB,
            "found": 0x7B688081,
            "knockouts": 0xB29D7978,
            "total": 0x9E16873C,
            "center": 0x411A0C07,
        },
        {
            "species": 0x37E33059,
            "form": 0x69AD204E,
            "found": 0x7B6A42CC,
            "knockouts": 0xB29ADDAD,
            "total": 0x9E12A531,
            "center": 0x411CB56A,
        },
        {
            "species": 0x37DFB442,
            "form": 0x69AEE965,
            "found": 0x7B61EE47,
            "knockouts": 0xB298A7D6,
            "total": 0x9E10DC1A,
            "center": 0x411EEB41,
        },
        {
            "species": 0x37DD779F,
            "form": 0x69B2CB70,
            "found": 0x7B6497AA,
            "knockouts": 0xB294B833,
            "total": 0x9E0CEC77,
            "center": 0x4122608C,
        },
    ),
    "蓝莓学园": (
        {
            "species": 0xB8E99C8D,
            "form": 0xEFA6983A,
            "found": 0x32074910,
            "knockouts": 0x4EF9BC25,
            "total": 0x4385E0AD,
            "center": 0xCE463C0C,
        },
        {
            "species": 0xB8ED11D8,
            "form": 0xEFA2A897,
            "found": 0x32051A05,
            "knockouts": 0x4EFBEB30,
            "total": 0x43887C78,
            "center": 0xCE42C6C1,
        },
        {
            "species": 0xB8E37713,
            "form": 0xEFAB69DC,
            "found": 0x3202776E,
            "knockouts": 0x4EF4036B,
            "total": 0x437FBB33,
            "center": 0xCE4090EA,
        },
        {
            "species": 0xB8E766B6,
            "form": 0xEFA93AD1,
            "found": 0x31FE87CB,
            "knockouts": 0x4EF6400E,
            "total": 0x4383AAD6,
            "center": 0xCE3DE787,
        },
        {
            "species": 0xB8DEA571,
            "form": 0xEFB12296,
            "found": 0x31FCBEB4,
            "knockouts": 0x4EED7EC9,
            "total": 0x437A1011,
            "center": 0xCE513328,
        },
    ),
}

# 块表里每一项的长度；项的开头 4 字节是 key，偏移 8 的地方是数据的地址
_ENTRY_SIZE = 48
# 每块数据开头有 1 字节的类型；整块宝可梦数据在类型后面还有 4 字节的长度
_TYPE_SIZE = 1
_OBJECT_HEADER_SIZE = 5
# 数组块在类型后面是 4 字节的个数和 1 字节的元素类型
_ARRAY_HEADER_SIZE = 6

# 加密和解密是同一个操作：和 SCXorShift32（种子是 key）产生的字节逐个异或
_CRYPT = """
byte[] Crypt(uint key, byte[] data)
{
    var rng = new SCXorShift32(key);
    for (var i = 0; i < data.Length; i++)
        data[i] = (byte)(data[i] ^ rng.Next());
    return data;
}
"""
_CRYPT_SCRIPT = (
    _CRYPT
    + """
return Convert.ToHexString(Crypt(
    Input.GetProperty("key").GetUInt32(),
    Convert.FromHexString(Input.GetProperty("data").GetString()!)));
"""
)
_OVERWORLD_SCRIPT = (
    _CRYPT
    + """
var block = Crypt(
    Input.GetProperty("key").GetUInt32(),
    Convert.FromHexString(Input.GetProperty("data").GetString()!));
var header = Input.GetProperty("header").GetInt32();
var slot = Input.GetProperty("slot").GetInt32();
var strings = GameInfo.GetStrings("zh-Hans");
var pokemon = Enumerable.Range(0, (block.Length - header) / slot)
    .Select(i => new { pk = new PK9(block[(header + i * slot)..(header + i * slot + 0x158)]), at = header + i * slot + 0x158 })
    .Where(e => e.pk.Species != 0)
    .Select(e => new { e.pk, x = BitConverter.ToSingle(block, e.at), y = BitConverter.ToSingle(block, e.at + 4), z = BitConverter.ToSingle(block, e.at + 8) })
    .Select(e => new
    {
        species = e.pk.Species,
        name = strings.specieslist[e.pk.Species],
        form = e.pk.Form,
        shiny = e.pk.IsShiny,
        nature = strings.natures[(int)e.pk.Nature],
        position = new[] { e.x, e.y, e.z },
        ivs = new[] { e.pk.IV_HP, e.pk.IV_ATK, e.pk.IV_DEF, e.pk.IV_SPA, e.pk.IV_SPD, e.pk.IV_SPE },
    })
    .ToArray();
return new { size = BitConverter.ToInt32(block, 1), pokemon };
"""
)


_SPECIES_ID_SCRIPT = """
var id = Array.IndexOf(GameInfo.GetStrings("zh-Hans").specieslist, Input.GetProperty("name").GetString());
return id <= 0 ? null : (int?)SpeciesConverter.GetInternal9((ushort)id);
"""
_SPECIES_NAME_SCRIPT = """
var national = SpeciesConverter.GetNational9((ushort)Input.GetProperty("id").GetInt32());
return GameInfo.GetStrings("zh-Hans").specieslist[national];
"""


# 队伍里一只宝可梦的数据有多长（加密的 PK9 加上队伍里才有的能力值）
PARTY_SIZE = 0x158
# 一次最多往内存里写多少字节：USB 上一次写 0x898 字节出过错，1 KB 以内没问题
_POKE_SIZE = 0x100

_PARTY_BALL_SCRIPT = """
var pk = new PK9(Convert.FromHexString(Input.GetProperty("data").GetString()!));
var strings = GameInfo.GetStrings("zh-Hans");
if (pk.Species == 0) return null;
var ball = Array.IndexOf(strings.balllist, Input.GetProperty("ball").GetString());
if (ball <= 0) return new { name = "", ball = "", data = "" };
var before = strings.balllist[pk.Ball];
pk.Ball = (byte)ball;
pk.RefreshChecksum();
var buffer = new byte[pk.Data.Length];
pk.WriteEncryptedDataParty(buffer);
return new { name = strings.specieslist[pk.Species], ball = before, data = Convert.ToHexString(buffer) };
"""
_PARTY_NAME_SCRIPT = """
var pk = new PK9(Convert.FromHexString(Input.GetProperty("data").GetString()!));
return pk.Species == 0 ? null : GameInfo.GetStrings("zh-Hans").specieslist[pk.Species];
"""


class SaveBlocks:
    """读写内存里的存档块。"""

    def __init__(self, memory: Memory, pkhex: Pkhex, pointer: tuple[int, ...]):
        self._memory = memory
        self._pkhex = pkhex
        self._pointer = pointer
        self._table = 0
        # 找到过的块：{key: 数据的地址}
        self._addresses: dict[int, int] = {}

    def locate(self) -> None:
        """按指针链找到块表。游戏重启之后地址会变，要重新找一次。"""
        self._table = self._memory.pointer_all(list(self._pointer))
        self._addresses.clear()

    def _address(self, key: int) -> int:
        """块表按 key 从小到大排，二分找到 key 这一项，返回它的数据的地址。"""
        if key in self._addresses:
            return self._addresses[key]
        if not self._table:
            self.locate()
        bounds = self._memory.peek_absolute(self._table + 8, 16)
        start = int.from_bytes(bounds[:8], "little")
        end = int.from_bytes(bounds[8:], "little")
        while start < end:
            middle = start + ((end - start) // _ENTRY_SIZE // 2) * _ENTRY_SIZE
            found = int.from_bytes(self._memory.peek_absolute(middle, 4), "little")
            if found == key:
                address = int.from_bytes(self._memory.peek_absolute(middle + 8, 8), "little")
                self._addresses[key] = address
                return address
            if found > key:
                end = middle
            else:
                start = middle + _ENTRY_SIZE
        raise RuntimeError(f"存档块表里找不到 {key:#010x}，指针链可能和游戏版本对不上")

    def _crypt(self, key: int, data: bytes) -> bytes:
        return bytes.fromhex(self._pkhex.execute(_CRYPT_SCRIPT, {"key": key, "data": data.hex()}))

    def _read_value(self, key: int, size: int) -> int:
        """读一个数值块：1 字节类型后面跟着 size 字节的小端数。"""
        raw = self._memory.peek_absolute(self._address(key), _TYPE_SIZE + size)
        return int.from_bytes(self._crypt(key, raw)[_TYPE_SIZE:], "little")

    def read_byte(self, key: int) -> int:
        return self._read_value(key, 1)

    def read_int(self, key: int) -> int:
        return self._read_value(key, 4)

    def write_int(self, key: int, value: int) -> None:
        """把一个 4 字节的数值块改成 value。类型那 1 字节照原样写回去。"""
        address = self._address(key)
        plain = self._crypt(key, self._memory.peek_absolute(address, _TYPE_SIZE + 4))
        changed = plain[:_TYPE_SIZE] + value.to_bytes(4, "little")
        self._memory.poke_absolute(address, self._crypt(key, changed))

    def write_byte(self, key: int, value: int) -> None:
        """把一个 1 字节的数值块改成 value。类型那 1 字节照原样写回去。"""
        address = self._address(key)
        plain = self._crypt(key, self._memory.peek_absolute(address, _TYPE_SIZE + 1))
        self._memory.poke_absolute(address, self._crypt(key, plain[:_TYPE_SIZE] + bytes([value])))

    def read_bool(self, key: int) -> bool:
        """读一个布尔块：只有 1 字节的类型，1 是假、2 是真。"""
        return self._crypt(key, self._memory.peek_absolute(self._address(key), _TYPE_SIZE))[0] == 2

    def read_floats(self, key: int, count: int) -> tuple[float, ...]:
        """读一个 float 数组块：1 字节类型、4 字节个数、1 字节元素类型，后面是 count 个 float。"""
        size = _ARRAY_HEADER_SIZE + 4 * count
        plain = self._crypt(key, self._memory.peek_absolute(self._address(key), size))
        return struct.unpack(f"<{count}f", plain[_ARRAY_HEADER_SIZE:])

    def write_floats(self, key: int, values: tuple[float, ...]) -> None:
        """把一个 float 数组块的内容改成 values，个数要和原来的一样。数组的头照原样写回去。"""
        address = self._address(key)
        size = _ARRAY_HEADER_SIZE + 4 * len(values)
        plain = self._crypt(key, self._memory.peek_absolute(address, size))
        changed = plain[:_ARRAY_HEADER_SIZE] + struct.pack(f"<{len(values)}f", *values)
        self._memory.poke_absolute(address, self._crypt(key, changed))

    def read_raw(self, key: int, size: int) -> bytes:
        """读一个块开头的 size 个字节，不解密。用来看这个块变了没有。"""
        return self._memory.peek_absolute(self._address(key), size)

    def species_id(self, name: str) -> int:
        """简体中文的种类名换成存档里用的游戏内部编号（第九世代的和全国图鉴编号不一样）。没有这个名字抛 ValueError。"""
        result = self._pkhex.execute(_SPECIES_ID_SCRIPT, {"name": name})
        if result is None:
            raise ValueError(f"没有叫「{name}」的宝可梦")
        return result

    def species_name(self, internal: int) -> str:
        """游戏内部的种类编号换成简体中文名。"""
        return self._pkhex.execute(_SPECIES_NAME_SCRIPT, {"id": internal})

    def read_position(self, pointer: tuple[int, ...]) -> tuple[float, float, float]:
        """按 pointer 这条指针链读人现在的坐标 x、y、z。只能在野外读：别的画面这条链可能指到读不了的地址。"""
        address = self._memory.pointer_all(list(pointer))
        x, y, z = struct.unpack("<3f", self._memory.peek_absolute(address, 12))
        return x, y, z

    def party_name(self, pointer: tuple[int, ...]) -> str | None:
        """pointer 这条指针链指着的那只队伍里的宝可梦的种类名，这一格是空的返回 None。"""
        address = self._memory.pointer_all(list(pointer))
        raw = self._memory.peek_absolute(address, PARTY_SIZE)
        return self._pkhex.execute(_PARTY_NAME_SCRIPT, {"data": raw.hex()})

    def set_party_ball(self, pointer: tuple[int, ...], ball: str) -> tuple[str, str] | None:
        """把 pointer 这条指针链指着的那只队伍里的宝可梦的球改成 ball（简体中文名）。

        返回（种类名，原来的球）；这一格是空的返回 None；没有叫 ball 的球抛 ValueError。
        """
        address = self._memory.pointer_all(list(pointer))
        raw = self._memory.peek_absolute(address, PARTY_SIZE)
        result = self._pkhex.execute(_PARTY_BALL_SCRIPT, {"data": raw.hex(), "ball": ball})
        if result is None:
            return None
        if not result["data"]:
            raise ValueError(f"没有叫「{ball}」的球")
        changed = bytes.fromhex(result["data"])
        for offset in range(0, len(changed), _POKE_SIZE):
            self._memory.poke_absolute(address + offset, changed[offset : offset + _POKE_SIZE])
        if self._memory.peek_absolute(address, PARTY_SIZE) != changed:
            raise RuntimeError("改球之后读回来和写进去的不一样")
        return result["name"], result["ball"]

    def read_overworld(self) -> list[dict[str, Any]]:
        """读身边已经生成的宝可梦，空的格子不算。要先存档，游戏存档时才把它们写进这个块。

        每只是 {species, name, form, shiny, nature, position, ivs}，name 和 nature 是简体中文，
        position 是存档时它所在的 x、y、z。
        """
        size = OVERWORLD_SLOTS * OVERWORLD_SLOT_SIZE
        raw = self._memory.peek_absolute(self._address(OVERWORLD), _OBJECT_HEADER_SIZE + size)
        result = self._pkhex.execute(
            _OVERWORLD_SCRIPT,
            {
                "key": OVERWORLD,
                "data": raw.hex(),
                "header": _OBJECT_HEADER_SIZE,
                "slot": OVERWORLD_SLOT_SIZE,
            },
        )
        if result["size"] != size:
            raise RuntimeError(
                f"身边宝可梦的数据块长度是 {result['size']}，应该是 {size}，"
                "指针链可能和游戏版本对不上"
            )
        return result["pokemon"]
