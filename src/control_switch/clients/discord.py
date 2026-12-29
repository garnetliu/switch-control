"""Discord：往 Discord 频道发消息。"""

import json
import time
import urllib.request
import uuid
from collections.abc import Sequence


class Discord:
    """用频道的 Webhook 发文字消息，可以带图。发不出去重试，都失败抛 RuntimeError。没有 Webhook 地址时不发。"""

    # 发不出去时每次重试前等几秒
    RETRY_DELAYS = (5, 15, 30)
    # 一次请求最多等几秒
    REQUEST_TIMEOUT = 10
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
        """把 message 和图发出去，发不出去重试，都失败抛 RuntimeError。没有 Webhook 地址时不发。"""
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
        for delay in self.RETRY_DELAYS:
            try:
                self._post(request)
                return
            except OSError:
                time.sleep(delay)
        try:
            self._post(request)
        except OSError as error:
            raise RuntimeError(f"Discord 消息发不出去：{error}") from error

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
        """发一次请求，发不出去抛 OSError。"""
        with urllib.request.urlopen(request, timeout=self.REQUEST_TIMEOUT):
            pass
