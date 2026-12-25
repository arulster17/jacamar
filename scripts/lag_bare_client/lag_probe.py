# ---- lag_bare_client's records (option 3), put in front of the client's `__main__` line.
# No line of the client is changed: `_loop_lag`, `_rep` and `outcome` are wrapped. The lag
# sampler is the client's own; its `out` list also notes when each sample was taken.
# Per loop turn: two clock reads and two appends around `select`; per chunk: nothing (the
# chunks' times come from the records).
from array import array as _ll_array  # noqa: E402

_ll_lag_at = _ll_array("d")
_ll_lag_late = _ll_array("d")
_ll_begin = _ll_array("d")  # `select` returned: a turn's work begins
_ll_end = _ll_array("d")  # `select` is called: the turn before it has ended
_ll_marks: list = []
_ll_t0: list = []
_ll_real_loop_lag, _ll_real_rep, _ll_real_outcome = _loop_lag, _rep, outcome  # noqa: F821


class _LlOut:
    def __init__(self, out):
        self.out = out

    def append(self, v):
        self.out.append(v)
        _ll_lag_at.append(time.perf_counter())  # noqa: F821
        _ll_lag_late.append(v)


def _ll_mark():
    try:
        with open("/proc/self/schedstat") as f:
            wait_ns = int(f.read().split()[1])
    except OSError:
        wait_ns = None
    _ll_marks.append([time.perf_counter(), time.process_time(), wait_ns])  # noqa: F821


async def _loop_lag(t0, window, out):
    _ll_t0.append(t0)
    loop = asyncio.get_running_loop()  # noqa: F821
    for at in window:
        loop.call_later(t0 + at - time.perf_counter(), _ll_mark)  # noqa: F821
    await _ll_real_loop_lag(t0, window, _LlOut(out))


async def _rep(d, run, port):
    selector = asyncio.get_running_loop()._selector  # noqa: F821
    real, now, begin, end = selector.select, time.perf_counter, _ll_begin.append, _ll_end.append  # noqa: F821

    def select(timeout=None):
        end(now())
        events = real(timeout)
        begin(now())
        return events

    selector.select = select
    return await _ll_real_rep(d, run, port)


def outcome(d, ran, cpu):
    out = _ll_real_outcome(d, ran, cpu)
    t0 = _ll_t0[0]

    def us(values):
        return [round((v - t0) * 1e6) for v in values]

    # Turn i: from begin[i] to end[i + 1].
    turns = [(b, e) for b, e in zip(_ll_begin, _ll_end[1:]) if b >= t0]  # noqa: B905
    chunks = []
    for r in ran["records"]:
        if r.first_token_at_s is None:
            continue
        chunks.append(
            [
                r.request_id,
                round(r.sent_at_s * 1e6),
                round(r.first_token_at_s * 1e6),
                [round(g * 1e6) for g in r.itl_s],
            ]
        )
    out["lag_look"] = {
        "t0_monotonic": t0 + time.monotonic() - time.perf_counter(),  # noqa: F821
        "t0_perf": t0,
        "lag_at_us": us(_ll_lag_at),
        "lag_late_us": [round(v * 1e6) for v in _ll_lag_late],
        "turn_begin_us": us(b for b, _ in turns),
        "turn_us": [round((e - b) * 1e6) for b, e in turns],
        "marks": _ll_marks,  # at the window's two ends: perf_counter, process CPU s, CPU wait ns
        "chunks": chunks,  # per request: id, sent, first token (us from t0), the later gaps
    }
    return out


