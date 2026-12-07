from control_switch.verify import ImageChecker


def box_tab(image: ImageChecker) -> int | None:
    """盒子画面左上角选中的是哪个模式：0「整理」、1「持有物」、2「对战队伍」，认不出返回 None。

    选中的那个下面有一条黄线，三条线一样长，横向隔 0.122；黄色在线的那一条里占比超过 0.15 就算。
    """
    for index in range(3):
        left = 0.049 + 0.122 * index
        line = ((left, 0.052), (left + 0.117, 0.072))
        if image.color_ratio(line, (20, 150, 180), (35, 255, 255), label="盒子模式") > 0.15:
            return index
    return None
