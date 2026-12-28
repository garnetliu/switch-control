"""选初始宝可梦的画面：不管轮到谁、读 seed 算这一局、轮到这台机器选、选上了。"""

from .starter_menu import StarterMenu
from .starter_seed import StarterSeed

__all__ = ["StarterMenu", "StarterSeed"]
