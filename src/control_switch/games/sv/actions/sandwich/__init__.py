"""做三明治（朱紫孵蛋和大量出现刷闪共用）：在野餐的桌子前打开食谱列表、选食谱或者进自由模式选材料，
把材料放到面包上，吃掉。照 PokemonAutomation 的 eat_egg_sandwich_at_picnic、run_sandwich_maker。

这一组操作分在几个文件里：table（桌子前）、recipes（食谱列表）、free_mode（自由模式选材料）、
hand（画面上的手）、maker（放材料、吃）、view（看画面）。外面都从这里引用。
"""

from .free_mode import make_free_sandwich, pick_item, selected_item
from .hand import (
    expand_box,
    find_hand,
    hand_box,
    hand_in_image,
    hand_template,
    is_plate_label_yellow,
    move_hand,
    recover_hand,
)
from .maker import finish_eating, run_sandwich_maker
from .recipes import (
    is_pick_arrow,
    read_recipe_number,
    recipe_numbers,
    recipe_rect,
    select_recipe,
    selected_recipe_cell,
    start_sandwich,
    wait_selected_recipe_cell,
)
from .table import (
    clear_mons_in_front,
    enter_recipe_list,
    has_a_hint,
    is_table_menu_arrow,
    sandwich_state,
)
from .view import FULL_SCREEN, watch

__all__ = [
    "FULL_SCREEN",
    "clear_mons_in_front",
    "enter_recipe_list",
    "expand_box",
    "find_hand",
    "finish_eating",
    "hand_box",
    "hand_in_image",
    "hand_template",
    "has_a_hint",
    "is_pick_arrow",
    "is_plate_label_yellow",
    "is_table_menu_arrow",
    "make_free_sandwich",
    "move_hand",
    "pick_item",
    "read_recipe_number",
    "recipe_numbers",
    "recipe_rect",
    "recover_hand",
    "run_sandwich_maker",
    "sandwich_state",
    "select_recipe",
    "selected_item",
    "selected_recipe_cell",
    "start_sandwich",
    "wait_selected_recipe_cell",
    "watch",
]
