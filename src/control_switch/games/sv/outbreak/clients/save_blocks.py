"""SaveBlocks：内存里的朱紫存档块，找块、解密读、加密写。"""

from typing import TypeVar

from control_switch.clients import Memory, Pkhex, SaveBlockNotFoundError, SaveBlockWriteError

from .block import Block

# 块里的数据读出来是什么
T = TypeVar("T")


class SaveBlocks:
    """读写内存里的存档块。

    游戏运行时整个存档在内存里，按块存放，每块有一个 key，内容用 key 加密，加解密交给 PKHeX 服务。
    找块和读写的做法照 Eppin/Sysbot.NET 的 SearchSaveKey、ReadEncryptedBlock 和
    PokeViewer.NET 的 WriteEncryptedBlockUint。
    存档块只在存档、读档时和游戏里的状态同步：要读现在的状态先存档。
    重启游戏后块的地址会变，要重新 locate。
    """

    # 块表开头第 8 个字节起是项的起始地址和结束地址，各 8 字节
    TABLE_BOUNDS_OFFSET = 8
    ADDRESS_SIZE = 8
    # 块表里每一项的长度；项的开头 4 字节是 key，第 8 个字节起是数据的地址（8 字节）
    ENTRY_SIZE = 48
    ENTRY_KEY_SIZE = 4
    ENTRY_DATA_OFFSET = 8

    def __init__(self, memory: Memory, pkhex: Pkhex, table: int):
        """table 是块表的地址，用 locate 找。"""
        self._memory = memory
        self._pkhex = pkhex
        self._table = table
        # 找到过的块：{key: 数据的地址}
        self._addresses: dict[int, int] = {}

    @classmethod
    def locate(cls, memory: Memory, pkhex: Pkhex, pointer: tuple[int, ...]) -> "SaveBlocks":
        """按块表的指针链找到块表。读出来是 0（存档还没读进内存时）抛 SaveBlockNotFoundError。"""
        table = memory.pointer_all(list(pointer))
        if not table:
            raise SaveBlockNotFoundError("存档块表的指针链读出来是 0")
        return cls(memory, pkhex, table)

    def read(self, block: Block[T]) -> T:
        """读一个块。块表里没有它抛 SaveBlockNotFoundError。"""
        return block.decode(self._read_plain(block)[block.HEADER_SIZE :])

    def write(self, block: Block[T], value: T) -> None:
        """把一个块改成 value，头照原样写回去。写完读回来核对，不一样抛 SaveBlockWriteError。"""
        header = self._read_plain(block)[: block.HEADER_SIZE]
        data = block.encode(value)
        self._memory.poke_absolute(
            self._address(block.key), self._pkhex.crypt_block(block.key, header + data)
        )
        written = self._read_plain(block)[block.HEADER_SIZE :]
        if written != data:
            raise SaveBlockWriteError(
                f"块 {block.key:#010x} 写成 {value}，读回来是 {block.decode(written)}"
            )

    def _read_plain(self, block: Block[T]) -> bytes:
        """读块的头和数据，解密。"""
        raw = self._memory.peek_absolute(self._address(block.key), block.size)
        return self._pkhex.crypt_block(block.key, raw)

    def _address(self, key: int) -> int:
        """块表按 key 从小到大排，二分找到 key 这一项，返回它的数据的地址。"""
        if key in self._addresses:
            return self._addresses[key]
        bounds = self._memory.peek_absolute(
            self._table + self.TABLE_BOUNDS_OFFSET, 2 * self.ADDRESS_SIZE
        )
        start = int.from_bytes(bounds[: self.ADDRESS_SIZE], "little")
        end = int.from_bytes(bounds[self.ADDRESS_SIZE :], "little")
        while start < end:
            middle = start + ((end - start) // self.ENTRY_SIZE // 2) * self.ENTRY_SIZE
            found = int.from_bytes(
                self._memory.peek_absolute(middle, self.ENTRY_KEY_SIZE), "little"
            )
            if found == key:
                data = self._memory.peek_absolute(
                    middle + self.ENTRY_DATA_OFFSET, self.ADDRESS_SIZE
                )
                self._addresses[key] = int.from_bytes(data, "little")
                return self._addresses[key]
            if found > key:
                end = middle
            else:
                start = middle + self.ENTRY_SIZE
        raise SaveBlockNotFoundError(f"存档块表里找不到 {key:#010x}")
