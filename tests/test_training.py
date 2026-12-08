"""Progress events used by the training pipeline and dashboard (no model fitting)."""
from flight_agent.progress import ProgressLog, Throttle, emit, read_events


def test_emit_without_callback_is_a_no_op():
    emit(None, "step", "x", done=1, total=2)          # must not raise


def test_progress_log_round_trip_and_partial_line(tmp_path):
    log = ProgressLog(tmp_path, "run1")
    log("run_start", None, stages=[])
    emit(log, "metric", "hmm_calibration", name="temper_logloss", w=0.25, value=1.07)
    log.close()
    with open(log.path, "a", encoding="utf-8") as fh:
        fh.write('{"kind": "step", "sta')                  # writer interrupted mid-line
    ev = read_events(log.path)
    assert [e["kind"] for e in ev] == ["run_start", "metric"] and ev[1]["value"] == 1.07


def test_throttle_always_reports_the_last_unit():
    seen = []
    tick = Throttle(lambda **e: seen.append(e), "stage", total=1000, every=60)
    for i in range(1, 1001):
        tick(i)
    assert seen[0]["done"] == 1 and seen[-1]["done"] == 1000 and len(seen) == 2
