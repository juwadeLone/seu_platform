"""AE9/AP9 adapter preflight checks.

These checks intentionally do not download the model or invent fluxes.  They
only tell the user whether the configured public IRENE package appears ready
to execute and which inputs are missing.
"""
import os

from .ae9ap9 import Ae9Ap9Error, find_executable


def preflight(config=None):
    env = (config or {}).get("environment") or {}
    cfg = env.get("ae9ap9") or {}
    checks = []

    exe_candidate = cfg.get("exe_path") or ""
    try:
        exe = find_executable([exe_candidate])
        checks.append({"name": "executable", "ok": True, "detail": exe})
    except Ae9Ap9Error as exc:
        exe = None
        checks.append({"name": "executable", "ok": False, "detail": str(exc)})

    work = cfg.get("work_dir") or os.path.join(
        os.path.dirname(__file__), "..", "env_data", "ae9ap9", "runs")
    work = os.path.normpath(work)
    parent = work if os.path.isdir(work) else os.path.dirname(work)
    checks.append({
        "name": "work_dir",
        "ok": os.path.isdir(parent) and os.access(parent, os.W_OK),
        "detail": work,
    })

    if exe:
        exe_dir = os.path.dirname(exe)
        siblings = sorted(os.listdir(exe_dir)) if os.path.isdir(exe_dir) else []
        data_like = [f for f in siblings if os.path.splitext(f)[1].lower()
                     in (".dat", ".bin", ".h5", ".hdf5", ".nc")]
        checks.append({
            "name": "model_data_files_visible",
            "ok": bool(data_like),
            "detail": (f"{len(data_like)} data-like files beside executable"
                       if data_like else
                       "no .dat/.bin/.h5/.nc files beside executable; verify the full IRENE package, not just the launcher"),
        })

    ready = all(c["ok"] for c in checks if c["name"] != "model_data_files_visible")
    return {
        "status": "ready_for_smoke_run" if ready else "missing_external_package_or_configuration",
        "ready_for_smoke_run": ready,
        "checks": checks,
        "note": "AE9/AP9-IRENE 是外部公共模型包；本检查不生成或替代任何通量数据。",
    }
