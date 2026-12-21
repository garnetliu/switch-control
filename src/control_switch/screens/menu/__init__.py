"""只能上下移箭头的菜单：不管选中哪一项都是这个菜单。"""

from .menu import Menu
from .menu_cursor_moved import MenuCursorMoved

__all__ = ["Menu", "MenuCursorMoved"]
