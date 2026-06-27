# AIGO 自定义数据显示工具

这个项目用于把 AIGO 机箱屏幕软件里的某个“已有数据源”改成本地接口数据，从而显示你自己的内容。

固定本地接口：

```text
http://127.0.0.1:17391/value?key=AIGO
```

AIGO 侧只负责读取这个接口；你自己的 Python 脚本只需要调用 `set_value(...)` 更新要显示的字符串。

主题和mp4文件放在目录`zhuti`里，按需使用


## 第一步：在 AIGO 中创建数据控件

1. 在 AIGO 里选择任意主题。
2. 新建一个“数据控件”。
3. 数据源选一个不常用的，例如“水泵速度”。
4. 控件名称改成：

```text
自定义
```

5. 点击应用主题。

## 第二步：找到控件 source

打开 AIGO 用户数据目录：

```text
C:\Users\Administrator\AppData\Roaming\aigo
```

打开：

```text
store.json
```

搜索：

```text
自定义
```

找到类似内容：

```json
{
  "controlName": "自定义",
  "source": "Pump Speed",
  "x": 235,
  "y": 238
}
```

记住这里的 `source`，例如：

```text
Pump Speed
```

## 第三步：生成补丁版 app.asar

先备份原始文件：

```text
C:\Program Files\AIGO\resources\app.asar
```

然后双击：

```text
set_value.bat
```

按提示输入：

```text
AIGO 数据源名称：Pump Speed
app.asar 路径：C:\Program Files\AIGO\resources\app.asar
```

脚本会生成：

```text
patch\app.asar
```

如果输入的 `app.asar` 已经打过本工具补丁，脚本会直接覆盖旧补丁，不会重复套娃。

然后手动复制：

```text
patch\app.asar
```

覆盖到：

```text
C:\Program Files\AIGO\resources\app.asar
```

## 补丁改了哪里

补丁修改的是 `app.asar` 内部的前端文件，执行了上面的生成patch可以不用再修改：

```text
out/renderer/assets/index.vue_vue_type_script_setup_true_lang-9273aac6.js
```

搜索 `"change"===e.valueChangeType)return e.content=await z` ：

```js
"change"===e.valueChangeType)return e.content=await z.themeCreator().sourceInformation(e.source)
```

改成：

```js
"change"===e.valueChangeType)return e.content=("Pump Speed"===e.source?await fetch("http://127.0.0.1:17391/value?key=AIGO&ts="+Date.now(),{cache:"no-store"}).then(r=>r.ok?r.text():Promise.reject()).then(t=>(t=t.trim())||"--").catch(()=>"OFFLINE"):await z.themeCreator().sourceInformation(e.source))
```

搜索 `const s=async t=>{e.content` ：

```js
const s=async t=>{e.content=await z.themeCreator().sourceInformation(e.source)
```

改成：

```js
const s=async t=>{e.content=("Pump Speed"===e.source?await fetch("http://127.0.0.1:17391/value?key=AIGO&ts="+Date.now(),{cache:"no-store"}).then(r=>r.ok?r.text():Promise.reject()).then(t=>(t=t.trim())||"--").catch(()=>"OFFLINE"):await z.themeCreator().sourceInformation(e.source))
```



其中 `Pump Speed` 会替换成你输入的 source。

##  案例1：基础示例：循环播放台词

运行：

```bash
python input_value\input_value.py
```

启动后会监听：

```text
http://127.0.0.1:17391/value?key=AIGO
```

之后会循环播放代码里预设好的台词

## 案例2：远端服务器监控

远端监控脚本在：

```text
remote_monitor\remote_server_monitor.py
```

它会：

1. 启动本地 AIGO 接口。
2. 通过 SSH 连接远端 Linux 服务器。
3. 读取 CPU、内存、磁盘、下载速度、上传速度、CPU 温度。
4. 在两组显示内容之间定时切换。
5. 调用 `set_value(...)` 更新 AIGO 显示内容。

默认第一组显示：

```text
树莓派online C12% M45% D67%
```

默认第二组显示：

```text
DL1.2M/s UL80K/s T46C
```

默认每 10 秒切换一次显示组。

树莓派 CPU 温度优先读取：

```text
/sys/class/thermal/thermal_zone0/temp
```

### 配置文件

远端监控配置文件：

```text
remote_monitor\remote_monitor_config.json
```

示例：

```json
{
  "ssh_host": "192.168.1.10",
  "ssh_port": 22,
  "ssh_user": "pi",
  "ssh_password": "你的密码",
  "ssh_key_file": "",
  "disk_path": "/",
  "refresh_seconds": 5,
  "page_switch_seconds": 10,
  "status_template": "{status} C{cpu:.0f}% M{mem:.0f}% D{disk:.0f}%",
  "net_temp_template": "下载{down} 上传{up} 温度{temp:.0f}°C"
}
```

如果要开机自启动，建议把服务器地址、用户名、密码或密钥路径写到这个文件里。

注意：`ssh_password` 是明文保存，不要把这个配置文件发给别人。

### 后台启动

双击：

```text
remote_monitor\start_remote_monitor.bat
```

如果 `remote_monitor_config.json` 已填写 `ssh_host` 和 `ssh_user`，脚本会直接使用配置文件后台启动。

如果配置文件没填完整，启动时会手动询问：

```text
服务器地址
SSH 端口
SSH 用户名
SSH 密码或私钥路径
磁盘路径
刷新间隔
两组信息切换间隔
```

后台启动后会生成：

```text
remote_monitor\remote_server_monitor.pid
remote_monitor\logs\remote_server_monitor.log
remote_monitor\logs\remote_server_monitor.err.log
```

停止后台监控：

```text
remote_monitor\stop_remote_monitor.bat
```

### 开机自启动

安装当前用户开机自启动：

```text
remote_monitor\install_startup.bat
```

卸载开机自启动：

```text
remote_monitor\uninstall_startup.bat
```

开机自启动会读取：

```text
remote_monitor\remote_monitor_config.json
```

所以安装自启动前，请先确认配置文件已经填好。

### 密码登录

如果用密码登录，需要安装：

```bash
pip install paramiko
```

如果使用 SSH key 或 ssh-agent，可以不填密码。

## 自定义显示格式

修改：

```text
remote_monitor\remote_server_monitor.py
```

找到：

```python
PAGE_SWITCH_SECONDS = 10
STATUS_TEMPLATE = "{status} C{cpu:.0f}% M{mem:.0f}% D{disk:.0f}%"
NET_TEMP_TEMPLATE = "DL{down} UL{up} T{temp:.0f}C"
```

可用字段：

```text
status
cpu
mem
disk
disk_free_gb
disk_total_gb
temp
down
up
```

例如第一组显示磁盘剩余 GB：

```python
STATUS_TEMPLATE = "{status} C{cpu:.0f}% M{mem:.0f}% FREE{disk_free_gb:.0f}G"
```

例如第二组显示 CPU 温度和上下行速度：

```python
NET_TEMP_TEMPLATE = "T{temp:.0f}C DL{down} UL{up}"
```
