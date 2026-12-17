"""Transfer confirmed requirements to a CLI-capable host. Never operate the editor."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from validate_spec import validate


SCOPES = ("review", "schematic", "pcb", "both")
PACKET = "hardware-spec.handoff.json"


def read_ready(path):
    data = path.read_bytes()
    spec = json.loads(data.decode("utf-8-sig"))
    if validate(spec)["status"] != "ready":
        raise ValueError("仍有冲突、未覆盖目标或阻塞项，不能交接")
    return spec, hashlib.sha256(data).hexdigest()


def target_info(target, new):
    target = Path(target).absolute()
    if target.suffix.lower() != ".eprj3":
        raise ValueError("需指定 .eprj3 索引路径")
    if new:
        if os.path.lexists(target):
            raise ValueError("新工程目标已经存在，禁止覆盖")
    elif not target.is_file():
        raise ValueError("找不到指定的已有工程")
    return {"mode": "new" if new else "existing", "path": str(target.resolve())}


def prepare(path, target, new, scope, confirmed):
    if not confirmed or scope not in SCOPES:
        raise ValueError("需确认本版需求并明确交接范围")
    path = path.resolve(strict=True)
    if path.name != "hardware-spec.json":
        raise ValueError("请使用已保存的 hardware-spec.json")
    spec, digest = read_ready(path)
    packet = {"version": 1, "spec_sha256": digest, "scope": scope,
              "target": target_info(target, new)}
    out = path.with_name(PACKET)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=PACKET + ".", delete=False) as tmp:
        candidate = Path(tmp.name)
        json.dump(packet, tmp, ensure_ascii=False, indent=2)
    try:
        if read_ready(path)[1] != digest:
            raise ValueError("需求书已变更，请核对新版本")
        os.replace(candidate, out)
    finally:
        candidate.unlink(missing_ok=True)
    return {"state": "prepared", "packet": str(out), "goal": spec["goal"], **packet}


def query(exe, *args):
    process = subprocess.run([exe, *args], capture_output=True, timeout=15)
    if process.returncode:
        raise ValueError("CLI 查询失败，请检查本机客户端与连接")
    data = json.loads(process.stdout.decode("utf-8-sig"))
    if not isinstance(data, dict) or data.get("ok") is not True:
        raise ValueError("CLI 未确认查询成功")
    return data.get("value")


def probe(target):
    exe = next((p for name in ("lceda-pro", "easyeda-pro")
                if (p := shutil.which(name, path=os.environ.get("PATH", "")))), None)
    if not exe:
        raise ValueError("未找到嘉立创 EDA 专业版 CLI，交接单已保留")
    doctor = query(exe, "doctor")
    if not isinstance(doctor, dict) or not all(
        doctor.get(k) is True for k in ("connected", "versionMatch", "resultChannel")
    ):
        raise ValueError("CLI 未连通、版本不匹配或无法获取结果")
    sessions = query(exe, "session", "list")
    if not isinstance(sessions, list) or any(
        not isinstance(s, dict) or not isinstance(s.get("status"), str)
        or (s.get("path") is not None and not isinstance(s["path"], str))
        for s in sessions
    ):
        raise ValueError("无法识别 CLI 会话列表")
    matches = [s for s in sessions if s["status"] == "alive" and s.get("path")
               and Path(s["path"]).resolve() == Path(target["path"])]
    if len(matches) > 1 or (matches and target["mode"] == "new"):
        raise ValueError("目标会话有歧义或新路径已被占用，停止接管")
    session = matches[0].get("sessionId") if matches else None
    if matches and (not isinstance(session, str) or not session.strip()):
        raise ValueError("无法取得目标会话编号")
    return {"cli": Path(exe).name, "version": doctor.get("bridgeVersion"),
            "session": session, "target_state": "matched" if session else
            ("not_created" if target["mode"] == "new" else "not_open")}


def receive(packet_path):
    if packet_path.name != PACKET or packet_path.is_symlink():
        raise ValueError("请指定原目录内的交接单")
    data = packet_path.read_bytes()
    packet = json.loads(data.decode("utf-8-sig"))
    if not isinstance(packet, dict) or packet.get("version") != 1 or packet.get("scope") not in SCOPES:
        raise ValueError("交接版本或范围无效")
    target = packet.get("target")
    if (not isinstance(target, dict) or target.get("mode") not in ("new", "existing")
            or not isinstance(target.get("path"), str) or not Path(target["path"]).is_absolute()):
        raise ValueError("交接目标无效")
    source = packet_path.with_name("hardware-spec.json")
    spec, digest = read_ready(source)
    if digest != packet.get("spec_sha256"):
        raise ValueError("需求书已变更，旧交接单失效")
    checked = target_info(target["path"], target["mode"] == "new")
    if checked != target:
        raise ValueError("目标路径已变化")
    cli = probe(checked)
    if (packet_path.read_bytes() != data or read_ready(source)[1] != digest
            or target_info(target["path"], target["mode"] == "new") != checked):
        raise ValueError("交接期间文件或目标已变更")
    return {"state": "preflight_passed", "scope": packet["scope"], "target": checked,
            "spec_sha256": digest, "connection": cli, "spec": spec}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("prepare")
    start.add_argument("spec", type=Path)
    targets = start.add_mutually_exclusive_group(required=True)
    targets.add_argument("--existing", type=Path)
    targets.add_argument("--new", type=Path)
    start.add_argument("--scope", choices=SCOPES, default="review")
    start.add_argument("--confirmed", action="store_true", required=True)
    take = commands.add_parser("receive")
    take.add_argument("packet", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.spec, args.existing or args.new, args.new is not None,
                             args.scope, args.confirmed)
        else:
            result = receive(args.packet)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, subprocess.TimeoutExpired, ValueError, RuntimeError) as error:
        message = str(error) if isinstance(error, ValueError) else "请检查文件路径及 CLI 可用性"
        parser.exit(2, f"交接暂停：{message}\n")
