from control_switch.verify import ImageChecker


def panel_species(image: ImageChecker) -> str:
    """面板第二行的种类名（「No.212 百变怪」里的「百变怪」）。种类名的位置是固定的，有没有前面的图鉴编号都一样，只框名字。

    第一行是名字，外国来的宝可梦名字是外文（英文的百变怪叫 Ditto），种类名一直是游戏的语言。
    """
    return image.read_text(((0.735, 0.08), (0.86, 0.125)), label="种类名")
