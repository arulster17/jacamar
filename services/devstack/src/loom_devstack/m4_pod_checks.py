"""Piped into the poolmgr container by `loom-m4-acceptance`'s pod items (`m4_items_pod`:
C7, C9, C12, C13, C14, C16, C18) through `PoolmgrExec.module`, never run on the driver's
side (docs/phase1-m4-spec.md §7 "Secrets"). The container holds the manager's SSH key,
the pods' pinned host keys, its client certificate, the pool hashes' pod tokens, the
RunPod key and the lease writer's credentials; this script uses them there and prints
one JSON object of what is not secret: counts, ids, times, sizes, booleans, metric names.

    python - pod-ssh          # M4_DATA {pod_id, host, port, script, timeout_s}: the script
                              # on the pod (`bash -s`, the script on stdin) -> {rc, stdout}
    python - pod-sshd         # M4_DATA {pod_id, host, port}: C14's authorized_keys and
                              # sshd_config, and a throwaway key's login (exit 255)
    python - proxy-metrics    # M4_DATA {model, pod_id}: the engine's metric names through
                              # the proxy (mTLS, the pod token from the pool hash)
    python - poolmgr-metrics  # M4_DATA [names]: the manager's own samples of those names
    python - lease-record     # M4_DATA {pod_id}: serving/leases/<pod id> (lease_until, ...)
    python - lease-prefix     # the keys under serving/leases/
                              # (both: an S3 failure is {"error": <its code>}, never its
                              # message, which names the bucket and the account id)
    python - gpu-runtime      # M4_DATA {pod_id}: RunPod GraphQL runtime.gpus (C9)
    python - pod-clock        # M4_DATA {pod_id, host, port}: the pod's clock against the
                              # box's over one SSH session (C15): theta_lo, theta_hi
    python - pod-logs         # M4_DATA {pod_id, host, port, label, timeout_s}: the pod's
                              # engine log, proxy log and sampler files into the box's pod-log
                              # archive (`loom_poolmgr.podlogs`, M4 decision D2) -> the
                              # files written (name, bytes, sha256) and the problems
    python - pod-bare <run id>       # M4_DATA {pod_id, host, port, stdin_b64, timeout_s,
                              # stop_grace_s}: C10's bare arm (`m4_c10_bare`): the given
                              # stdin to the pod's `bash -s` over one SSH session whose
                              # stdin stays open (the program's lifeline) until the run's
                              # end line -> {rc, ended, stdout, cut, stderr_tail}
    python - pod-bare-stop <run id>  # M4_DATA {pod_id, host, port, stdin_b64, timeout_s}:
                              # SIGTERM to this container's `pod-bare <run id>` (its SSH
                              # session's stdin closes: the pod's program stops), then the
                              # given stop program on the pod (`c10-bare-stop <run id>`)
    python - bare-window      # M4_DATA {pod_id, host, port, window, signs_until,
                              # timeout_s}: the compile guard's and the pod sampler's
                              # lines around a bare window (pod clock): whether they cover
                              # it, and the compile and stall signs in it and up to
                              # signs_until (the window's end +
                              # `m4_c10_judge.BARE_SIGN_LATENCY_S`; required)
                              # (`loom_poolmgr.podlogs.compiles_after`)

The pod scripts the driver sends print only what the items record (counts, sizes,
versions, modes, epochs): their stdout comes back whole, their stderr as a short tail.
The SSH connection pins the host key the manager accepted when it bootstrapped the pod
(`StrictHostKeyChecking=yes` on its per-pod known_hosts): the driver never trusts a key
on first use. The pod token, the pool hash, keys and credentials never leave this
process. Standard library plus what the poolmgr image has (`loom_bench`, `httpx`,
`redis`, `boto3`, `pydantic`).
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import importlib
import itertools
import json
import os
import re
import shlex
import shutil
import signal
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

M4_DATA: Any  # defined by the driver above this text (m4_session.with_data)

LEASE_PREFIX = "serving/leases/"  # loom_poolmgr.leases.LEASE_PREFIX
TOKEN_HEADER = "X-Loom-Pod-Token"  # loom_poolmgr.health.TOKEN_HEADER
STDOUT_MAX = 512_000
STDERR_TAIL = 300
POD_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
SAMPLE_RE = re.compile(
    r"^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)(?P<labels>\{[^}]*\})?\s+(?P<value>\S+)"
)
LABEL_RE = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')
SSHD_KEYS = (
    "PasswordAuthentication",
    "AllowUsers",
    "PubkeyAuthentication",
    "PermitRootLogin",
    "AuthorizedKeysFile",
    "KbdInteractiveAuthentication",
)
# C14's pod side: the authorized key blobs (public keys, compared here and never
# printed), the sshd_config lines C14 reads, and whether sshd runs with that file.
SSHD_SCRIPT = r"""
set -u
f=/root/.ssh/authorized_keys
if [ -f "$f" ]; then
  echo "keys $(grep -c . "$f" 2>/dev/null || true)"
  awk 'NF {print "keyblob " $2}' "$f" 2>/dev/null || true
else
  echo "keys missing"
fi
names='PasswordAuthentication|AllowUsers|PubkeyAuthentication|PermitRootLogin'
names="$names|AuthorizedKeysFile|KbdInteractiveAuthentication"
grep -E "^[[:space:]]*($names)[[:space:]]" /var/lib/loom/sshd_config 2>/dev/null \
  | sed 's/^[[:space:]]*/cfg /' || true
n=0
for p in /proc/[0-9]*; do
  if tr '\0' ' ' <"$p/cmdline" 2>/dev/null | grep -q '[s]shd.*-f /var/lib/loom/sshd_config'; then
    n=$((n + 1))
  fi
done
echo "sshd_procs $n"
"""


def check_pod_id(pod_id: object) -> str:
    """A pod id is also a file name here (its known_hosts): no path in it."""
    if not isinstance(pod_id, str) or not POD_ID_RE.match(pod_id):
        raise SystemExit(f"m4_pod_checks: bad pod id {pod_id!r}")
    return pod_id


def strict_argv(argv: list[str]) -> list[str]:
    """`ssh_argv` with the pinned host key required (never accept a new one)."""
    out = [
        "StrictHostKeyChecking=yes" if a == "StrictHostKeyChecking=accept-new" else a for a in argv
    ]
    if "StrictHostKeyChecking=yes" not in out:
        raise SystemExit("m4_pod_checks: ssh argv has no StrictHostKeyChecking option")
    return out


def known_hosts_of(pod_id: str) -> Path:
    """The manager's per-pod known_hosts (`SshIdentity.known_hosts`, under
    `$LOOM_POOLMGR_STATE_DIR/known_hosts`)."""
    state = os.environ.get("LOOM_POOLMGR_STATE_DIR") or ""
    if not state:
        raise SystemExit("m4_pod_checks: LOOM_POOLMGR_STATE_DIR is not set")
    return Path(state) / "known_hosts" / f"{check_pod_id(pod_id)}.known_hosts"


def manager_key() -> Path:
    key = os.environ.get("LOOM_POOLMGR_SSH_KEY") or ""
    if not key:
        raise SystemExit("m4_pod_checks: LOOM_POOLMGR_SSH_KEY is not set")
    return Path(key)


def ssh(
    data: dict[str, Any],
    script: str,
    *,
    key: Path | None = None,
    known_hosts: Path | None = None,
    timeout_s: float = 60,
    max_stdout: int = STDOUT_MAX,
) -> dict[str, Any]:
    """`script` on the pod as root (`bash -s`); exit 255 = no connection or refused. Its
    stdout is cut at `max_stdout` characters, silently (a caller that must know asks for
    one character more than it keeps, as `bare_window` does)."""
    from loom_bench.providers.runpod_ssh import SshTarget, ssh_argv

    pod_id = check_pod_id(data.get("pod_id"))
    target = SshTarget(
        host=str(data["host"]),
        port=int(data["port"]),
        key_path=key or manager_key(),
        known_hosts=known_hosts or known_hosts_of(pod_id),
    )
    argv = strict_argv(ssh_argv(target))
    try:
        r = subprocess.run(argv, input=script, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return {"rc": None, "stdout": "", "stderr_tail": f"timed out after {timeout_s:.0f} s"}
    return {
        "rc": r.returncode,
        "stdout": r.stdout[:max_stdout],
        "stderr_tail": r.stderr[-STDERR_TAIL:],
    }


def key_blob(line: str) -> str:
    """The base64 blob of an OpenSSH public key line (`type blob [comment]`)."""
    parts = line.split()
    return parts[1] if len(parts) >= 2 else ""


def sshd_summary(stdout: str, manager_blob: str) -> dict[str, Any]:
    """C14's facts from `SSHD_SCRIPT`'s output: key counts (the blobs are compared with
    the manager's here and dropped), the sshd_config values, sshd's processes."""
    blobs: list[str] = []
    config: dict[str, str] = {}
    out: dict[str, Any] = {"authorized_keys": None, "sshd_procs": None}
    for line in stdout.splitlines():
        head, _, rest = line.partition(" ")
        if head == "keys":
            out["authorized_keys"] = int(rest) if rest.isdigit() else None
        elif head == "keyblob":
            blobs.append(rest.strip())
        elif head == "cfg":
            name, _, value = rest.strip().partition(" ")
            if name in SSHD_KEYS and name not in config:  # sshd takes the first value
                config[name] = value.strip()
        elif head == "sshd_procs" and rest.strip().isdigit():
            out["sshd_procs"] = int(rest.strip())
    out["manager_key"] = bool(manager_blob) and manager_blob in blobs
    out["other_keys"] = sum(1 for b in blobs if b != manager_blob)
    out["config"] = config
    return out


def throwaway_login(data: dict[str, Any]) -> dict[str, Any]:
    """A fresh ed25519 key the pod never saw, against a copy of the pinned known_hosts:
    the login must be refused (ssh exit 255). The key is deleted with its directory."""
    tmp = Path(tempfile.mkdtemp(prefix="m4-throwaway-"))
    try:
        os.chmod(tmp, 0o700)
        key = tmp / "id_ed25519"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "m4-throwaway", "-f", str(key)],
            check=True,
            capture_output=True,
            timeout=30,
        )
        known = tmp / "known_hosts"
        shutil.copyfile(known_hosts_of(str(data["pod_id"])), known)
        r = ssh(data, "true\n", key=key, known_hosts=known, timeout_s=60)
        return {"rc": r["rc"], "stderr_tail": r["stderr_tail"]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pod_sshd(data: dict[str, Any]) -> dict[str, Any]:
    r = ssh(data, SSHD_SCRIPT, timeout_s=60)
    pub = manager_key().with_name(manager_key().name + ".pub")
    blob = key_blob(pub.read_text()) if pub.is_file() else ""
    out = {"rc": r["rc"], "stderr_tail": r["stderr_tail"] if r["rc"] != 0 else ""}
    out.update(sshd_summary(r["stdout"], blob))
    tw = throwaway_login(data)
    out["throwaway_rc"] = tw["rc"]
    out["throwaway_stderr_tail"] = tw["stderr_tail"]
    return out


def metric_names(text: str) -> list[str]:
    """Every sample name and `# TYPE` family name in Prometheus text, sorted."""
    names: set[str] = set()
    for line in text.splitlines():
        if line.startswith("# TYPE "):
            parts = line.split()
            if len(parts) >= 3:
                names.add(parts[2])
            continue
        if not line or line.startswith("#"):
            continue
        m = SAMPLE_RE.match(line)
        if m is not None:
            names.add(m.group("name"))
    return sorted(names)


def samples(text: str, names: list[str]) -> list[list[Any]]:
    """[name, labels, value] of each sample whose name is one of `names`."""
    want = set(names)
    out: list[list[Any]] = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        m = SAMPLE_RE.match(line)
        if m is None or m.group("name") not in want:
            continue
        try:
            value = float(m.group("value"))
        except ValueError:
            continue
        labels = dict(LABEL_RE.findall(m.group("labels") or ""))
        out.append([m.group("name"), labels, value])
    return out


def pool_replica(model: str, pod_id: str) -> dict[str, Any] | None:
    """The replica `pod_id` in `loom:pool:<model>` (it holds the pod token)."""
    import redis

    client = redis.Redis.from_url(os.environ.get("LOOM_REDIS_URL") or "redis://redis:6379/0")
    try:
        raw: Any = client.hget(f"loom:pool:{model}", "replicas")
    finally:
        client.close()
    if not raw:
        return None
    for rep in json.loads(raw):
        if isinstance(rep, dict) and rep.get("id") == pod_id:
            return rep
    return None


def client_tls() -> ssl.SSLContext:
    """The manager's client TLS (`Pki.client_ssl_context`): TLS 1.3, the trust bundle
    (else the pod CA) as the only roots, the manager's client certificate."""
    bundle = (os.environ.get("LOOM_POOLMGR_CA_BUNDLE") or "").strip()
    if bundle and not os.path.isfile(bundle):
        bundle = ""  # compose names the path whether or not a rollover wrote it
    ca = bundle or os.environ.get("LOOM_POOLMGR_CA_CERT") or ""
    cert = os.environ.get("LOOM_POOLMGR_CLIENT_CERT") or ""
    key = os.environ.get("LOOM_POOLMGR_CLIENT_KEY") or ""
    if not (ca and cert and key):
        raise SystemExit("m4_pod_checks: the manager's CA or client certificate is not set")
    ctx = ssl.create_default_context(cafile=ca)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(cert, key)
    return ctx


def proxy_metrics(data: dict[str, Any]) -> dict[str, Any]:
    import httpx

    pod_id = check_pod_id(data.get("pod_id"))
    rep = pool_replica(str(data["model"]), pod_id)
    if rep is None:
        return {"ok": False, "error": f"no replica {pod_id} in the pool of {data['model']}"}
    with httpx.Client(verify=client_tls(), timeout=20, trust_env=False) as http:
        r = http.get(
            str(rep["url"]) + "/metrics",
            headers={TOKEN_HEADER: str(rep["token"])},
            extensions={"sni_hostname": str(rep["server_name"])},
        )
    if r.status_code != 200:
        return {"ok": False, "status": r.status_code, "error": "GET /metrics was not 200"}
    return {"ok": True, "status": 200, "names": metric_names(r.text)}


def poolmgr_metrics(names: list[str]) -> dict[str, Any]:
    import httpx

    port = int(os.environ.get("LOOM_POOLMGR_METRICS_PORT") or 9102)
    text = httpx.get(f"http://127.0.0.1:{port}/metrics", timeout=10, trust_env=False).text
    return {"samples": samples(text, list(names))}


def _s3() -> tuple[Any, str] | None:
    bucket = os.environ.get("LOOM_POOLMGR_LEASE_BUCKET") or ""
    if not bucket or not os.environ.get("AWS_SHARED_CREDENTIALS_FILE"):
        return None
    boto3 = importlib.import_module("boto3")
    return boto3.client("s3"), bucket


def s3_error(e: BaseException) -> str:
    """What a failed S3 call reports: the ClientError's code (`AccessDenied`), else the
    exception's type. Never its message: that names the bucket
    (`loom-platform-leases-<account id>`) and the caller's ARN with the account id."""
    resp = getattr(e, "response", None)
    if isinstance(resp, dict):
        code = (resp.get("Error") or {}).get("Code")
        if code:
            return str(code)
    return type(e).__name__


def lease_record(data: dict[str, Any]) -> dict[str, Any]:
    """serving/leases/<pod id>. Whether it exists comes from a list of that exact key:
    the writer's ListBucket is granted on the lease prefix only (`s3:prefix`,
    infra/aws/platform/iam.tf), so a get of a missing key may answer 403 AccessDenied
    rather than 404, and "missing" and "refused" must not look alike (C15's "record gone").
    A failed call gives {"available": true, "error": <code>}."""
    pod_id = check_pod_id(data.get("pod_id"))
    s3 = _s3()
    if s3 is None:
        return {"available": False}
    client, bucket = s3
    key = LEASE_PREFIX + pod_id
    try:
        page = client.list_objects_v2(Bucket=bucket, Prefix=key)
        if not any(o.get("Key") == key for o in page.get("Contents") or []):
            return {"available": True, "exists": False}
        out = client.get_object(Bucket=bucket, Key=key)
    except Exception as e:
        if s3_error(e) == "NoSuchKey":  # deleted between the list and the get
            return {"available": True, "exists": False}
        return {"available": True, "error": s3_error(e)}
    doc = json.loads(out["Body"].read())
    modified = out.get("LastModified")
    return {
        "available": True,
        "exists": True,
        "lease_until": doc.get("lease_until"),
        "written_at": doc.get("written_at"),
        "last_modified": modified.isoformat() if modified is not None else None,
    }


def lease_prefix() -> dict[str, Any]:
    s3 = _s3()
    if s3 is None:
        return {"available": False}
    client, bucket = s3
    keys: list[str] = []
    token: str | None = None
    while True:
        kw: dict[str, Any] = {"Bucket": bucket, "Prefix": LEASE_PREFIX}
        if token:
            kw["ContinuationToken"] = token
        try:
            page = client.list_objects_v2(**kw)
        except Exception as e:  # its code only (see `s3_error`)
            return {"available": True, "error": s3_error(e)}
        keys += [str(o["Key"]) for o in page.get("Contents") or []]
        token = page.get("NextContinuationToken")
        if not page.get("IsTruncated") or not token:
            break
    return {"available": True, "keys": sorted(keys)}


GPU_RUNTIME_QUERY = (
    "query Pod($podId: String!) { pod(input: {podId: $podId}) { id runtime {"
    " uptimeInSeconds gpus { id gpuUtilPercent memoryUtilPercent } } } }"
)


def gpu_runtime(data: dict[str, Any]) -> dict[str, Any]:
    """C9's API half: `runtime.gpus[]` of the pod. Fields that do not exist (a GraphQL
    error) are reported as not available, with the error (the key is redacted)."""
    pod_id = check_pod_id(data.get("pod_id"))
    key = os.environ.get("RUNPOD_API_KEY") or ""
    if not key:
        return {"available": False, "error": "RUNPOD_API_KEY is not set"}
    from pydantic import SecretStr

    from loom_bench.providers.runpod_api import RunpodApi, RunpodApiError

    try:
        with RunpodApi(SecretStr(key), user_agent="loom-m4-acceptance") as api:
            d = api.graphql(GPU_RUNTIME_QUERY, {"podId": pod_id})
    except RunpodApiError as e:
        return {"available": False, "error": str(e)[:300]}
    runtime = (d.get("pod") or {}).get("runtime") or {}
    gpus = runtime.get("gpus")
    if not isinstance(gpus, list):
        return {"available": True, "gpus": [], "runtime": bool(runtime)}
    return {
        "available": True,
        "runtime": True,
        "gpus": [
            {
                "gpu_util_percent": g.get("gpuUtilPercent"),
                "memory_util_percent": g.get("memoryUtilPercent"),
            }
            for g in gpus
            if isinstance(g, dict)
        ],
    }


# C15's clock offset: one SSH session whose script prints the pod's clock each time it
# reads a line; the box timestamps each request (t1) and answer (t2). The pod printed at
# some box time in [t1, t2], so theta = pod - box lies in [p - t2, p - t1]; the round with
# the smallest t2 - t1 bounds it tightest.
CLOCK_SCRIPT = "while IFS= read -r _; do date +%s.%N; done\n"
CLOCK_ROUNDS = 6
CLOCK_ROUND_TIMEOUT_S = 10.0


def clock_offset(rounds: list[tuple[float, float, float]]) -> dict[str, Any]:
    """(t1, t2, p) per round (box send time, box answer time, the pod's clock, all epoch
    seconds) -> the tightest bound on theta = pod clock - box clock."""
    good = [(t1, t2, p) for t1, t2, p in rounds if t2 >= t1]
    if not good:
        return {"measured": False, "rounds": len(rounds)}
    t1, t2, p = min(good, key=lambda r: r[1] - r[0])
    return {
        "measured": True,
        "rounds": len(rounds),
        "theta_lo": round(p - t2, 6),
        "theta_hi": round(p - t1, 6),
        "rtt_ms": round((t2 - t1) * 1000, 3),
    }


def pod_clock(data: dict[str, Any]) -> dict[str, Any]:
    """`CLOCK_ROUNDS` request/answer rounds over one pinned SSH session (`bash -s` reads the
    script, then its loop reads the rest of stdin line by line)."""
    import select
    import time

    from loom_bench.providers.runpod_ssh import SshTarget, ssh_argv

    pod_id = check_pod_id(data.get("pod_id"))
    target = SshTarget(
        host=str(data["host"]),
        port=int(data["port"]),
        key_path=manager_key(),
        known_hosts=known_hosts_of(pod_id),
    )
    argv = strict_argv(ssh_argv(target))
    proc = subprocess.Popen(
        argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    assert proc.stdin is not None and proc.stdout is not None
    rounds: list[tuple[float, float, float]] = []
    error = None
    try:
        proc.stdin.write(CLOCK_SCRIPT.encode())
        proc.stdin.flush()
        buf = b""
        for _ in range(CLOCK_ROUNDS):
            t1 = time.time()
            proc.stdin.write(b"x\n")
            proc.stdin.flush()
            while b"\n" not in buf:
                ready, _, _ = select.select([proc.stdout], [], [], CLOCK_ROUND_TIMEOUT_S)
                if not ready:
                    raise TimeoutError("no answer from the pod's clock")
                chunk = os.read(proc.stdout.fileno(), 4096)
                if not chunk:
                    raise EOFError("the SSH session ended")
                buf += chunk
            t2 = time.time()
            line, buf = buf.split(b"\n", 1)
            rounds.append((t1, t2, float(line.decode().strip())))
    except (OSError, ValueError, TimeoutError, EOFError) as e:
        error = type(e).__name__
    finally:
        with contextlib.suppress(OSError):
            proc.stdin.close()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
    out = clock_offset(rounds)
    if error is not None:
        out.update(measured=False, error=error)
    return out


# `pod-logs`: the fetch's whole output is read here (gzip'd, base64'd: a few MB), never
# printed; only the archived files' names, sizes and hashes leave the container.
POD_LOGS_STDOUT_MAX = 256 * 1024 * 1024
POD_LOG_LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")


def pod_logs(data: dict[str, Any]) -> dict[str, Any]:
    """M4 decision D2 (2026-12-09): the pod's logs into the manager's pod-log archive
    (`$LOOM_POOLMGR_STATE_DIR/pod-logs`, on the box `/var/lib/loom/poolmgr/pod-logs`),
    named `<UTC time>Z-<pod id>-m4-<label><suffix>`, by the manager's own fetch script
    and archive writer (`loom_poolmgr.podlogs`), so the driver's copies and the manager's
    look alike."""
    pod_id = check_pod_id(data.get("pod_id"))
    label = str(data.get("label") or "")
    if not POD_LOG_LABEL_RE.match(label):
        raise SystemExit(f"m4_pod_checks: bad label {label!r}")
    state = os.environ.get("LOOM_POOLMGR_STATE_DIR") or ""
    if not state:
        raise SystemExit("m4_pod_checks: LOOM_POOLMGR_STATE_DIR is not set")
    podlogs = importlib.import_module("loom_poolmgr.podlogs")
    timeout_s = float(data.get("timeout_s") or 120)
    r = ssh(data, podlogs.FETCH_SCRIPT, timeout_s=timeout_s, max_stdout=POD_LOGS_STDOUT_MAX)
    out: dict[str, Any] = {"rc": r["rc"], "files": [], "problems": []}
    if r["rc"] != 0:
        out["stderr_tail"] = r["stderr_tail"]
        return out
    written, problems = podlogs.archive_fetched(
        Path(state) / "pod-logs",
        pod_id,
        r["stdout"],
        why=f"the M4 driver's copy at {label}",
        label=f"m4-{label}",
    )
    for p in written:
        body = p.read_bytes()
        out["files"].append(
            {"name": p.name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        )
    out["problems"] = problems
    return out


# ---------------------------------------------------------------------------- C10's bare arm

# `m4_c10_bare`'s markers and run-id rule, copied (this script is piped alone and imports
# nothing of the driver's; test_devstack_m4_load_c10_bare.py checks they stay equal).
BARE_END = "LOOM-C10-BARE-END"
BARE_RUN_ID_RE = re.compile(r"^[a-z0-9-]{8,64}$")
# The SSH session's whole stdout is held here and returned in the JSON line: the result
# block of a repetition (gzip, base64) is a few hundred kB; past this it is cut (`cut`), a
# test-client fault the driver records, never read around.
BARE_STDOUT_MAX = 64 * 1024 * 1024
# After the session's stdin is closed (its end, a stop, the timeout), the SSH client gets
# this long to end before it is killed: the pod's program stops at once on its lifeline
# and prints its stopped result.
BARE_STOP_GRACE_S = 20.0
BARE_READ_JOIN_S = 5.0
BARE_POLL_S = 0.2


def check_run_id(run_id: object) -> str:
    if not isinstance(run_id, str) or not BARE_RUN_ID_RE.match(run_id):
        raise SystemExit(f"m4_pod_checks: bad run id {run_id!r}")
    return run_id


def held_session(
    argv: Sequence[str],
    stdin: bytes,
    end_line: str,
    timeout_s: float,
    *,
    stop: threading.Event | None = None,
    grace_s: float = BARE_STOP_GRACE_S,
    max_stdout: int = BARE_STDOUT_MAX,
) -> dict[str, Any]:
    """`argv` (the SSH client) with `stdin` written and then kept OPEN, the bare program's
    lifeline, until its stdout holds the line `end_line` ("end"), it ends ("eof"), `stop`
    is set ("stopped") or `timeout_s` passes ("timeout"). Then its stdin is closed (a pod
    program still running stops at once), and after `grace_s` the client is killed. The
    stdout comes back whole up to `max_stdout` bytes (`cut` past it), the stderr as a
    short tail. Never raises on what the session does."""
    proc = subprocess.Popen(
        list(argv), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    assert proc.stdin is not None and proc.stdout is not None and proc.stderr is not None
    chunks: list[bytes] = []
    size = [0]
    cut = [False]
    err = bytearray()
    found = threading.Event()
    eof = threading.Event()
    end = end_line.encode()

    def read_out() -> None:
        assert proc.stdout is not None
        try:
            for line in iter(proc.stdout.readline, b""):
                if size[0] + len(line) <= max_stdout:
                    chunks.append(line)
                    size[0] += len(line)
                else:
                    cut[0] = True
                if line.rstrip(b"\r\n") == end:
                    found.set()
        except (OSError, ValueError):
            pass
        eof.set()

    def read_err() -> None:
        assert proc.stderr is not None
        with contextlib.suppress(OSError, ValueError):
            for block in iter(lambda: proc.stderr.read(4096), b""):  # type: ignore[union-attr]
                err.extend(block)
                del err[: max(0, len(err) - STDERR_TAIL)]

    readers = [
        threading.Thread(target=read_out, name="bare-out", daemon=True),
        threading.Thread(target=read_err, name="bare-err", daemon=True),
    ]
    for t in readers:
        t.start()
    write_error = None
    try:
        proc.stdin.write(stdin)
        proc.stdin.flush()
    except (OSError, ValueError) as e:  # the session ended before it took its input
        write_error = type(e).__name__
    deadline = time.monotonic() + timeout_s
    ended = None
    while ended is None:
        if found.is_set():
            ended = "end"
        elif eof.is_set():
            ended = "eof"
        elif stop is not None and stop.is_set():
            ended = "stopped"
        elif time.monotonic() >= deadline:
            ended = "timeout"
        else:
            found.wait(BARE_POLL_S)
    with contextlib.suppress(OSError, ValueError):
        proc.stdin.close()  # the lifeline: a program still running on the pod stops now
    killed = False
    try:
        rc: int | None = proc.wait(timeout=grace_s)
    except subprocess.TimeoutExpired:
        proc.kill()
        killed = True
        rc = proc.wait()
    for t in readers:
        t.join(BARE_READ_JOIN_S)
    return {
        "rc": rc,
        "ended": ended,
        "killed": killed,
        "write_error": write_error,
        "stdout": b"".join(chunks).decode("utf-8", "replace"),
        "stdout_bytes": size[0],
        "cut": cut[0],
        "stderr_tail": bytes(err).decode("utf-8", "replace")[-STDERR_TAIL:],
    }


def ssh_target_argv(data: dict[str, Any]) -> list[str]:
    """The manager's pinned SSH command line to the pod (`ssh`'s, without a script)."""
    from loom_bench.providers.runpod_ssh import SshTarget, ssh_argv

    pod_id = check_pod_id(data.get("pod_id"))
    target = SshTarget(
        host=str(data["host"]),
        port=int(data["port"]),
        key_path=manager_key(),
        known_hosts=known_hosts_of(pod_id),
    )
    return strict_argv(ssh_argv(target))


def pod_bare(
    run_id: str,
    data: dict[str, Any],
    *,
    argv: Sequence[str] | None = None,
    stop: threading.Event | None = None,
) -> dict[str, Any]:
    """C10's bare arm on the pod: `held_session` of the driver's stdin (the program's
    launch lines and its frame, `m4_c10_bare.ssh_script` + `frame_input`) up to the line
    `LOOM-C10-BARE-END <run id>`. SIGTERM here (`pod-bare-stop`) closes the session's
    stdin, which stops the pod's program."""
    rid = check_run_id(run_id)
    stdin = base64.b64decode(str(data["stdin_b64"]), validate=True)
    if stop is None:
        ev = stop = threading.Event()
        with contextlib.suppress(ValueError):  # not the main thread (tests)
            signal.signal(signal.SIGTERM, lambda *_: ev.set())
    return held_session(
        list(argv) if argv is not None else ssh_target_argv(data),
        stdin,
        f"{BARE_END} {rid}",
        float(data["timeout_s"]),
        stop=stop,
        grace_s=float(data.get("stop_grace_s") or BARE_STOP_GRACE_S),
    )


def _proc_argv(pid: int) -> list[str]:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [a.decode("utf-8", "replace") for a in f.read().split(b"\0")]
    except OSError:
        return []


def bare_session_pids(run_id: str) -> list[int]:
    """This container's `python - pod-bare <run id>` processes (never this one)."""
    try:
        names = os.listdir("/proc")
    except OSError:
        return []
    me = os.getpid()
    out = []
    for n in names:
        if not n.isdigit() or int(n) == me:
            continue
        argv = _proc_argv(int(n))
        if "pod-bare" in argv and run_id in argv:
            out.append(int(n))
    return out


def pod_bare_stop(
    run_id: str,
    data: dict[str, Any],
    *,
    argv: Sequence[str] | None = None,
    wait_s: float = BARE_STOP_GRACE_S + 5.0,
) -> dict[str, Any]:
    """Stop a bare run by its id, leaving nothing on the pod: SIGTERM to this container's
    `pod-bare <run id>` (it closes its session's stdin: the pod's program stops and prints
    its stopped result), then, in any case, the stop program over a second SSH session
    (`c10-bare-stop <run id>`: SIGTERM, then SIGKILL, to the pod's processes of that run;
    no file written)."""
    rid = check_run_id(run_id)
    pids = bare_session_pids(rid)
    local = {"found": len(pids), "signalled": 0, "still_running": 0}
    for pid in pids:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.kill(pid, signal.SIGTERM)
            local["signalled"] += 1
    end = time.monotonic() + wait_s
    while time.monotonic() < end and bare_session_pids(rid):
        time.sleep(0.2)
    local["still_running"] = len(bare_session_pids(rid))
    stdin = base64.b64decode(str(data["stdin_b64"]), validate=True)
    try:
        r = subprocess.run(
            list(argv) if argv is not None else ssh_target_argv(data),
            input=stdin,
            capture_output=True,
            timeout=float(data.get("timeout_s") or 60),
        )
        pod = {
            "rc": r.returncode,
            "stdout": r.stdout.decode("utf-8", "replace")[:STDOUT_MAX],
            "stderr_tail": r.stderr.decode("utf-8", "replace")[-STDERR_TAIL:],
        }
    except subprocess.TimeoutExpired:
        pod = {"rc": None, "stdout": "", "stderr_tail": "timed out"}
    return {"local": local, "pod": pod}


# The bare window's records on the pod (`bash -s`, root): the compile guard's and the pod
# sampler's JSON lines whose time (`"t"`) falls in [lo, hi] (the pod's clock), and every
# `start`, `pause` and `stop` line whatever its time, from the `.1` file then the current
# one, each line prefixed `G ` (guard) or `S ` (sampler); then `G-files <n>` and `S-files
# <n>`, the files found. Regular files only, never through a link. Reads only.
# Each line is cut down on the pod to the fields `bare_window_summary` reads (`small`): a
# whole sampler `s` line is about 4 kB (4.0 kB mean, 14.9 kB the largest, measured on the
# probe pod's podstats.jsonl of 2026-12-11, release 2bf3a65, 2,314 lines), so one 8B
# window's whole lines were about twice `STDOUT_MAX` and were cut (review of 2026-12-12).
# Kept: `kind` and `t` of every line; a guard line's `sign`; a sampler line's `paused`,
# `vllm_t`, `vllm`'s `num_requests_running` and `generation_tokens_total`, each GPU row's
# `util` (the stall sign, `podlogs._flat_second`), `cg_cpu`'s `nr_throttled`
# (`engine_throttling`), `new_files` whole, and its `procs` rows whose command is one of
# argv[4]'s (`podlogs.COMPILER_COMMS`, comma-separated; without argv[4] every row). A line
# that is not a JSON object is left out, as `_loads` would drop it.
BARE_WINDOW_PY = r"""import json, os, re, stat, sys
lo, hi = float(sys.argv[1]), float(sys.argv[2])
D = sys.argv[3]
CC = set(sys.argv[4].split(",")) if len(sys.argv) > 4 else None
T = re.compile(rb'"t":(-?[0-9]+(?:\.[0-9]+)?)')
K = re.compile(rb'^\{"kind":"([a-z_]+)"')
KEEP = (b"start", b"pause", b"stop")
out = sys.stdout


def pick(d, keys):
    return {k: d[k] for k in keys if k in d} if isinstance(d, dict) else d


def small(tag, d):
    o = pick(d, ("kind", "t", "sign") if tag == "G" else ("kind", "t", "paused", "vllm_t"))
    if tag == "S" and d.get("kind") == "s":
        if "vllm" in d:
            o["vllm"] = pick(d["vllm"], ("num_requests_running", "generation_tokens_total"))
        if "gpu" in d:
            g = d["gpu"]
            o["gpu"] = [pick(r, ("util",)) for r in g] if isinstance(g, list) else g
        if "cg_cpu" in d:
            o["cg_cpu"] = pick(d["cg_cpu"], ("nr_throttled",))
        if "new_files" in d:
            o["new_files"] = d["new_files"]
        if "procs" in d:
            p = d["procs"]
            if CC is not None and isinstance(p, list):
                p = [x for x in p if isinstance(x, list) and len(x) >= 2 and x[1] in CC]
            o["procs"] = p
    return o


def scan(tag, paths):
    n = 0
    for p in paths:
        try:
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            continue
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                continue
            n += 1
            for line in f:
                k = K.match(line)
                m = T.search(line)
                if (k and k.group(1) in KEEP) or (m and lo <= float(m.group(1)) <= hi):
                    try:
                        d = json.loads(line.decode("utf-8", "replace"))
                    except ValueError:
                        continue
                    if isinstance(d, dict):
                        o = json.dumps(small(tag, d), separators=(",", ":"), ensure_ascii=True)
                        out.write(tag + " " + o + "\n")
    out.write(tag + "-files " + str(n) + "\n")


scan("G", [D + "/compile-guard/compile-guard.jsonl.1", D + "/compile-guard/compile-guard.jsonl"])
scan("S", [D + "/podstats/podstats.jsonl.1", D + "/podstats/podstats.jsonl"])
"""
POD_LOG_DIR = "/var/log/loom"  # serve_bootstrap's LOG_DIR (the guard's and sampler's files)
# Lines read before the window and after it: the stall sign compares a sampler line with the
# one before it; the guard's next summary (one a minute, `pod_compile_guard.SUMMARY_EVERY_S`)
# and the sampler's next line (one a second) show they ran past the window's end, and the
# throttling count needs the sampler's first line at or after it (the read comes after the
# repetition's drain). 120 s: two of the guard's summary periods, a margin of this build's
# choosing (it was 900 s before 2026-12-12, which read about 15 minutes of lines more).
BARE_WINDOW_BEFORE_S = 10.0
BARE_WINDOW_AFTER_S = 120.0
# The most of the window read's stdout kept. The cut-down lines are about 0.1-0.3 kB each
# (one a second, plus the guard's), so a window and its margins are tens of kB; past this
# the read is cut, and a cut read is recorded as such (`cut`, a problem), never read as
# if whole. A size bound of this build's choosing, not a rule's number.
BARE_WINDOW_STDOUT_MAX = 8 * 1024 * 1024


def bare_window_script(w0: float, w1: float, compiler_comms: Sequence[str] | None = None) -> str:
    lo, hi = w0 - BARE_WINDOW_BEFORE_S, w1 + BARE_WINDOW_AFTER_S
    comms = "" if compiler_comms is None else " " + shlex.quote(",".join(sorted(compiler_comms)))
    return (
        "set -u\n"
        "py=$(command -v python3 || true)\n"
        '[ -n "$py" ] || { echo "no-python3"; exit 0; }\n'
        f"\"$py\" -I - {lo:.3f} {hi:.3f} {POD_LOG_DIR}{comms} <<'LOOM_BARE_WINDOW_PY'\n"
        + BARE_WINDOW_PY
        + "LOOM_BARE_WINDOW_PY\n"
    )


def _t(line: dict[str, Any]) -> float | None:
    t = line.get("t")
    return float(t) if isinstance(t, int | float) and not isinstance(t, bool) else None


def _nr_throttled(line: dict[str, Any] | None) -> int | None:
    cg = line.get("cg_cpu") if line is not None else None
    v = cg.get("nr_throttled") if isinstance(cg, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def engine_throttling(s_docs: Sequence[dict[str, Any]], w0: float, w1: float) -> dict[str, Any]:
    """The engine cgroup's `cpu.stat` `nr_throttled` over B's window, as the pod sampler
    reads it (each `s` line's `cg_cpu`): from the last `s` line at or before w0 to the
    first at or after w1, so the two lines bracket the whole window (a throttle just
    outside it may count; one inside it never escapes). `nr_throttled_rise` is None when
    either line is missing or has no `nr_throttled`: not read, never 0."""
    lines = sorted(
        ((t, d) for d in s_docs if d.get("kind") == "s" and (t := _t(d)) is not None),
        key=lambda x: x[0],
    )
    before = [x for x in lines if x[0] <= w0]
    after = [x for x in lines if x[0] >= w1]
    start = before[-1] if before else None
    end = after[0] if after else None
    a = _nr_throttled(start[1] if start else None)
    b = _nr_throttled(end[1] if end else None)
    return {
        "source": "the pod sampler's cg_cpu: the engine cgroup's cpu.stat",
        "start_t": start[0] if start else None,
        "end_t": end[0] if end else None,
        "nr_throttled_start": a,
        "nr_throttled_end": b,
        "nr_throttled_rise": None if a is None or b is None else b - a,
    }


def _reading(d: Any, key: str) -> float | None:
    """A number a line holds under `key`; None for none, a bool, a text or NaN."""
    v = d.get(key) if isinstance(d, dict) else None
    if isinstance(v, int | float) and not isinstance(v, bool) and v == v:
        return float(v)
    return None


def _has_gpu_util(line: dict[str, Any]) -> bool:
    """Whether an `s` line holds a GPU utilisation: at least one GPU row with a number (the
    stall sign reads the rows that have one)."""
    rows = line.get("gpu")
    return isinstance(rows, list) and any(_reading(r, "util") is not None for r in rows)


def _has_engine_reading(line: dict[str, Any]) -> bool:
    """Whether an `s` line holds the two engine metrics the stall sign reads (`vllm`)."""
    v = line.get("vllm")
    return all(
        _reading(v, k) is not None for k in ("num_requests_running", "generation_tokens_total")
    )


def _stall_readable(prev: dict[str, Any] | None, cur: dict[str, Any]) -> bool:
    """Whether the stall sign (`loom_poolmgr.podlogs._flat_second`) could be read on `cur`:
    every input it needs is there, whatever its value. `cur` holds a GPU utilisation, the
    running requests and the generated tokens; the `s` line right before it holds the
    generated tokens too, from another scrape of the engine (`vllm_t`). On any other line
    that sign is never raised, stall or not: such a line is not a second without a stall."""
    if prev is None or not _has_gpu_util(cur) or not _has_engine_reading(cur):
        return False
    if _reading(prev.get("vllm"), "generation_tokens_total") is None:
        return False
    return prev.get("vllm_t") is None or prev.get("vllm_t") != cur.get("vllm_t")


def stall_reading_counts(s_docs: Sequence[dict[str, Any]], w0: float, w1: float) -> dict[str, int]:
    """How many of the sampler's `s` lines in [w0, w1] hold a GPU utilisation, how many the
    engine's metrics, and on how many the stall sign could be read (`_stall_readable`): a
    sampler whose GPU reader ended, or whose engine does not answer, still writes its lines
    (audit finding F30). `m4_c10_judge._coverage` judges the last count. `s_docs` in the
    files' order, as `podlogs.compiles_after` walks them: a `start`, `pause` or `stop` line
    leaves the next line with nothing before it."""
    out = {"gpu_util_lines": 0, "vllm_lines": 0, "stall_readable_lines": 0}
    prev: dict[str, Any] | None = None
    for d in s_docs:
        if d.get("kind") != "s":
            prev = None
            continue
        t = _t(d)
        if t is not None and w0 <= t <= w1:
            out["gpu_util_lines"] += _has_gpu_util(d)
            out["vllm_lines"] += _has_engine_reading(d)
            out["stall_readable_lines"] += _stall_readable(prev, d)
        prev = d
    return out


def bare_window_summary(
    stdout: str,
    w0: float,
    w1: float,
    compiles_after: Callable[..., Any],
    *,
    signs_until: float,
) -> dict[str, Any]:
    """`BARE_WINDOW_PY`'s lines read: the sampler's `s` lines in [w0, w1] (count, first,
    last, the largest gap with the window's edges), on how many of them a stall could be
    seen (`stall_reading_counts`) and its first line after w1; the guard
    started before w0 and not stopped up to w1, its `summary` lines in the window (count,
    the largest gap between them with the window's edges) and its first one after w1; the
    signs stamped in (w0, signs_until] (`compiles_after`): the guard's `sign` lines, the
    sampler's stall seconds and compiler processes, the files written. The driver passes
    w1 + `m4_c10_judge.BARE_SIGN_LATENCY_S` (the guard's walk and look: a compile in the
    window's last seconds is stamped after w1); cover and throttling stay on [w0, w1]; and
    the engine cgroup's `nr_throttled` over the window (`engine_throttling`)."""
    guard: list[str] = []
    stats: list[str] = []
    files = {"G": 0, "S": 0}
    problems: list[str] = []
    for line in stdout.splitlines():
        head, _, rest = line.partition(" ")
        if head == "G":
            guard.append(rest)
        elif head == "S":
            stats.append(rest)
        elif head in ("G-files", "S-files") and rest.strip().isdigit():
            files[head[0]] = int(rest.strip())
        elif head == "no-python3":
            problems.append("no python3 on the pod")
    g_docs = [d for d in (_loads(x) for x in guard) if d is not None]
    s_docs = [d for d in (_loads(x) for x in stats) if d is not None]
    s_in = sorted(t for d in s_docs if d.get("kind") == "s" and (t := _t(d)) is not None
                  and w0 <= t <= w1)  # fmt: skip
    after = [t for d in s_docs if d.get("kind") == "s" and (t := _t(d)) is not None and t > w1]
    edges = [w0, *s_in, w1]
    gaps = [b - a for a, b in itertools.pairwise(edges)]
    starts = [t for d in g_docs if d.get("kind") == "start" and (t := _t(d)) is not None]
    began = max((t for t in starts if t <= w0), default=None)
    stops = [t for d in g_docs if d.get("kind") == "stop" and (t := _t(d)) is not None]
    stopped = began is not None and any(began <= t <= w1 for t in stops)
    summaries = [t for d in g_docs if d.get("kind") == "summary" and (t := _t(d)) is not None]
    s_edges = [w0, *sorted(t for t in summaries if w0 <= t <= w1), w1]
    g_gaps = [b - a for a, b in itertools.pairwise(s_edges)]
    c = compiles_after(w0, g_docs, s_docs, "", until=max(w1, signs_until))
    if not files["G"]:
        problems.append("no compile guard file on the pod")
    if not files["S"]:
        problems.append("no pod sampler file on the pod")
    return {
        "window": [w0, w1],
        "clock": "pod",
        "sampler": {
            "files": files["S"],
            "s_lines": len(s_in),
            "first_t": s_in[0] if s_in else None,
            "last_t": s_in[-1] if s_in else None,
            "max_gap_s": round(max(gaps), 3) if gaps else None,
            "next_after_end_t": min(after) if after else None,
            **stall_reading_counts(s_docs, w0, w1),
        },
        "guard": {
            "files": files["G"],
            "started_before": began,
            "stopped_in_window": stopped,
            "summaries_in_window": sum(1 for t in summaries if w0 <= t <= w1),
            "max_gap_s": round(max(g_gaps), 3) if g_gaps else None,
            "next_summary_after_end_t": min((t for t in summaries if t > w1), default=None),
        },
        "signs": {
            "until": max(w1, signs_until),
            "total": c.signs,
            "guard_signs": len(c.guard_signs),
            "guard_sign_kinds": sorted({str(g.get("sign")) for g in c.guard_signs}),
            "stall_seconds": [round(t, 3) for t in c.stall_seconds],
            "compiler_seconds": len(c.compiler_seconds),
            "files": len(c.files),
            "files_not_listed": c.files_not_listed,
        },
        "engine_cgroup": engine_throttling(s_docs, w0, w1),
        "problems": problems,
    }


def window_lines(stdout: str) -> dict[str, list[str]]:
    """The cut-down guard (`G`) and sampler (`S`) lines a window read printed, as the
    checks read them (each a JSON object cut to the fields the checks use), for C10's
    records file (`m4_items_load.bare_window_read`)."""
    out: dict[str, list[str]] = {"G": [], "S": []}
    for line in stdout.splitlines():
        head, _, rest = line.partition(" ")
        if head in out:
            out[head].append(rest)
    return out


def _loads(text: str) -> dict[str, Any] | None:
    try:
        doc = json.loads(text)
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


def bare_window(
    data: dict[str, Any], *, max_stdout: int = BARE_WINDOW_STDOUT_MAX
) -> dict[str, Any]:
    """The window's read on the pod, summarized. `ssh` cuts silently, so this asks for one
    character more than it keeps: a longer stdout was cut, and the summary of the part
    kept carries `cut` True and a problem (the coverage check then fails, class (2))."""
    w0, w1 = (float(x) for x in data["window"])
    signs_until = float(data["signs_until"])  # the window's end + the guard's sign latency
    podlogs = importlib.import_module("loom_poolmgr.podlogs")
    script = bare_window_script(w0, w1, sorted(podlogs.COMPILER_COMMS))
    timeout_s = float(data.get("timeout_s") or 120)
    r = ssh(data, script, timeout_s=timeout_s, max_stdout=max_stdout + 1)
    out: dict[str, Any] = {"rc": r["rc"]}
    if r["rc"] != 0:
        out["stderr_tail"] = r["stderr_tail"]
        return out
    stdout = str(r["stdout"])
    cut = len(stdout) > max_stdout
    out.update(
        bare_window_summary(
            stdout[:max_stdout], w0, w1, podlogs.compiles_after, signs_until=signs_until
        )
    )
    out["lines"] = window_lines(stdout[:max_stdout])
    out["cut"] = cut
    if cut:
        out["problems"] = [
            *out["problems"],
            f"the read of the guard's and the sampler's lines was cut at {max_stdout}"
            " characters: the window's lines were not all read",
        ]
    return out


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else ""
    data: Any = globals().get("M4_DATA")
    if cmd == "pod-bare":
        print(json.dumps(pod_bare(argv[1] if len(argv) > 1 else "", data)))
        return
    if cmd == "pod-bare-stop":
        print(json.dumps(pod_bare_stop(argv[1] if len(argv) > 1 else "", data)))
        return
    if cmd == "pod-ssh":
        out = ssh(data, str(data["script"]), timeout_s=float(data.get("timeout_s") or 60))
    elif cmd == "pod-sshd":
        out = pod_sshd(data)
    elif cmd == "proxy-metrics":
        out = proxy_metrics(data)
    elif cmd == "poolmgr-metrics":
        out = poolmgr_metrics(list(data or []))
    elif cmd == "lease-record":
        out = lease_record(data)
    elif cmd == "lease-prefix":
        out = lease_prefix()
    elif cmd == "gpu-runtime":
        out = gpu_runtime(data)
    elif cmd == "pod-clock":
        out = pod_clock(data)
    elif cmd == "pod-logs":
        out = pod_logs(data)
    elif cmd == "bare-window":
        out = bare_window(data)
    else:
        raise SystemExit(f"m4_pod_checks: unknown command {cmd!r}")
    print(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1:])
