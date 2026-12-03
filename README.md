## Install and run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -v
```

```
tests/
  test_sample_interval.py       Scenario 1
  test_integral_saturation.py   Scenario 2
```

## Approach

- Only the public API is used: the value returned by `pid(...)`, `pid.components` and `pid.output_limits`.
- Each test switches on a single gain (P, I or D), so the expected value is a simple hand calculation, written in a comment next to the assert.
- "Just before" and "just after" 1 s use 1 − 2⁻¹⁰ and 1 + 2⁻¹⁰. Both are exact in binary, so the boundary tests check the logic and not a rounding error.

---

## Scenario 1 – Sample interval boundaries and skipped updates

**Setup for every test:** `sample_time = 1 s`, `setpoint = 50`, fake clock starting at 0.

### Test 1 – An initial call can calculate an output
- **Acceptance criteria:** the very first call gives an output right away, without waiting for the sample time.
- **Steps:** Kp = 2, Ki = 0, Kd = 0. At t = 0, call the PID with 40.
- **Expected:** error = 50 − 40 = 10, so P = 2 × 10 = 20. Output = 20, components = (20, 0, 0).
- **Bug if:** the output is `None`, or −20 (error sign flipped).

### Test 2 – A call before the interval returns the previous output
- **Acceptance criteria:** before 1 s has passed, the PID doesn't recalculate and its internal state doesn't change.
- **Steps:** Kp = 2. At t = 0 send 40, and the output is 20. Move the clock to just before 1 s and send 30.
- **Expected:** the output is still 20, and the components are still (20, 0, 0).
- **Bug if:** the output is 40 (recalculated too early), or the components changed even though the output didn't.

### Test 3 – A call exactly at the interval triggers a calculation
- **Acceptance criteria:** when exactly 1 s has passed, a new output is calculated.
- **Steps:** Kp = 2. At t = 0 send 40 (output 20). Move the clock to exactly 1.0 and send 30.
- **Expected:** error = 50 − 30 = 20, so the output is 40 and P = 40.
- **Bug if:** the output is still 20. That means the check is `<=` instead of `<`, the classic boundary mistake.

### Test 4 – A call just after the interval triggers a calculation
- **Acceptance criteria:** just after 1 s, a new output is calculated.
- **Steps:** same as test 3, but at t = 1 + 2⁻¹⁰.
- **Expected:** the output is 40.
- **Bug if:** the output is still 20.

### Test 5 – The next interval is counted from the last calculation
- **Acceptance criteria:** the next second starts from the last real calculation, not from the last call.
- **Steps:** Ki = 1 only, always send 40 (error 10). Each real calculation adds 1 × 10 × dt. Call at t = 0, 0.75, 1.0, 1.75 and 2.0.
- **Expected:** 0, 0 (skipped), 10, 10 (skipped), 20.
- **Bug if:** the call at t = 1.0 gives 0 or 2.5. That means the timer restarted on the skipped call at 0.75 and only saw 0.25 s.

### Test 6 – A skipped measurement is not used for D
- **Acceptance criteria:** a value sent during a skipped call doesn't become the reference for the derivative.
- **Steps:** Kd = 1 only.
  - t = 0: send 40, D = 0 (no history yet)
  - t = 0.5: send 90, skipped. I chose 90 on purpose, far from the other values, so a mix-up is obvious.
  - t = 1.0: send 42
- **Expected:** D = −(42 − 40) / 1 = −2, output = −2.
- **Bug if:** D = +48 (the 90 was stored as the last measurement), or D = −4 (dt was counted from the skipped call).

**What this adds beyond the upstream tests:** the existing `test_sample_time` only checks that a second call returns the same value. It doesn't check the exact boundary, the components, where the next interval starts, or the derivative history.

---

## Scenario 2 – Integral saturation and recovery

**Setup:** integral only (Ki = 1, Kp = 0, Kd = 0), output limits −10 / +10, `sample_time = 1 s`, `setpoint = 50`. The clock moves 1 s between calculations, so each update adds exactly 1 × error to the integral.

### Test 1 – The integral stops at the upper limit
- **Acceptance criteria:** with a constant error, the integral grows and then stops exactly at the limit. The integral itself is limited, not just the output.
- **Steps:** send 46 (error +4) for 6 updates, at t = 1 to 6.
- **Expected:** integral and output = 4, 8, 10, 10, 10, 10.
- **Bug if:** components show 12, 16, 20, 24. The integral would be growing behind the scenes while the output shows 10 (hidden windup).

### Test 2 – A skipped call during saturation changes nothing
- **Acceptance criteria:** reversing the error has no effect until the next real calculation.
- **Steps:** half a second later (t = 6.5), send 51 (error −1).
- **Expected:** the output is still 10, and the integral is still 10.
- **Bug if:** the integral already moved, so the skipped call changed the state.

### Test 3 – Recovery starts on the next eligible update
- **Acceptance criteria:** once the error is reversed, the integral leaves the limit straight away.
- **Steps:** keep sending 51 (error −1) at t = 7, 8 and 9.
- **Expected:** integral and output = 9, 8, 7.
- **Bug if:** the output stays at 10. With hidden windup, the internal integral would be 24, so recovery would go 23, 22, 21 and the output would be stuck at 10 for about 14 seconds. On a real heater, that means overheating well past the target.

This is the key check: **9 instead of 10 on the first recovery step** proves the integral itself is limited, not just the returned output.

### Test 4 – Same for the lower limit
- **Acceptance criteria:** anti-windup also works on the negative side.
- **Steps:** the same test mirrored. Send 54 (error −4) for 6 updates, then a skipped call, then send 49 (error +1) for 3 updates.
- **Expected:** −4, −8, −10, −10, −10, −10, then −10 on the skipped call, then −9, −8, −7.
- **Bug if:** the lower side doesn't clamp, or it stays stuck at −10.

In the code, tests 1 to 4 are one parametrized test run twice: `upper` and `lower`.

### Test 5 – Long saturation
- **Acceptance criteria:** even after a long time at the limit, the integral never goes past it and still recovers immediately.
- **Steps:** send a huge error (+100) for 50 updates and check the integral after each one. Then send 51 (error −1).
- **Expected:** the integral is always ≤ 10 and ends at exactly 10. The first recovery value is 9.
- **Bug if:** the integral ever goes over 10, or the first recovery value isn't 9. A hidden integral would reach 5000 and never recover in practice.

**What this adds beyond the upstream tests:** the existing `test_output_limits` only checks that the output stays within the range. It never looks at the integral itself or at recovery, so it would still pass with hidden windup.

---

## Scenario 3 – Changing output limits while running
 
