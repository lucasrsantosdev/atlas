import pytest

from atlas.robotics.simulated_gateway import (
    HardwareGateway,
    SimulatorTransport,
    simulated_esp32,
    simulated_atlas_mini,
)
from atlas.robotics.safety import RoboticsSafety


def test_simulator_is_default_transport():
    gateway = HardwareGateway()

    assert isinstance(gateway.transport, SimulatorTransport)


def test_simulated_sensor_reads():
    gateway = HardwareGateway()
    device = simulated_esp32()
    gateway.register(device)

    assert gateway.execute(device.id, "temperature.read") == 25.0
    assert gateway.execute(device.id, "humidity.read") == 50.0


def test_simulated_led():
    gateway = HardwareGateway()
    device = simulated_esp32()
    gateway.register(device)

    assert gateway.execute(device.id, "led.control", on=True) is True
    assert device.state["led"] is True


def test_duplicate_device_rejected():
    gateway = HardwareGateway()
    gateway.register(simulated_esp32())

    with pytest.raises(ValueError):
        gateway.register(simulated_esp32())


def test_unsupported_capability_rejected():
    gateway = HardwareGateway()
    device = simulated_esp32()
    gateway.register(device)

    with pytest.raises(ValueError):
        gateway.execute(device.id, "unsupported")


def test_heartbeat_expiration_and_reconnect():
    now = [100.0]

    gateway = HardwareGateway(
        heartbeat_timeout=1.0,
        clock=lambda: now[0],
    )

    device = simulated_esp32()
    gateway.register(device)

    now[0] = 100.5
    gateway.sweep()
    assert device.healthy

    now[0] = 102.0
    gateway.sweep()
    assert not device.healthy

    with pytest.raises(RuntimeError):
        gateway.execute(device.id, "temperature.read")

    assert gateway.reconnect(device.id)
    assert gateway.execute(device.id, "temperature.read") == 25.0


@pytest.mark.parametrize("angle", [0, 180, True, float("nan")])
def test_invalid_servo_position_rejected(angle):
    gateway = HardwareGateway()
    device = simulated_atlas_mini()
    gateway.register(device)

    with pytest.raises(ValueError):
        gateway.execute(device.id, "servo.set_angle", angle=angle)

    assert device.state["angle"] == 90


def test_simulated_servo_position():
    gateway = HardwareGateway()
    device = simulated_atlas_mini()
    gateway.register(device)

    assert gateway.execute(
        device.id, "servo.set_angle", angle=120
    ) == {"angle": 120}


def test_emergency_stop_blocks_actuation():
    gateway = HardwareGateway()
    device = simulated_atlas_mini()
    gateway.register(device)

    gateway.emergency_stop()

    assert device.state["stopped"]

    with pytest.raises(PermissionError):
        gateway.execute(device.id, "servo.set_angle", angle=120)


def test_reset_requires_operator():
    gateway = HardwareGateway()
    gateway.emergency_stop()

    with pytest.raises(PermissionError):
        gateway.reset_emergency_stop()

    with pytest.raises(PermissionError):
        gateway.reset_emergency_stop(local_operator_confirmed="yes")

    gateway.reset_emergency_stop(local_operator_confirmed=True)

    assert not gateway.safety.emergency_stopped


def test_software_reset_preserves_device_stop():
    gateway = HardwareGateway()
    device = simulated_atlas_mini()
    gateway.register(device)

    gateway.emergency_stop()
    gateway.reset_emergency_stop(local_operator_confirmed=True)
    gateway.reconnect(device.id)

    assert device.state["stopped"]

    with pytest.raises(PermissionError):
        gateway.execute(device.id, "servo.set_angle", angle=120)


def test_watchdog_expiration():
    now = [100.0]

    safety = RoboticsSafety(
        watchdog_seconds=1.0,
        clock=lambda: now[0],
    )

    assert safety.allowed()

    now[0] = 102.0

    assert not safety.allowed()
    assert safety.latched


def test_late_heartbeat_cannot_clear_watchdog():
    now = [100.0]

    safety = RoboticsSafety(
        watchdog_seconds=1.0,
        clock=lambda: now[0],
    )

    now[0] = 102.0

    with pytest.raises(PermissionError):
        safety.heartbeat()

    assert safety.latched


def test_watchdog_reset_requires_confirmation():
    safety = RoboticsSafety()
    safety.stop()

    with pytest.raises(PermissionError):
        safety.reset()

    safety.reset(local_operator_confirmed=True)

    assert safety.allowed()
