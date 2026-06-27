import json
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HOST = "127.0.0.1"
PORT = 17391

display_value = "READY"
value_lock = threading.Lock()

# 循环播放以下台词
taici = [
    "送生迎死，自然之理。阴阳有道，乾坤万变",
    "一吸一呼，一到十数。数到最后，统统作数~",
    "晒太阳，长太阳。月亮出来，长月亮~",
    "回家换衣服，还要洗衣服……真麻烦！",
    "有你在身边，这条路似乎变得更有意思了。"
]


def set_value(value):
    """更新 AIGO 屏幕要显示的字符串。

    后续扩展自己的逻辑时，只需要在 input_value.py 或自己的脚本里调用：

        set_value("你想显示的内容")

    AIGO 会通过 http://127.0.0.1:17391/value?key=AIGO 读取这个值。
    """
    global display_value
    with value_lock:
        display_value = "" if value is None else str(value)
    return display_value


def get_value():
    with value_lock:
        return display_value


class Handler(BaseHTTPRequestHandler):
    server_version = "AigoCustomDisplay/1.0"

    def log_message(self, fmt, *args):
        pass

    def send_text(self, status, text):
        body = str(text).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.end_headers()

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(url.query)

        if url.path == "/value":
            # key 固定使用 AIGO。这里不做多 key 区分，传不传 key 都返回同一个值。
            self.send_text(200, get_value())
            return

        if url.path == "/set":
            value = params.get("value", [""])[0]
            self.send_json(200, {"ok": True, "value": set_value(value)})
            return

        if url.path == "/":
            self.send_text(
                200,
                "AIGO 自定义显示接口\n"
                "读取：GET /value?key=AIGO\n"
                "写入：GET /set?value=HELLO\n",
            )
            return

        self.send_text(404, "未找到接口")

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        if url.path != "/set":
            self.send_text(404, "未找到接口")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8-sig")
            payload = json.loads(raw or "{}")
            self.send_json(200, {"ok": True, "value": set_value(payload.get("value", ""))})
        except Exception as exc:
            self.send_json(400, {"ok": False, "错误": str(exc)})


def input_loop():
    print("循环播放台词...")
    while True:
        for cur in taici:
            set_value(cur)
            time.sleep(3)


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    print("AIGO 自定义显示接口已启动")
    print("读取地址：http://%s:%s/value?key=AIGO" % (HOST, PORT))
    print("HTTP 写入：http://%s:%s/set?value=HELLO" % (HOST, PORT))
    print("停止服务：关闭窗口或按 Ctrl+C")
    try:
        input_loop()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
