"""Scenario 2 - integral saturation and recovery (anti-windup).

Setup: I only (Ki = 1), limits (-10, 10), sample_time 1 s, setpoint 50.
The clock moves 1.0 s between calculations, so each update adds Ki * error.

"""
import pytest
from simple_pid import PID


class FakeClock:

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def set(self, t):
        self.now = float(t)


@pytest.mark.parametrize("sign", [+1, -1], ids=["upper", "lower"])
def test_integral_saturates_and_recovers_immediately(sign):
    clock = FakeClock()
    pid = PID(Kp=0.0, Ki=1.0, Kd=0.0, setpoint=50.0, sample_time=1.0,
              output_limits=(-10.0, 10.0), time_fn=clock)

    push = 50.0 - 4.0 * sign
    t = 0.0
    for step, expected in enumerate([4, 8, 10, 10, 10, 10], start=1):
        t += 1.0
        clock.set(t)
        out = pid(push)
        assert pid.components[1] == pytest.approx(sign * expected), f"saturating step {step}"
        assert out == pytest.approx(sign * expected)

    # Reverse the error (-1 or +1). Half a step later is still skipped.
    pull = 50.0 + 1.0 * sign
    clock.set(t + 0.5)
    assert pid(pull) == pytest.approx(sign * 10.0)
    assert pid.components[1] == pytest.approx(sign * 10.0)

    # Next real updates: the integral must leave the limit straight away.
    for step, expected in enumerate([9, 8, 7], start=1):
        t += 1.0
        clock.set(t)
        out = pid(pull)
        assert pid.components[1] == pytest.approx(sign * expected)
        assert out == pytest.approx(sign * expected)


def test_integral_never_exceeds_limits_during_long_saturation():
    clock = FakeClock()
    pid = PID(Kp=0.0, Ki=1.0, Kd=0.0, setpoint=50.0, sample_time=1.0,
              output_limits=(-10.0, 10.0), time_fn=clock)

    for t in range(1, 51):
        clock.set(t)
        pid(50.0 - 100.0)
        assert pid.components[1] <= 10.0
    assert pid.components[1] == pytest.approx(10.0)

    clock.set(51)
    assert pid(51.0) == pytest.approx(9.0)
