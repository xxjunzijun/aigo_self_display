import json
import os
import shlex
import subprocess
import sys
import threading
import time

from http.server import ThreadingHTTPServer

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "remote_monitor_config.json")
INPUT_VALUE_DIR = os.path.join(PROJECT_ROOT, "input_value")
if INPUT_VALUE_DIR not in sys.path:
    sys.path.insert(0, INPUT_VALUE_DIR)

from input_value import HOST, PORT, Handler, set_value


# =========================
# 默认配置。实际配置优先读取 remote_monitor_config.json。
# =========================

SSH_HOST = ""
SSH_PORT = 22
SSH_USER = ""

# 推荐使用 SSH key 或 ssh-agent。密码方式需要安装 paramiko：
#   pip install paramiko
SSH_PASSWORD = ""
SSH_KEY_FILE = ""

# Linux 磁盘挂载点，常见是 "/"。
DISK_PATH = "/"

# 刷新间隔，单位秒。
REFRESH_SECONDS = 5

# 两组数据显示切换间隔，单位秒。
PAGE_SWITCH_SECONDS = 10

# 第一组：CPU、内存、磁盘。可用字段：
# status, cpu, mem, disk, disk_free_gb, disk_total_gb, temp
STATUS_TEMPLATE = "{status} C{cpu:.0f}% M{mem:.0f}% D{disk:.0f}%"

# 第二组：下载速度、上传速度、CPU 温度。可用字段：
# status, down, up, temp, cpu, mem, disk
NET_TEMP_TEMPLATE = "上传{down} 下载{up} 温度{temp:.0f}°C"


def apply_env_config():
    """读取配置文件，并允许启动脚本传入的环境变量覆盖。"""
    global SSH_HOST, SSH_PORT, SSH_USER, SSH_PASSWORD, SSH_KEY_FILE, DISK_PATH
    global REFRESH_SECONDS, PAGE_SWITCH_SECONDS, STATUS_TEMPLATE, NET_TEMP_TEMPLATE

    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
            config = json.load(f)
        SSH_HOST = str(config.get("ssh_host", SSH_HOST)).strip()
        SSH_PORT = int(config.get("ssh_port", SSH_PORT))
        SSH_USER = str(config.get("ssh_user", SSH_USER)).strip()
        SSH_PASSWORD = str(config.get("ssh_password", SSH_PASSWORD))
        SSH_KEY_FILE = str(config.get("ssh_key_file", SSH_KEY_FILE)).strip()
        DISK_PATH = str(config.get("disk_path", DISK_PATH)).strip() or "/"
        REFRESH_SECONDS = int(config.get("refresh_seconds", REFRESH_SECONDS))
        PAGE_SWITCH_SECONDS = int(config.get("page_switch_seconds", PAGE_SWITCH_SECONDS))
        STATUS_TEMPLATE = str(config.get("status_template", STATUS_TEMPLATE))
        NET_TEMP_TEMPLATE = str(config.get("net_temp_template", NET_TEMP_TEMPLATE))

    SSH_HOST = os.environ.get("AIGO_SSH_HOST", SSH_HOST).strip()
    SSH_USER = os.environ.get("AIGO_SSH_USER", SSH_USER).strip()
    SSH_PASSWORD = os.environ.get("AIGO_SSH_PASSWORD", SSH_PASSWORD)
    SSH_KEY_FILE = os.environ.get("AIGO_SSH_KEY_FILE", SSH_KEY_FILE).strip()
    DISK_PATH = os.environ.get("AIGO_DISK_PATH", DISK_PATH).strip() or "/"

    port = os.environ.get("AIGO_SSH_PORT")
    if port:
        SSH_PORT = int(port)

    refresh = os.environ.get("AIGO_REFRESH_SECONDS")
    if refresh:
        REFRESH_SECONDS = int(refresh)

    page_switch = os.environ.get("AIGO_PAGE_SWITCH_SECONDS")
    if page_switch:
        PAGE_SWITCH_SECONDS = int(page_switch)


REMOTE_SCRIPT = r"""
python3 - <<'PY'
import json
import os
import time

disk_path = os.environ.get("AIGO_DISK_PATH", "/")

def read_cpu():
    with open("/proc/stat", "r", encoding="utf-8") as f:
        parts = f.readline().split()[1:]
    values = [int(x) for x in parts]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    total = sum(values)
    return idle, total

idle1, total1 = read_cpu()
time.sleep(0.3)
idle2, total2 = read_cpu()
idle_delta = idle2 - idle1
total_delta = total2 - total1
cpu = 0.0 if total_delta <= 0 else (1.0 - idle_delta / total_delta) * 100.0

mem_total = 0
mem_available = 0
with open("/proc/meminfo", "r", encoding="utf-8") as f:
    for line in f:
        if line.startswith("MemTotal:"):
            mem_total = int(line.split()[1])
        elif line.startswith("MemAvailable:"):
            mem_available = int(line.split()[1])

mem = 0.0 if mem_total <= 0 else (1.0 - mem_available / mem_total) * 100.0

stat = os.statvfs(disk_path)
disk_total = stat.f_blocks * stat.f_frsize
disk_free = stat.f_bavail * stat.f_frsize
disk_used = disk_total - disk_free
disk = 0.0 if disk_total <= 0 else disk_used / disk_total * 100.0

rx_bytes = 0
tx_bytes = 0
with open("/proc/net/dev", "r", encoding="utf-8") as f:
    for line in f:
        if ":" not in line:
            continue
        iface, rest = line.split(":", 1)
        iface = iface.strip()
        if iface == "lo":
            continue
        fields = rest.split()
        if len(fields) >= 16:
            rx_bytes += int(fields[0])
            tx_bytes += int(fields[8])

temp = 0.0
temp_paths = [
    "/sys/class/thermal/thermal_zone0/temp",
    "/sys/class/hwmon/hwmon0/temp1_input",
]
for path in temp_paths:
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if raw:
            value = float(raw)
            temp = value / 1000.0 if value > 1000 else value
            break
    except Exception:
        pass

print(json.dumps({
    "cpu": cpu,
    "mem": mem,
    "disk": disk,
    "disk_free_gb": disk_free / 1024 / 1024 / 1024,
    "disk_total_gb": disk_total / 1024 / 1024 / 1024,
    "rx_bytes": rx_bytes,
    "tx_bytes": tx_bytes,
    "temp": temp
}, ensure_ascii=False))
PY
"""


def start_aigo_api():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print("AIGO 接口已启动：http://%s:%s/value?key=AIGO" % (HOST, PORT))
    return server


def ssh_command_with_paramiko(command):
    import paramiko

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    connect_args = {
        "hostname": SSH_HOST,
        "port": SSH_PORT,
        "username": SSH_USER,
        "timeout": 8,
    }
    if SSH_PASSWORD:
        connect_args["password"] = SSH_PASSWORD
    if SSH_KEY_FILE:
        connect_args["key_filename"] = SSH_KEY_FILE

    client.connect(**connect_args)
    try:
        stdin, stdout, stderr = client.exec_command(
            "AIGO_DISK_PATH=%s %s" % (shlex.quote(DISK_PATH), command),
            timeout=12,
        )
        out = stdout.read().decode("utf-8", errors="replace")
        err = stderr.read().decode("utf-8", errors="replace")
        code = stdout.channel.recv_exit_status()
        if code != 0:
            raise RuntimeError(err.strip() or "远端命令执行失败，退出码 %s" % code)
        return out
    finally:
        client.close()


def ssh_command_with_cli(command):
    target = "%s@%s" % (SSH_USER, SSH_HOST)
    remote_command = "AIGO_DISK_PATH=%s %s" % (shlex.quote(DISK_PATH), command)
    args = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=8",
        "-p",
        str(SSH_PORT),
    ]
    if SSH_KEY_FILE:
        args.extend(["-i", SSH_KEY_FILE])
    args.extend([target, remote_command])

    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip() or "ssh 命令执行失败")
    return result.stdout


def fetch_remote_status():
    if SSH_PASSWORD or SSH_KEY_FILE:
        try:
            return json.loads(ssh_command_with_paramiko(REMOTE_SCRIPT).strip())
        except ModuleNotFoundError:
            if SSH_PASSWORD:
                raise RuntimeError("密码登录需要先安装 paramiko：pip install paramiko")
            return json.loads(ssh_command_with_cli(REMOTE_SCRIPT).strip())

    return json.loads(ssh_command_with_cli(REMOTE_SCRIPT).strip())


def build_display_text(data):
    values = {
        "status": "树莓派online",
        "cpu": float(data.get("cpu", 0)),
        "mem": float(data.get("mem", 0)),
        "disk": float(data.get("disk", 0)),
        "disk_free_gb": float(data.get("disk_free_gb", 0)),
        "disk_total_gb": float(data.get("disk_total_gb", 0)),
        "temp": float(data.get("temp", 0)),
    }
    return STATUS_TEMPLATE.format(**values)


def format_speed(bytes_per_second):
    value = max(0.0, float(bytes_per_second))
    units = ["B/s", "K/s", "M/s", "G/s"]
    index = 0
    while value >= 1024 and index < len(units) - 1:
        value /= 1024
        index += 1
    if index == 0:
        return "%d%s" % (round(value), units[index])
    if value >= 100:
        return "%.0f%s" % (value, units[index])
    if value >= 10:
        return "%.1f%s" % (value, units[index])
    return "%.2f%s" % (value, units[index])


def build_net_temp_text(data, previous_data, elapsed_seconds):
    elapsed = max(0.001, float(elapsed_seconds))
    rx = float(data.get("rx_bytes", 0))
    tx = float(data.get("tx_bytes", 0))

    if previous_data:
        down_bps = max(0.0, (rx - float(previous_data.get("rx_bytes", rx))) / elapsed)
        up_bps = max(0.0, (tx - float(previous_data.get("tx_bytes", tx))) / elapsed)
    else:
        down_bps = 0.0
        up_bps = 0.0

    values = {
        "status": "树莓派online",
        "down": format_speed(down_bps),
        "up": format_speed(up_bps),
        "temp": float(data.get("temp", 0)),
        "cpu": float(data.get("cpu", 0)),
        "mem": float(data.get("mem", 0)),
        "disk": float(data.get("disk", 0)),
    }
    return NET_TEMP_TEMPLATE.format(**values)


def monitor_loop():
    print("开始监控远端服务器：%s@%s:%s" % (SSH_USER, SSH_HOST, SSH_PORT))
    print("磁盘路径：%s" % DISK_PATH)
    print("刷新间隔：%s 秒" % REFRESH_SECONDS)
    print("页面切换间隔：%s 秒" % PAGE_SWITCH_SECONDS)

    previous_data = None
    previous_time = None
    page_started_at = time.monotonic()
    page_index = 0

    while True:
        try:
            now = time.monotonic()
            data = fetch_remote_status()
            if now - page_started_at >= PAGE_SWITCH_SECONDS:
                page_index = 1 - page_index
                page_started_at = now

            elapsed = REFRESH_SECONDS if previous_time is None else now - previous_time
            if page_index == 0:
                text = build_display_text(data)
            else:
                text = build_net_temp_text(data, previous_data, elapsed)

            set_value(text)
            print("已更新：%s" % text)
            previous_data = data
            previous_time = now
        except Exception as exc:
            set_value("OFFLINE")
            print("获取失败：%s" % exc)

        time.sleep(REFRESH_SECONDS)


def main():
    apply_env_config()
    if not SSH_HOST:
        raise SystemExit("缺少服务器地址，请通过 start_remote_monitor.bat 输入。")
    if not SSH_USER:
        raise SystemExit("缺少 SSH 用户名，请通过 start_remote_monitor.bat 输入。")

    server = start_aigo_api()
    try:
        monitor_loop()
    except KeyboardInterrupt:
        print("已停止")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
