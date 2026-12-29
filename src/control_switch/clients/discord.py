"""Discord：往 Discord 频道发消息。"""

import json
import logging
import time
import urllib.request
import uuid
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from http.client import HTTPException


class Discord:
    """用频道的 Webhook 发文字消息，可以带图。没有 Webhook 地址时不发。

    调 send、send_sections 不等发完，马上返回。消息在一条后台线程里按调用的先后一条发完再发下一条，
    发不出去重试，每次失败都写日志，不抛错。程序退出前会把还没发完的发完。
    """

    # 发不出去时每次重试前等几秒，越等越久；重试 9 次，加上第一次一共发 10 次
    RETRY_DELAYS = (5, 15, 30, 45, 60, 75, 90, 105, 120)
    # 一次请求最多等几秒
    REQUEST_TIMEOUT = 120
    # Discord 一条消息最多 2000 个字
    MAX_LENGTH = 2000
    # Discord 一条消息最多带 10 个附件
    MAX_IMAGES = 10
    _EVERYONE = "@everyone"
    # 消息组件：消息要带的标志（IS_COMPONENTS_V2）、文字块和图片组的类型编号
    _COMPONENTS_FLAG = 1 << 15
    _TEXT = 10
    _GALLERY = 12

    def __init__(self, webhook_url: str | None):
        self._url = webhook_url
        # 只有一条线程，先调的先发
        self._sender = ThreadPoolExecutor(max_workers=1, thread_name_prefix="discord")

    def send(self, text: str, *, everyone: bool = False, images: Sequence[bytes] = ()) -> None:
        """发一条消息；everyone 为真时前面加 @everyone，频道里每个人都会收到提醒。超长的截掉。

        images：每张图的 JPEG 字节，作为附件跟消息一起发。
        """
        if everyone:
            text = f"{self._EVERYONE} {text}"
        self._send({"content": text[: self.MAX_LENGTH]}, images)

    def send_sections(
        self, sections: Sequence[tuple[str, Sequence[bytes]]], *, everyone: bool = False
    ) -> None:
        """发一条分成几段的消息，每一段是（一行字，它下面并排的几张图的 JPEG 字节）；everyone 为真时最前面加 @everyone。

        用 Discord 的消息组件：文字块、图片组一个接一个往下排，普通消息的字只能全在图上面。
        一条消息最多带 MAX_IMAGES 张图，放不下的段接着发下一条，@everyone 只加在第一条。
        """
        components: list[dict[str, object]] = []
        images: list[bytes] = []
        if everyone:
            components.append({"type": self._TEXT, "content": self._EVERYONE})
        for text, pictures in sections:
            if images and len(images) + len(pictures) > self.MAX_IMAGES:
                self._send_components(components, images)
                components, images = [], []
            names = [f"image{len(images) + index}.jpg" for index in range(len(pictures))]
            components.append({"type": self._TEXT, "content": text})
            if names:
                items = [{"media": {"url": f"attachment://{name}"}} for name in names]
                components.append({"type": self._GALLERY, "items": items})
            images += pictures
        if components:
            self._send_components(components, images)

    def _send_components(
        self, components: list[dict[str, object]], images: Sequence[bytes]
    ) -> None:
        """发一条用消息组件排的消息。要带上 _COMPONENTS_FLAG，地址后面加 with_components，不然组件会被丢掉。"""
        payload = {"flags": self._COMPONENTS_FLAG, "components": components}
        self._send(payload, images, query="?with_components=true")

    def _send(self, message: dict[str, object], images: Sequence[bytes], query: str = "") -> None:
        """把 message 和图交给后台线程发。没有 Webhook 地址时不发。"""
        if self._url is None:
            return
        payload = json.dumps(message).encode()
        if images:
            body, content_type = self._multipart(payload, images)
        else:
            body, content_type = payload, "application/json"
        request = urllib.request.Request(
            self._url + query,
            data=body,
            headers={"Content-Type": content_type, "User-Agent": "control-switch"},
            method="POST",
        )
        # 带上调用的线程的上下文，发不出去的日志才写进那台机器的文件
        self._sender.submit(copy_context().run, self._post_with_retry, request)

    def _post_with_retry(self, request: urllib.request.Request) -> None:
        """在后台线程里发一次请求，发不出去重试，每次失败都写日志。"""
        count = len(self.RETRY_DELAYS) + 1
        # 最后一次失败之后不用再等
        for attempt, delay in enumerate((*self.RETRY_DELAYS, 0), start=1):
            try:
                self._post(request)
                return
            except (OSError, HTTPException) as error:
                logging.warning(f"Discord 消息第 {attempt} 次没发出去（最多发 {count} 次）：{error}")
            time.sleep(delay)
        logging.error(f"Discord 消息发了 {count} 次都没发出去，不发了")

    @staticmethod
    def _multipart(payload: bytes, images: Sequence[bytes]) -> tuple[bytes, str]:
        """消息带图时的请求体：payload_json 是消息，files[0]、files[1]…… 是图。返回（请求体，Content-Type）。"""
        boundary = uuid.uuid4().hex
        parts = [
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="payload_json"\r\n',
            b"Content-Type: application/json\r\n\r\n",
            payload,
        ]
        for index, image in enumerate(images):
            name = f'name="files[{index}]"; filename="image{index}.jpg"'
            parts += [
                f"\r\n--{boundary}\r\n".encode(),
                f"Content-Disposition: form-data; {name}\r\n".encode(),
                b"Content-Type: image/jpeg\r\n\r\n",
                image,
            ]
        parts.append(f"\r\n--{boundary}--\r\n".encode())
        return b"".join(parts), f"multipart/form-data; boundary={boundary}"

    def _post(self, request: urllib.request.Request) -> None:
        """发一次请求，发不出去抛 OSError，回应不完整抛 HTTPException。"""
        with urllib.request.urlopen(request, timeout=self.REQUEST_TIMEOUT):
            pass
