"""Solar energetic-proton event SEU calculator.

This module assumes the input proton spectrum is already the spectrum at the
spacecraft/device location (including whatever geomagnetic shielding and
material transport the external model applied).  It deliberately does not
infer a mission-average environment from a worst-week/day/peak spectrum.
"""
import hashlib
import json
import os

from .damage import load_input_spectrum
from .device import TableSigma
from .environment import load_spectrum_file, sha256_of
from .rates import mission_stats, proton_expected_events, proton_rate_per_s


def _load_sigma(config, base_dir=None):
    sig = config.get("sigma") or {}
    if sig.get("table"):
        xs, ys = sig["table"]["energy_mev"], sig["table"]["sigma_cm2_per_bit"]
        blob = json.dumps(sig["table"], sort_keys=True).encode()
        return TableSigma(xs, ys), {"type": "inline", "sha256": hashlib.sha256(blob).hexdigest()}
    path = sig.get("file") or config.get("sigma_file")
    if not path:
        raise ValueError("solar SEU config needs measured proton sigma table")
    if base_dir and not os.path.isabs(path):
        path = os.path.normpath(os.path.join(base_dir, path))
    cols = sig.get("columns") or config.get("sigma_columns") or {"energy": 0, "sigma": 1}
    tab = load_spectrum_file(path, x_col=cols.get("energy", 0),
                             y_col=cols.get("sigma", 1), strict=True)
    return TableSigma(tab.xs, tab.ys), {"type": "file", "path": path, "sha256": sha256_of(path)}


def run_solar_event(config, base_dir=None):
    """Compute event proton upset rates/expectations from explicit tables."""
    kind = config.get("spectrum_kind", "flux")
    if kind not in ("flux", "fluence"):
        raise ValueError("spectrum_kind must be 'flux' or 'fluence'")
    spectrum, spec_prov = load_input_spectrum(config, base_dir=base_dir)
    sigma, sigma_prov = _load_sigma(config, base_dir=base_dir)
    bits_raw = config.get("bits")
    bits = None
    if bits_raw is not None:
        bits_float = float(bits_raw)
        if not bits_float.is_integer():
            raise ValueError("bits must be a positive integer when supplied")
        bits = int(bits_float)
    if bits is not None and bits <= 0:
        raise ValueError("bits must be a positive integer when supplied")
    exposure = config.get("exposure_s")
    if exposure is not None and float(exposure) < 0:
        raise ValueError("exposure_s must be >= 0")
    out = {
        "model": "solar_proton_event_seu_table_integral",
        "spectrum_kind": kind,
        "energy_range_mev": [spectrum.xs[0], spectrum.xs[-1]],
        "sigma_range_mev": [sigma._tab.xs[0], sigma._tab.xs[-1]],
        "bits": bits,
        "provenance": {"spectrum": spec_prov, "sigma": sigma_prov},
        "limitations": [
            "输入谱必须已经是航天器/器件位置谱；这里不做地磁屏蔽或输运。",
            "质子 sigma(E) 必须来自实测或有出处的表格；单点截面不能构造能量曲线。",
            "通量谱是事件期间的瞬时值，不能直接解释为任务平均率。",
        ],
    }
    if kind == "flux":
        rate = proton_rate_per_s(spectrum, sigma)
        out["flux"] = {
            "total_flux_cm2_s": spectrum.total_flux(),
            "rate_per_s_per_bit": rate,
            "rate_per_day_per_bit": rate * 86400.0,
        }
        if bits:
            out["flux"]["rate_per_day_device"] = rate * 86400.0 * bits
        exposure = config.get("exposure_s")
        if exposure:
            exposure = float(exposure)
            out["flux"]["exposure_s"] = exposure
            out["flux"]["per_bit"] = mission_stats(rate, exposure)
            if bits:
                out["flux"]["per_device"] = mission_stats(rate * bits, exposure)
    else:
        mu = proton_expected_events(spectrum, sigma)
        out["fluence"] = {
            "total_fluence_cm2": spectrum.total_flux(),
            "expected_events_per_bit": mu,
        }
        if bits:
            out["fluence"]["expected_events_device"] = mu * bits
    return out
