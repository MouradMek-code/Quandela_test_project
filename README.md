# simple-pid – QA tests

Automated tests for the `PID` class of [simple-pid](https://github.com/m-lundberg/simple-pid) (version 2.0.1).

## Install and run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -v
```

Expected result: **9 passed**, in under a second. No `sleep()` and no hardware.

## What is tested

```
tests/
  test_sample_interval.py       scenario 1 – sample time boundaries and skipped updates
  test_integral_saturation.py   scenario 2 – integral saturation and recovery
```

**How time is handled:** each test passes a small `FakeClock` to the PID with `time_fn=`. Time only moves when the test calls `clock.set(...)`, so the results are the same on every run. For "just before" and "just after" 1 s, I use 1 ± 2⁻¹⁰, which is exact in binary, so there's no rounding doubt at the boundary.

**One gain per test:** I switch on only the term I'm checking (P, I or D). That way the expected value is a simple hand calculation, written in a comment next to each assert.

### Scenario 1 – sample interval (sample_time = 1 s, setpoint 50)

| Test | Expected | Bug it catches |
|---|---|---|
| first call, Kp = 2, measurement 40 | 20 (2 × 10) | first call returns None |
| call just before 1 s with 30 | still 20, components unchanged | recalculating too early |
| call exactly at 1 s with 30 | 40 (2 × 20) | `<=` instead of `<` at the boundary |
| call just after 1 s | 40 | – |
| Ki = 1, calls at 0, 0.75, 1, 1.75, 2 | 0, 0, 10, 10, 20 | timer restarted on a skipped call |
| Kd = 1: 40, then 90 (skipped), then 42 | D = −2 | +48 if the skipped 90 was stored, −4 if dt was wrong |

### Scenario 2 – integral saturation (Ki = 1, limits −10 / +10)

| Step | Expected integral and output |
|---|---|
| error +4 for 6 updates | 4, 8, 10, 10, 10, 10 |
| error −1, half a step later (skipped) | 10 |
| error −1 for 3 updates | 9, 8, 7 |
| same, mirrored on the lower limit | −4 … −10, then −9, −8, −7 |
| error +100 for 50 updates, then −1 | never above 10, then 9 |

The key check is **9 on the first recovery step**. If only the output were clamped, the hidden integral would be 24 and the output would stay stuck at 10.

## Findings

- The first `dt` is measured from when the PID is created, not from the first call. Calling `reset()` just before starting the loop avoids a large first integral step.
- If `time_fn` is changed on an existing PID (as the user guide shows), the first `dt` mixes two clocks and can be negative. Calling `reset()` after changing it fixes this.

## AI assistance

I used an AI assistant (Claude) to help draft parts of the tests and this README. I checked every expected value by hand and ran the tests myself.
"# Quandela_test_project" 
