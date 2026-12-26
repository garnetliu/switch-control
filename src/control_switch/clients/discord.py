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

    def __init__(self, webhook_url: str | None):
        self._url = webhook_url

    def send(self, text: str, *, everyone: bool = False, images: Sequence[bytes] = ()) -> None:
        """发一条消息；everyone 为真时前面加 @everyone，频道里每个人都会收到提醒。超长的截掉。

        images：每张图的 JPEG 字节，作为附件跟消息一起发。
        """
        if self._url is None:
            return
        if everyone:
            text = f"@everyone {text}"
        payload = json.dumps({"content": text[: self.MAX_LENGTH]}).encode()
        if images:
            body, content_type = self._multipart(payload, images)
        else:
            body, content_type = payload, "application/json"
        request = urllib.request.Request(
            self._url,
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
