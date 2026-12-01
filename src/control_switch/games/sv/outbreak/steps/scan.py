"""scan：打开主菜单存档，马上读身边的宝可梦；没有闪光就开收一次野餐刷新再读，有就推送并结束。"""

import logging
import time

from control_switch.flow import capture
from control_switch.games.sv.actions import (
    close_picnic,
    exit_to_overworld,
    main_menu_open,
    open_picnic,
)

from ..actions import close_save_dialog, save_in_menu
from ..session import OutbreakSession


def scan(sw: OutbreakSession) -> str:
    """打开主菜单存档，存档块一更新就读身边的宝可梦。

    有要找的闪光：马上截图推送，然后去抓（capture）；配置里关了自动抓就退回野外结束。
    这时已经存过档，那只闪光在存档里，没抓到重启游戏它还在。
    没有：停在主菜单上直接开野餐再收起，身边的宝可梦重新生成，再来一轮；三明治快过期了先去重新做。
    """
    config = sw.config
    # 新的一轮从这里开始，上一轮没出错，截图丢掉
    sw.frames.clear()
    main_menu_open(sw)
    save_in_menu(sw)
    pokemon = sw.blocks.read_overworld()
    sw.rounds += 1
    logging.info(
        f"第 {sw.rounds} 轮，身边 {len(pokemon)} 只："
        + "、".join(("闪光" if p["shiny"] else "") + p["name"] for p in pokemon)
    )
    targets = config.targets
    found = [p for p in pokemon if p["shiny"] and (not targets or p["name"] in targets)]
    if found:
        lines = [
            f"闪光{p['name']}（形态 {p['form']}，{p['nature']}，"
            f"个体 {'/'.join(map(str, p['ivs']))}）"
            for p in found
        ]
        logging.info("找到了：" + "；".join(lines))
        config.shiny_dir.mkdir(parents=True, exist_ok=True)
        path = config.shiny_dir / f"shiny-{time.strftime('%Y%m%d-%H%M%S')}-sv-outbreak.jpg"
        capture(sw, "闪光").save(str(path))
        sw.notifier.send_everyone("大量出现刷到闪光，已经存档\n" + "\n".join(lines), [path])
        if config.capture:
            # capture 会重启游戏，不用先退回野外
            sw.target = found[0]
            return "capture"
        close_save_dialog(sw)
        exit_to_overworld(sw)
        return "done"
    close_save_dialog(sw)
    if config.sandwich_power and (
        sw.sandwich_at is None or time.monotonic() - sw.sandwich_at >= config.sandwich_seconds
    ):
        # 做三明治要从野外开始，做的时候开收了野餐，身边的宝可梦也跟着刷新
        exit_to_overworld(sw)
        return "sandwich"
    open_picnic(sw)
    close_picnic(sw)
    time.sleep(config.spawn_wait)
    return "scan"
