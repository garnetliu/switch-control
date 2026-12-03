"""朱紫的存档块：在内存里找到块、解密读出来、加密写回去。

游戏运行时整个存档在内存里，按块存放，每块有一个 key，内容用 key 加密。
找块和读写的做法照 Eppin/Sysbot.NET 的 SearchSaveKey、ReadEncryptedBlock 和
PokeViewer.NET 的 WriteEncryptedBlockUint；加解密和解析宝可梦交给 PKHeX 服务。
key 在 keys.py。
"""

import struct

from control_switch.clients import Pkhex
from control_switch.device import Memory

from .keys import OVERWORLD, OVERWORLD_SLOT_SIZE, OVERWORLD_SLOTS
from .pokemon_memory import POKEMON_SIZE
from .types import Pokemon

# 块表里每一项的长度；项的开头 4 字节是 key，偏移 8 的地方是数据的地址
_ENTRY_SIZE = 48
# 每块数据开头有 1 字节的类型；整块宝可梦数据在类型后面还有 4 字节的长度
_TYPE_SIZE = 1
_OBJECT_HEADER_SIZE = 5
# 数组块在类型后面是 4 字节的个数和 1 字节的元素类型
_ARRAY_HEADER_SIZE = 6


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
        return self._pkhex.crypt_block(key, data)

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
        """把一个 float 数组块的内容改成 values，个数要和原来的一样。数组的头照原样写回去。

        写完读回来核对（float 只有 32 位，和 values 凑成 32 位的比），不一样抛 RuntimeError。
        """
        address = self._address(key)
        size = _ARRAY_HEADER_SIZE + 4 * len(values)
        plain = self._crypt(key, self._memory.peek_absolute(address, size))
        packed = struct.pack(f"<{len(values)}f", *values)
        self._memory.poke_absolute(address, self._crypt(key, plain[:_ARRAY_HEADER_SIZE] + packed))
        written = self.read_floats(key, len(values))
        if written != struct.unpack(f"<{len(values)}f", packed):
            raise RuntimeError(f"块 {key:#010x} 写成 {values}，读回来是 {written}")

    def read_raw(self, key: int, size: int) -> bytes:
        """读一个块开头的 size 个字节，不解密。用来看这个块变了没有。"""
        return self._memory.peek_absolute(self._address(key), size)

    def species_id(self, name: str) -> int:
        """简体中文的种类名换成存档里用的游戏内部编号（第九世代的和全国图鉴编号不一样）。没有这个名字抛 ValueError。"""
        species = self._pkhex.sv_species(name=name)
        if species is None:
            raise ValueError(f"没有叫「{name}」的宝可梦")
        return species.internal

    def species_name(self, internal: int) -> str:
        """游戏内部的种类编号换成简体中文名。没有这个编号抛 ValueError。"""
        species = self._pkhex.sv_species(internal=internal)
        if species is None:
            raise ValueError(f"没有编号是 {internal} 的宝可梦")
        return species.name

    def read_overworld(self) -> list[Pokemon]:
        """读身边已经生成的宝可梦，空的格子不算。要先存档，游戏存档时才把它们写进这个块。

        块头里的长度对不上抛 RuntimeError。
        """
        size = OVERWORLD_SLOTS * OVERWORLD_SLOT_SIZE
        raw = self._memory.peek_absolute(self._address(OVERWORLD), _OBJECT_HEADER_SIZE + size)
        plain = self._crypt(OVERWORLD, raw)
        length = int.from_bytes(plain[_TYPE_SIZE:_OBJECT_HEADER_SIZE], "little")
        if length != size:
            raise RuntimeError(
                f"身边宝可梦的数据块长度是 {length}，应该是 {size}，指针链可能和游戏版本对不上"
            )
        slots = [
            plain[start : start + OVERWORLD_SLOT_SIZE]
            for start in range(_OBJECT_HEADER_SIZE, len(plain), OVERWORLD_SLOT_SIZE)
        ]
        records = self._pkhex.parse("pk9", [slot[:POKEMON_SIZE] for slot in slots])
        return [
            Pokemon.from_record(record, struct.unpack_from("<3f", slot, POKEMON_SIZE))
            for slot, record in zip(slots, records, strict=True)
            if record.species != 0
        ]
