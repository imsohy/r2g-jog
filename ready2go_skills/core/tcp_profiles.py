"""Pendant names and local TCP profiles. No controller commands on import."""
import importlib.util
import tempfile
import json
import os
import time
from pathlib import Path

DEFAULT = Path.home() / "ArmToEyes/data/system-interfaces/calibration/camera_profiles.json"


def registry_path():
    return Path(os.environ.get("R2G_CAMERA_PROFILES", DEFAULT)).expanduser()


def registry():
    path = registry_path()
    if not path.exists():
        return dict(schema_version=1, wrist=None, selected=None, profiles={})
    return json.loads(path.read_text(encoding="utf-8"))


def save_registry(data):
    path = registry_path()
    payload = json.dumps(data, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as out:
        out.write(payload)
    os.replace(out.name, path)


def profiles(data=None):
    data = registry() if data is None else data
    local = data.get("tcp_profiles", {})
    skip = set(data.get("deleted_tcps", ())) | local.keys()
    result = {key: row for key, row in data.get("mains", {}).items()
              if row.get("tcp_name") and row["tcp_name"] not in skip}
    for name, pose in local.items():
        result["local:" + name] = dict(tcp_name=name, tcp_mm_deg=pose)
    return result


def change_pair(label, pair):
    data = registry()
    pairs = data.setdefault("gripper_profiles", {})
    if pair is None:
        pairs.pop(label, None)
    else:
        tcp, tool = pair
        if any(not value.strip() or value.strip() == "?" for value in (label, tcp, tool)):
            raise ValueError("조합 이름과 TCP, Tool Weight를 모두 입력하세요.")
        pairs[label.strip()] = dict(tcp=tcp.strip(), tool=tool.strip())
    save_registry(data)


def dart_reader():
    # Optional sibling checkout. Local profile access works without the SDK.
    path = DEFAULT.parents[3] / "branches/system-interfaces/backend/vision/dart_profiles.py"
    spec = importlib.util.spec_from_file_location("dart_profiles", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def mismatch(names, expected):
    issues = []
    for label, actual, target in zip(("TCP", "툴"), names, expected):
        if actual == "?":
            issues.append(f"{label} 조회 실패")
        elif not actual.strip():
            issues.append(f"{label} 이름 응답 없음")
        elif actual != target:
            issues.append(f"{label} {actual} ≠ {target}")
    return " / ".join(issues)


MANUAL, AUTO, STANDBY = 0, 1, 1


def _mode(robot):
    reply = robot.call("mode", timeout=0.5)
    if not reply or not reply.success or reply.robot_mode not in (MANUAL, AUTO):
        raise RuntimeError("수동 또는 자동 모드를 확인할 수 없습니다. 펜던트를 확인하세요.")
    return reply.robot_mode


def _standby(robot):
    state = robot.call("state", timeout=0.5)
    if not state or not state.success or state.robot_state != STANDBY:
        raise RuntimeError("로봇이 대기 상태인지 확인할 수 없습니다. 모드와 상태를 다시 조회하세요.")


def _switch(robot, target):
    name = "수동" if target == MANUAL else "자동"
    result = robot.call("setmode", robot_mode=target)
    if not result or not result.success:
        reason = "응답 없음" if not result else "거부"
        raise RuntimeError(f"{name} 전환 {reason}. 현재 모드를 다시 확인하세요.")
    # The driver can acknowledge the request before the controller reports the new mode.
    for attempt in range(10):
        if attempt:
            time.sleep(0.1)
        if _mode(robot) == target:
            _standby(robot)
            return
    raise RuntimeError(f"{name} 전환 후 모드 불일치. 펜던트를 확인하세요.")


def apply_names(robot, before, tcp, tool=None, *, restore_auto=False, expected=None):
    """Select registered names in manual mode. Never retry writes or restore on failure."""
    if not tcp.strip() or tcp == "?" or (tool is not None and (not tool.strip() or tool == "?")):
        raise ValueError("적용할 등록 이름을 확인하세요.")
    now = robot.tool_names()
    if "?" in now or now != before:
        raise RuntimeError("제어기 조회 실패 또는 설정 변경. 다시 조회하세요.")
    desired = (tcp, now[1] if tool is None else tool)
    if now == desired:
        return now

    original = _mode(robot)
    _standby(robot)
    if original == AUTO:
        _switch(robot, MANUAL)

    for i, label in enumerate(("TCP", "툴")):
        if now[i] == desired[i]:
            continue
        if robot.tool_names() != now:
            raise RuntimeError(f"{label} 요청 전 설정이 달라졌습니다. 다시 조회하세요.")
        if _mode(robot) != MANUAL:
            raise RuntimeError(f"{label} 요청 전 수동 모드가 해제됐습니다.")
        _standby(robot)
        result = robot.set_name(i, desired[i])
        readback = robot.tool_names()
        target = (desired[0], now[1]) if i == 0 else desired
        if not result or not result.success or readback != target:
            reason = ("응답 없음" if not result else "거부" if not result.success else "재조회 불일치")
            detail = f"수동 모드 · {label} {desired[i]!r} {reason} · 재조회 TCP {readback[0]!r}, 툴 {readback[1]!r}"
            if i == 0:
                detail += " · 툴 변경 요청 안 함"
            elif now[0] != before[0]:
                detail += " · 일부 적용 (TCP 변경 확인)"
            if result and not result.success:
                detail += " · 펜던트 등록 이름과 알람을 확인하세요."
            raise RuntimeError(detail)
        now = readback

    if original == AUTO and restore_auto:
        if desired != expected or not all(v.strip() for v in desired):
            raise RuntimeError("이름 적용 완료. 조그 설정과 일치하는 두 이름이 확인되지 않아 자동 복귀하지 않았습니다.")
        if robot.tool_names() != desired or _mode(robot) != MANUAL:
            raise RuntimeError("자동 복귀 전 설정이나 모드가 달라졌습니다. 다시 조회하세요.")
        _standby(robot)
        _switch(robot, AUTO)
        if robot.tool_names() != desired:
            raise RuntimeError("자동 복귀 후 TCP 또는 툴 재조회 불일치. 펜던트를 확인하세요.")
    return now
