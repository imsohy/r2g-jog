"""Pendant names and local TCP profiles. No controller commands on import."""
import json
import os
from pathlib import Path

DEFAULT = Path.home() / "ArmToEyes/data/system-interfaces/calibration/camera_profiles.json"


def profiles():
    path = Path(os.environ.get("R2G_CAMERA_PROFILES", DEFAULT)).expanduser()
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {key: row for key, row in data.get("mains", {}).items() if row.get("tcp_name")}


def apply_names(robot, before, tcp, tool=None):
    """Apply changed names once and check readback. No automatic rollback or retries."""
    if not tcp.strip() or tcp == "?" or (tool is not None and (not tool.strip() or tool == "?")):
        raise ValueError("적용할 등록 이름을 확인하세요.")
    now = robot.tool_names()
    if "?" in now or now != before:
        raise RuntimeError("제어기 조회 실패 또는 설정 변경. 다시 조회하세요.")
    desired = (tcp, now[1] if tool is None else tool)
    for i, label in enumerate(("TCP", "툴")):
        if now[i] == desired[i]:
            continue
        state = robot.call("state")
        if not state or not state.success or state.robot_state != 1:
            raise RuntimeError("제어기 대기 상태를 확인할 수 없습니다.")
        result = robot.set_name(i, desired[i])
        readback = robot.tool_names()
        target = (desired[0], now[1]) if i == 0 else desired
        if not result or not result.success or readback != target:
            reason = ("응답 없음" if not result else "거부" if not result.success else "재조회 불일치")
            raise RuntimeError(f"{label} {reason} · 현재 TCP {readback[0]!r}, 툴 {readback[1]!r}. 일부만 적용됐을 수 있습니다.")
        now = readback
    return now
