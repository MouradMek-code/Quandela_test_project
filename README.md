# simple-pid – QA tests

Automated tests for the `PID` class of [simple-pid](https://github.com/m-lundberg/simple-pid) (version 2.0.1).

## Install and run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -v
```

## What is tested

```
tests/
  test_sample_interval.py       scenario 1 – sample time boundaries and skipped updates
  test_integral_saturation.py   scenario 2 – integral saturation and recovery
```

**How time is handled:** each test passes a small `FakeClock` to the PID with `time_fn=`. Time only moves when the test calls `clock.set(...)`, so the results are the same on every run. For "just before" and "just after" 1 s, I use 1 ± 2⁻¹⁰, which is exact in binary, so there's no rounding doubt at the boundary.

**One gain per test:** I switch on only the term I'm checking (P, I or D). That way the expected value is a simple hand calculation, written in a comment next to each assert.
