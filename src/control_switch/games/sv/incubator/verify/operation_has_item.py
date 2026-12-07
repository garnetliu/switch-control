from control_switch.verify import ImageChecker


def operation_has_item(image: ImageChecker) -> bool:
    """盒子里按 A 出来的操作菜单是不是带着持有物的那种：带着持有物时多一行「收回持有物」，一共 7 行。

    看第 6 行（从 0 数）那一条：7 行的菜单这里是「取消」的白底，白色占比 0.21；
    6 行的菜单到不了这里，是盒子的格子，占比不到 0.01。超过 0.1 就算。
    """
    return (
        image.color_ratio(
            ((0.20, 0.54), (0.95, 0.57)), (0, 0, 225), (180, 25, 255), label="操作菜单行数"
        )
        > 0.1
    )
