import pytest

from atlas.robotics.controller import RobotController, RobotState
from atlas.robotics.simulator import RobotSimulator
from atlas.robotics.motion import JointLimit, MotionPlanner, MotionStep
from atlas.robotics.protocol import (
    Command, ProtocolError, encode_command, decode_command
)
from atlas.robotics.sensors import SensorHub, SensorSample
from atlas.robotics.esp32_contract import (
    ESP32Client, SimulatedESP32, JointCommand
)
from atlas.embodiment.perception import PerceptionBuffer


def test_only_simulated_transport():
    with pytest.raises(TypeError):
        RobotController(object())


def test_controller_connect():
    robot = RobotController(RobotSimulator())
    robot.connect()

    assert robot.state == RobotState.READY


def test_disconnected_motion_rejected():
    robot = RobotController(RobotSimulator())

    with pytest.raises(ConnectionError):
        robot.send(
            "servo", allow_disconnected=True,
            joint="head", angle=120
        )


def test_valid_motion():
    simulator = RobotSimulator()
    robot = RobotController(simulator)
    robot.connect()

    planner = MotionPlanner({"head": JointLimit()})
    steps = [MotionStep("head", 100), MotionStep("head", 120)]

    assert robot.move(planner, steps) == 2
    assert simulator.joints["head"] == 120


def test_unsafe_motion_does_not_start():
    simulator = RobotSimulator()
    robot = RobotController(simulator)
    robot.connect()

    planner = MotionPlanner({"head": JointLimit()})

    with pytest.raises(ValueError):
        robot.move(planner, [
            MotionStep("head", 100),
            MotionStep("head", 180)
        ])

    assert simulator.joints["head"] == 90


def test_protocol_roundtrip():
    cmd = Command(
        "atlas-mini-sim", "servo",
        {"joint": "head", "angle": 100}
    )

    decoded, sequence = decode_command(
        encode_command(cmd, sequence=3)
    )

    assert decoded == cmd
    assert sequence == 3


def test_corrupt_frame_rejected():
    cmd = Command("atlas-mini-sim", "heartbeat")
    frame = encode_command(cmd, sequence=1)
    corrupted = frame.replace(b"heartbeat", b"modified")

    with pytest.raises(ProtocolError):
        decode_command(corrupted)


def test_simulated_ack_idempotency():
    simulator = RobotSimulator()

    cmd = Command(
        simulator.device, "led",
        {"on": True}, request_id="test-request"
    )

    first = simulator.execute(cmd)
    second = simulator.execute(cmd)

    assert first == second
    assert simulator.led is True

    with pytest.raises(ValueError):
        simulator.execute(Command(
            simulator.device, "led",
            {"on": False}, request_id="test-request"
        ))

    assert simulator.led is True


def test_estop_survives_connection_failure():
    simulator = RobotSimulator()
    robot = RobotController(simulator, retries=0)
    robot.connect()

    simulator.set_online(False)

    with pytest.raises(ConnectionError):
        robot.emergency_stop()

    assert robot.state == RobotState.STOPPED

    with pytest.raises(PermissionError):
        robot.send("servo", joint="head", angle=100)


def test_recovery_requires_operator():
    robot = RobotController(RobotSimulator())
    robot.connect()
    robot.emergency_stop()

    with pytest.raises(PermissionError):
        robot.recover(local_operator_confirmed="yes")

    assert robot.state == RobotState.STOPPED

    robot.recover(local_operator_confirmed=True)
    assert robot.state == RobotState.READY


def test_failed_recovery_keeps_stop():
    simulator = RobotSimulator()
    robot = RobotController(simulator, retries=0)

    robot.connect()
    robot.emergency_stop()
    simulator.set_online(False)

    with pytest.raises(ConnectionError):
        robot.recover(local_operator_confirmed=True)

    assert robot.state == RobotState.STOPPED
    assert simulator.safety.latched


def test_sensor_freshness():
    hub = SensorHub()

    hub.publish(
        SensorSample("temperature", 25.0, "C", 100.0)
    )

    assert "temperature" in hub.fresh_snapshot(
        now=101.0, max_age=2.0
    )

    assert hub.fresh_snapshot(
        now=105.0, max_age=2.0
    ) == {}

    with pytest.raises(ValueError):
        hub.publish(
            SensorSample("temperature", 24.0, "C", 99.0)
        )


def test_esp32_symbolic_protocol():
    limits = {"head": (30.0, 150.0)}
    simulator = SimulatedESP32(limits)

    client = ESP32Client(
        simulator,
        allowed_joints=frozenset({"head"}),
        limits=limits,
    )

    assert client.send(JointCommand(1, "head", 100))
    assert not client.send(JointCommand(1, "head", 110))
    assert simulator.positions["head"] == 100

    with pytest.raises(ValueError):
        client.send(JointCommand(2, "head", 170))


def test_esp32_physical_transport_not_enabled():
    with pytest.raises(TypeError):
        ESP32Client(
            object(),
            allowed_joints=frozenset({"head"}),
            limits={"head": (30, 150)}
        )


def test_perception_buffer_is_bounded():
    buffer = PerceptionBuffer(max_events=2)

    buffer.add("text", "first", timestamp=100)
    buffer.add("text", "second", timestamp=101)
    buffer.add("text", "third", timestamp=102)

    assert len(buffer.events) == 2

    recent = buffer.recent(
        now=102, max_age=0.5, kind="text"
    )

    assert len(recent) == 1
    assert recent[0].detail == "third"
