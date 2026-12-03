"""Scenario 1 - sample interval boundaries and skipped updates.

Every test: sample_time = 1.0 s, setpoint = 50 (degC), fake clock starting at 0.
Only one gain is switched on per test so the expected value is easy to compute.
Clock values 1 - 2**-10, 1.0 and 1 + 2**-10 are exact in binary floating
point, so "just before" really is before and "exactly at" really is equal.
"""
import pytest
from simple_pid import PID


EPS = 2 ** -10  # 0.0009765625


class FakeClock:

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def set(self, t):
        self.now = float(t)


def test_initial_call_calculates_an_output():
    clock = FakeClock()
    pid = PID(Kp=2.0, Ki=0.0, Kd=0.0, setpoint=50.0, sample_time=1.0, time_fn=clock)

    out = pid(40.0)                         # error = 50 - 40 = 10 -> P = 2 * 10 = 20

    assert out == pytest.approx(20.0), "first call must compute, not return None"
    assert pid.components == pytest.approx((20.0, 0.0, 0.0))


def test_call_before_interval_returns_previous_output_and_keeps_components():
    clock = FakeClock()
    pid = PID(Kp=2.0, Ki=0.0, Kd=0.0, setpoint=50.0, sample_time=1.0, time_fn=clock)
    first = pid(40.0)                       # t = 0 -> 20
    components_before = pid.components

    clock.set(1.0 - EPS)                    # just before 1 s
    out = pid(30.0)                         # would give 40 if it recalculated

    assert out == first
    assert pid.components == components_before


def test_call_exactly_at_interval_triggers_calculation():
    clock = FakeClock()
    pid = PID(Kp=2.0, Ki=0.0, Kd=0.0, setpoint=50.0, sample_time=1.0, time_fn=clock)
    pid(40.0)                               # t = 0 -> 20

    clock.set(1.0)                          # exactly 1 s later
    out = pid(30.0)                         # error 20 -> P = 40

    assert out == pytest.approx(40.0)
    assert pid.components[0] == pytest.approx(40.0)


def test_call_just_after_interval_triggers_calculation():
    clock = FakeClock()
    pid = PID(Kp=2.0, Ki=0.0, Kd=0.0, setpoint=50.0, sample_time=1.0, time_fn=clock)
    pid(40.0)

    clock.set(1.0 + EPS)                    # just after 1 s
    out = pid(30.0)

    assert out == pytest.approx(40.0)


def test_next_interval_is_measured_from_last_calculation_not_last_call():
    # I only, Ki = 1, error 10: each real calculation adds 1 * 10 * dt.
    # If time were counted from the skipped call at 0.75, the call at 1.0
    clock = FakeClock()
    pid = PID(Kp=0.0, Ki=1.0, Kd=0.0, setpoint=50.0, sample_time=1.0, time_fn=clock)

    pid(40.0)                                           # t = 0    -> I ~ 0
    clock.set(0.75)
    assert pid(40.0) == pytest.approx(0.0)    # skipped
    clock.set(1.0)
    assert pid(40.0) == pytest.approx(10.0)   # 0 + 10
    clock.set(1.75)
    assert pid(40.0) == pytest.approx(10.0)    # skipped
    clock.set(2.0)
    assert pid(40.0) == pytest.approx(20.0)   # 10 + 10
    assert pid.components[1] == pytest.approx(20.0)


def test_measurement_from_skipped_update_is_not_used_for_derivative():
    # D only, Kd = 1. D = -Kd * (measurement - last measurement) / dt
    # t=0   : 40 -> D = 0
    # t=0.5 : 90 -> skipped (picked far away on purpose)
    # t=1.0 : 42 -> expected -(42 - 40) / 1 = -2
    # wrong: +48 if 90 was stored, -4 if dt came from the skipped call
    clock = FakeClock()
    pid = PID(Kp=0.0, Ki=0.0, Kd=1.0, setpoint=50.0, sample_time=1.0, time_fn=clock)

    assert pid(40.0) == pytest.approx(0.0)
    clock.set(0.5)
    assert pid(90.0) == pytest.approx(0.0)    # skipped

    clock.set(1.0)
    out = pid(42.0)

    assert pid.components[2] == pytest.approx(-2.0), (
        "derivative must use the last *calculated* measurement (40), "
        "not the one passed during the skipped update (90)")
    assert out == pytest.approx(-2.0)
