"""Offline checks. No ROS node, camera or controller."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ready2go_skills.core.tcp_profiles import apply_names, profiles


def controller(*reads):
    robot = Mock()
    robot.tool_names.side_effect = reads
    robot.call.return_value = SimpleNamespace(success=True, robot_state=1)
    robot.set_name.return_value = SimpleNamespace(success=True)
    return robot


OLD = ("old", "weight")
NEW = ("new", "weight")


def test_tcp_only():
    robot = controller(OLD, NEW)
    assert apply_names(robot, OLD, "new") == NEW
    robot.set_name.assert_called_once_with(0, "new")


def test_unchanged():
    robot = controller(OLD)
    assert apply_names(robot, OLD, *OLD) == OLD
    robot.set_name.assert_not_called()


def test_blank_names_can_be_set_explicitly():
    robot = controller(("", ""), ("new", ""), NEW)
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
    robot.call.return_value = state
    with pytest.raises(RuntimeError):
        apply_names(robot, OLD, "new")
    robot.set_name.assert_not_called()


@pytest.mark.parametrize("result", [None, SimpleNamespace(success=False), SimpleNamespace(success=True)])
def test_partial_failure(result):
    robot = controller(OLD, NEW, NEW)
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
