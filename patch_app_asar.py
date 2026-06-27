import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import time
TARGET_PATH = "out/renderer/assets/index.vue_vue_type_script_setup_true_lang-9273aac6.js"
WIDGET_NAME = '__name:"numberTextNode"'
NEEDLE = "await z.themeCreator().sourceInformation(e.source)"
FIXED_URL = "http://127.0.0.1:17391/value?key=AIGO&ts="
PATCHED_EXPR_RE = re.compile(
    r'\("(?:\\.|[^"\\])*"===e\.source\?await fetch\("http://127\.0\.0\.1:17391/value\?key=[^"]+&ts="\+Date\.now\(\),\{cache:"no-store"\}\)'
    r'\.then\(r=>r\.ok\?r\.text\(\):Promise\.reject\(\)\)'
    r'\.then\(t=>\(t=t\.trim\(\)\)\|\|"--"\)'
    r'\.catch\(\(\)=>"OFFLINE"\):'
    + re.escape(NEEDLE)
    + r"\)"
)


def read_asar(path):
    with open(path, "rb") as f:
        data = f.read()
    header_size = struct.unpack_from("<I", data, 4)[0]
    json_length = struct.unpack_from("<I", data, 12)[0]
    header = json.loads(data[16 : 16 + json_length].decode("utf-8"))
    return data, header, 8 + header_size


def walk_files(node, base=""):
    for name, entry in node.get("files", {}).items():
        file_path = "%s/%s" % (base, name) if base else name
        if "files" in entry:
            yield from walk_files(entry, file_path)
        else:
            yield file_path, entry


def file_integrity(content):
    block_size = 4194304
    blocks = []
    for offset in range(0, len(content), block_size):
        blocks.append(hashlib.sha256(content[offset : offset + block_size]).hexdigest())
    return {
        "algorithm": "SHA256",
        "hash": hashlib.sha256(content).hexdigest(),
        "blockSize": block_size,
        "blocks": blocks,
    }


def write_asar(path, header, entries):
    offset = 0
    packed = []

    for item in entries:
        entry = item["entry"]
        if entry.get("unpacked"):
            continue
        content = item["content"]
        entry["size"] = len(content)
        entry["offset"] = str(offset)
        entry["integrity"] = file_integrity(content)
        packed.append(content)
        offset += len(content)

    raw_json = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    payload_unpadded = 4 + len(raw_json) + 1
    padding = (4 - payload_unpadded % 4) % 4
    payload_size = payload_unpadded + padding
    header_size = 4 + payload_size

    header_buffer = bytearray(8 + header_size)
    struct.pack_into("<I", header_buffer, 0, 4)
    struct.pack_into("<I", header_buffer, 4, header_size)
    struct.pack_into("<I", header_buffer, 8, payload_size)
    struct.pack_into("<I", header_buffer, 12, len(raw_json))
    header_buffer[16 : 16 + len(raw_json)] = raw_json

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(header_buffer)
        for content in packed:
            f.write(content)


def find_number_text_block(js):
    start = js.find(WIDGET_NAME)
    if start < 0:
        raise RuntimeError("找不到 numberTextNode 组件")

    # 向前扩一点，把组件声明变量名也包含进来。
    component_start = js.rfind("=E({", 0, start)
    if component_start >= 0:
        start = component_start

    next_component = js.find('__name:"', start + len(WIDGET_NAME))
    if next_component < 0:
        next_component = len(js)
    return start, next_component


def make_replacement(source_name):
    return (
        "("
        + json.dumps(source_name, ensure_ascii=False)
        + '===e.source?await fetch("'
        + FIXED_URL
        + '"+Date.now(),{cache:"no-store"}).then(r=>r.ok?r.text():Promise.reject()).then(t=>(t=t.trim())||"--").catch(()=>"OFFLINE"):'
        + NEEDLE
        + ")"
    )


def patch_js(js, source_name):
    start, end = find_number_text_block(js)
    block = js[start:end]
    replacement = make_replacement(source_name)

    patched_count = len(PATCHED_EXPR_RE.findall(block))
    if patched_count:
        if patched_count != 2:
            raise RuntimeError("numberTextNode 内已有补丁数量异常，找到 %s 处，已停止修改" % patched_count)
        new_block = PATCHED_EXPR_RE.sub(replacement, block)
        return js[:start] + new_block + js[end:], patched_count

    count = block.count(NEEDLE)
    if count != 2:
        raise RuntimeError("numberTextNode 内应有 2 处取值代码，实际找到 %s 处，已停止修改" % count)
    return js[:start] + block.replace(NEEDLE, replacement) + js[end:], count


def patch_asar(input_asar, output_asar, source_name):
    raw, header, data_start = read_asar(input_asar)
    entries = []
    target = None

    for file_path, entry in walk_files(header):
        item = {"path": file_path, "entry": entry, "content": None}
        if not entry.get("unpacked"):
            offset = data_start + int(entry.get("offset", "0"))
            size = int(entry.get("size", 0))
            item["content"] = raw[offset : offset + size]
        if file_path == TARGET_PATH:
            target = item
        entries.append(item)

    if target is None or target["entry"].get("unpacked"):
        raise RuntimeError("app.asar 中找不到目标文件：%s" % TARGET_PATH)

    js = target["content"].decode("utf-8")
    patched, count = patch_js(js, source_name)
    target["content"] = patched.encode("utf-8")
    write_asar(output_asar, header, entries)
    return count


def default_aigo_asar():
    return r"C:\Program Files\AIGO\resources\app.asar"


def backup_file(path):
    backup = "%s.bak-%s" % (path, time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)
    return backup


def main():
    parser = argparse.ArgumentParser(description="修改 AIGO app.asar，让指定数据源读取本地接口")
    parser.add_argument("--input", default=default_aigo_asar(), help="原始 app.asar 路径")
    parser.add_argument("--output", default=os.path.join("patch", "app.asar"), help="输出 app.asar 路径")
    parser.add_argument("--source", default="Pump Speed", help='AIGO 数据源名称，例如 "Pump Speed"')
    parser.add_argument("--in-place", action="store_true", help="直接替换输入文件，并自动生成备份")
    args = parser.parse_args()

    input_asar = os.path.abspath(args.input)
    output_asar = os.path.abspath(args.output)

    if args.in_place:
        backup = backup_file(input_asar)
        temp_output = input_asar + ".patched.tmp"
        count = patch_asar(input_asar, temp_output, args.source)
        shutil.move(temp_output, input_asar)
        print("已备份：%s" % backup)
        print("已替换：%s" % input_asar)
    else:
        count = patch_asar(input_asar, output_asar, args.source)
        print("已生成：%s" % output_asar)

    print("数据源：%s" % args.source)
    print("接口地址：http://127.0.0.1:17391/value?key=AIGO")
    print("替换数量：%s" % count)


if __name__ == "__main__":
    main()
