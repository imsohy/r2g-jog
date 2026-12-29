"""Offline checks. No ROS node, camera or controller."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ready2go_skills.core.tcp_profiles import apply_names, profiles


def controller(*reads):
    robot = Mock()
    robot.tool_names.side_effect = reads
    robot.call.return_value = SimpleNamespace(success=True, robot_state=1, robot_mode=0)
    robot.set_name.return_value = SimpleNamespace(success=True)
    return robot


OLD = ("old", "weight")
NEW = ("new", "weight")


def test_tcp_only():
    robot = controller(OLD, OLD, NEW)
    assert apply_names(robot, OLD, "new") == NEW
    robot.set_name.assert_called_once_with(0, "new")


def test_unchanged():
    robot = controller(OLD)
    assert apply_names(robot, OLD, *OLD) == OLD
    robot.set_name.assert_not_called()


def test_blank_names_can_be_set_explicitly():
    robot = controller(("", ""), ("", ""), ("new", ""), ("new", ""), NEW)
    assert apply_names(robot, ("", ""), *NEW) == NEW
    assert robot.set_name.call_count == 2


@pytest.mark.parametrize("names", [("?", "weight"), NEW])
def test_unknown_or_changed(names):
    robot = controller(names)
    with pytest.raises(RuntimeError):
        apply_names(robot, OLD, "new")
    robot.set_name.assert_not_called()


@pytest.mark.parametrize("state", [None, SimpleNamespace(success=False, robot_state=1),
                                    SimpleNamespace(success=True, robot_state=2)])
def test_not_standby(state):
    robot = controller(OLD)
    robot.call.side_effect = [SimpleNamespace(success=True, robot_mode=0), state]
    with pytest.raises(RuntimeError):
        apply_names(robot, OLD, "new")
    robot.set_name.assert_not_called()


@pytest.mark.parametrize("result", [None, SimpleNamespace(success=False), SimpleNamespace(success=True)])
def test_partial_failure(result):
    robot = controller(OLD, OLD, NEW, NEW, NEW)
    robot.set_name.side_effect = [SimpleNamespace(success=True), result]
    with pytest.raises(RuntimeError, match="일부"):
        apply_names(robot, OLD, "new", "other")
    assert robot.set_name.call_count == 2


def test_read_profiles(tmp_path, monkeypatch):
    path = tmp_path/"profiles.json"
    monkeypatch.setenv("R2G_CAMERA_PROFILES", str(path))
    assert profiles() == {}
    path.write_text(json.dumps({"mains": {"a": {"tcp_name": "short"}, "b": {}}}))
    assert list(profiles()) == ["a"]


def test_status_explains_blank_readback_and_wrong_names():
    from ready2go_skills.core.tcp_profiles import mismatch
    expected = ("GrippedToolShort", "ToolWeightShort")
    assert mismatch(("", ""), expected) == "TCP 이름 응답 없음 / 툴 이름 응답 없음"
    assert mismatch(("?", expected[1]), expected) == "TCP 조회 실패"
    assert mismatch((expected[0], "other"), expected) == "툴 other ≠ ToolWeightShort"
    assert mismatch(expected, expected) == ""


def test_first_tcp_rejection_reports_attempt_and_skips_tool():
    robot = controller(("", ""), ("", ""), ("", ""))
    robot.set_name.return_value = SimpleNamespace(success=False)
    with pytest.raises(RuntimeError, match="GrippedToolShort.*거부.*툴 변경 요청 안 함"):
        apply_names(robot, ("", ""), "GrippedToolShort", "ToolWeightShort")
    robot.set_name.assert_called_once_with(0, "GrippedToolShort")


class SimulatedDriver:
    def __init__(self, mode=1):
        self.mode = mode
        self.names = ("", "")
        self.changes = []
        self.refuse = None
        self.accept_mode = True
        self.change_mode = True
        self.state = 1

    def tool_names(self):
        return self.names

    def call(self, key, **kwargs):
        if key == "setmode":
            target = kwargs["robot_mode"]
            self.changes.append(("mode", target))
            if self.accept_mode and self.change_mode:
                self.mode = target
            return SimpleNamespace(success=self.accept_mode)
        assert key in ("state", "mode")
        return SimpleNamespace(success=True, robot_mode=self.mode, robot_state=self.state)

    def set_name(self, index, value):
        assert self.mode == 0 and self.state == 1
        self.changes.append(("tcp" if index == 0 else "tool", value))
        if self.refuse == index:
            return SimpleNamespace(success=False)
        names = list(self.names)
        names[index] = value
        self.names = tuple(names)
        return SimpleNamespace(success=True)


SHORT = ("GrippedToolShort", "ToolWeightShort")


@pytest.mark.parametrize("initial,restore,final", [(1, False, 0), (1, True, 1), (0, True, 0)])
def test_blank_controller_and_mode_order(initial, restore, final):
    robot = SimulatedDriver(initial)
    assert apply_names(robot, robot.names, *SHORT, restore_auto=restore, expected=SHORT) == SHORT
    assert robot.mode == final
    operations = [("tcp", SHORT[0]), ("tool", SHORT[1])]
    if initial:
        operations.insert(0, ("mode", 0))
    if final:
        operations.append(("mode", 1))
    assert robot.changes == operations


@pytest.mark.parametrize("refuse", [0, 1])
def test_no_automatic_return_after_rejection(refuse):
    robot = SimulatedDriver()
    robot.refuse = refuse
    with pytest.raises(RuntimeError, match="거부"):
        apply_names(robot, robot.names, *SHORT, restore_auto=True, expected=SHORT)
    assert robot.mode == 0
    assert robot.names == (SHORT[0] if refuse == 1 else "", "")
    assert len(robot.changes) == 2 + refuse


@pytest.mark.parametrize("accept", [False, True])
def test_mode_request_requires_confirmed_switch(accept, monkeypatch):
    monkeypatch.setattr("ready2go_skills.core.tcp_profiles.time.sleep", lambda _: None)
    robot = SimulatedDriver()
    robot.accept_mode = accept
    robot.change_mode = False
    with pytest.raises(RuntimeError, match="수동 전환"):
        apply_names(robot, robot.names, *SHORT)
    assert robot.changes == [("mode", 0)]


def test_tcp_only_with_blank_tool_cannot_return_to_auto():
    robot = SimulatedDriver()
    with pytest.raises(RuntimeError, match="자동 복귀하지"):
        apply_names(robot, robot.names, SHORT[0], restore_auto=True, expected=SHORT)
    assert robot.mode == 0
    assert robot.names == (SHORT[0], "")


def test_existing_names_skip_all_mode_changes():
    robot = SimulatedDriver()
    robot.names = SHORT
    assert apply_names(robot, robot.names, *SHORT) == SHORT
    assert not robot.changes


def test_no_switch_in_measurement_mode():
    robot = SimulatedDriver(mode=2)
    with pytest.raises(RuntimeError, match="모드"):
        apply_names(robot, robot.names, *SHORT)
    assert not robot.changes


def test_pair_lifecycle_preserves_camera_and_tool_library(tmp_path, monkeypatch):
    from ready2go_skills.core import tcp_profiles as lib
    monkeypatch.setenv("R2G_CAMERA_PROFILES", str(tmp_path/"camera_profiles.json"))
    data = lib.registry()
    data.update(wrist={"main_id": "wrist"}, tool_profiles={"Tool Weight": {"weight_kg": 1}},
                gripper_profiles={"short": {"tcp": "Short", "tool": "ToolWeightShort"}})
    lib.save_registry(data)
    lib.change_pair("DA", ("DA_v1", "Tool Weight"))
    assert lib.registry()["gripper_profiles"]["DA"] == {"tcp": "DA_v1", "tool": "Tool Weight"}
    with pytest.raises(ValueError):
        lib.change_pair("DA", ("DA_v1", "?"))
    lib.change_pair("DA", None)
    assert lib.registry() == data


def test_local_tcp_library_takes_priority_over_calibration_history():
    data = dict(mains={"old": {"tcp_name": "DA"}, "hidden": {"tcp_name": "removed"}},
                deleted_tcps=["removed"], tcp_profiles={"DA": [0,0,208.5,0,0,0]})
    assert list(profiles(data).values()) == [
        {"tcp_name": "DA", "tcp_mm_deg": [0,0,208.5,0,0,0]}]
