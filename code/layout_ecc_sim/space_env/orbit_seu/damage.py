"""Proton ionising-dose and table-driven NIEL calculations.

Scope is deliberately narrow and explicit:

* input is a proton energy-differential flux or fluence spectrum;
* proton electronic stopping in silicon uses the same Bethe-Bloch interim
  model as the LET chain (valid first-order estimate, not SHIELDOSE-2);
* optional aluminium shielding uses continuous slowing-down transport, with
  nuclear fragmentation neglected;
* NIEL is table-driven only. No NIEL coefficients are invented here.

Units carried by the calculation:
  flux spectrum    x: MeV, y: cm^-2 s^-1 MeV^-1
  fluence spectrum x: MeV, y: cm^-2 MeV^-1
  stopping / NIEL  MeV cm^2 g^-1
"""
import hashlib
import json
import os

from .environment import load_spectrum_file, sha256_of
from .spectra import Spectrum, integrate_against_table
from .stopping import ALUMINUM, SILICON, mass_stopping, transport_spectrum

MEV_PER_G_TO_GY = 1.602176634e-10
MIL_CM = 2.54e-3


def _spectrum_from_inline(spec):
    return Spectrum(spec["energy_mev"], spec["values"])


def load_input_spectrum(config, base_dir=None):
    """Load a spectrum from inline arrays or a whitespace column file."""
    if config.get("spectrum"):
        sp = _spectrum_from_inline(config["spectrum"])
        blob = json.dumps(config["spectrum"], sort_keys=True).encode()
        return sp, {"type": "inline", "sha256": hashlib.sha256(blob).hexdigest()}
    path = config.get("spectrum_file")
    if not path:
        raise ValueError("damage config needs spectrum or spectrum_file")
    if base_dir and not os.path.isabs(path):
        path = os.path.normpath(os.path.join(base_dir, path))
    file_format = config.get("spectrum_file_format")
    if file_format in ("unirad", "unirad_rows"):
        from .spenvis_table import (
            convert_extracted_spectrum_units, extract_row_spectrum,
            extract_vector_spectrum, parse_bool, parse_unirad, select_block)
        blocks = parse_unirad(path)
        block_index = int(config.get("unirad_block", 0))
        block = select_block(blocks, block_index)
        layout = config.get("unirad_layout")
        if layout is None:
            layout = "rows" if file_format == "unirad_rows" else "vector"
        if layout == "rows":
            sp, meta = extract_row_spectrum(
                block,
                x_variable=config.get("unirad_x_variable", "Energy"),
                y_variable=config.get("unirad_y_variable",
                                      config.get("unirad_variable", "DFlux")))
            sp, conversion = convert_extracted_spectrum_units(
                sp, meta, config.get("spectrum_kind", "flux"),
                assume_isotropic=parse_bool(config.get("assume_isotropic")))
            meta["unit_conversion"] = conversion
            meta["block_index"] = block_index
        elif layout == "vector":
            sp, meta = extract_vector_spectrum(
                block,
                energy_meta=config.get("unirad_energy_meta", "ENERGY"),
                variable=config.get("unirad_variable"),
                row_index=config.get("unirad_row_index"))
            meta["block_index"] = block_index
        else:
            raise ValueError("unirad_layout must be 'vector' or 'rows'")
        return sp, {"type": "file", "path": path, "sha256": sha256_of(path),
                    "format": "UNIRAD/SPENVIS", "extract": meta}
    sp = load_spectrum_file(
        path,
        x_col=(config.get("columns") or {}).get("energy", 0),
        y_col=(config.get("columns") or {}).get("value", 1),
        strict=True)
    return sp, {"type": "file", "path": path, "sha256": sha256_of(path)}


def transport_protons(spec, al_thickness_mil):
    """Transport a proton spectrum through a spherical Al shell by CSDA."""
    mil = float(al_thickness_mil or 0.0)
    if mil <= 0:
        return spec
    areal = mil * MIL_CM * ALUMINUM.rho
    xs, ys = transport_spectrum(spec.xs, spec.ys, z=1, t_gcm2=areal)
    if len(xs) < 2:
        raise ValueError("proton spectrum is fully stopped or too sparse after shielding")
    return Spectrum(xs, ys)


def proton_stopping_si(energy_mev):
    return mass_stopping(float(energy_mev), 1, SILICON, 1)


def integrated_energy_transfer(spec):
    """Return the spectrum-weighted integral in units following spec.

    flux input -> MeV g^-1 s^-1; fluence input -> MeV g^-1.
    """
    return spec.integrate_against(proton_stopping_si)


def load_niel_table(config, base_dir=None):
    niel = config.get("niel") or {}
    if niel.get("table"):
        tab = _spectrum_from_inline(niel["table"])
        blob = json.dumps(niel["table"], sort_keys=True).encode()
        return tab, {"type": "inline", "sha256": hashlib.sha256(blob).hexdigest()}
    path = niel.get("file")
    if not path:
        return None, None
    if base_dir and not os.path.isabs(path):
        path = os.path.normpath(os.path.join(base_dir, path))
    tab = load_spectrum_file(
        path,
        x_col=(niel.get("columns") or {}).get("energy", 0),
        y_col=(niel.get("columns") or {}).get("niel", 1),
        strict=True)
    return tab, {"type": "file", "path": path, "sha256": sha256_of(path)}


def run_damage(config, base_dir=None):
    """Run the data-driven proton damage calculation.

    Required config fields:
      spectrum or spectrum_file;
      spectrum_kind: ``flux`` or ``fluence``.

    Optional fields:
      al_shielding_mil, mission_duration_s, niel.file/table.
    """
    kind = config.get("spectrum_kind", "flux")
    if kind not in ("flux", "fluence"):
        raise ValueError("spectrum_kind must be 'flux' or 'fluence'")
    sp0, prov = load_input_spectrum(config, base_dir=base_dir)
    al_mil = float(config.get("al_shielding_mil") or 0.0)
    if al_mil < 0:
        raise ValueError("al_shielding_mil must be >= 0")
    sp = transport_protons(sp0, al_mil)

    transfer = integrated_energy_transfer(sp)
    duration = float(config.get("mission_duration_s") or 0.0)
    if duration < 0:
        raise ValueError("mission_duration_s must be >= 0")
    out = {
        "model": "proton_electronic_stopping_first_order",
        "spectrum_kind": kind,
        "energy_range_mev": [sp.xs[0], sp.xs[-1]],
        "points": len(sp.xs),
        "total_flux_cm2_s" if kind == "flux" else "total_fluence_cm2":
            sp.total_flux(),
        "al_shielding_mil": al_mil,
        "provenance": {"spectrum": prov},
        "limitations": [
            "质子电子阻止本领一阶近似；不是 SHIELDOSE-2 全几何剂量。",
            "铝屏蔽采用 CSDA 连续慢化，不含核碎裂和剂量 build-up。",
            "NIEL 只有在使用者提供有出处的表格时才计算。",
        ],
    }
    if kind == "flux":
        gy_s = transfer * MEV_PER_G_TO_GY
        out["tid"] = {
            "energy_transfer_mev_g_s": transfer,
            "dose_rate_gy_s": gy_s,
            "dose_rate_rad_si_day": gy_s * 100.0 * 86400.0,
        }
        if duration > 0:
            dose_gy = gy_s * duration
            out["tid"]["mission_dose_gy"] = dose_gy
            out["tid"]["mission_dose_krad_si"] = dose_gy / 10.0
    else:
        dose_gy = transfer * MEV_PER_G_TO_GY
        out["tid"] = {
            "energy_transfer_mev_g": transfer,
            "event_or_mission_dose_gy": dose_gy,
            "event_or_mission_dose_krad_si": dose_gy / 10.0,
        }

    niel_tab, niel_prov = load_niel_table(config, base_dir=base_dir)
    if niel_tab is not None:
        niel_transfer = integrate_against_table(sp, niel_tab)
        out["provenance"]["niel"] = niel_prov
        out["niel"] = {
            "units": "MeV/g" + ("/s" if kind == "flux" else ""),
            "niel_energy_transfer": niel_transfer,
        }
        if kind == "flux" and duration > 0:
            out["niel"]["mission_niel_dose_mev_g"] = niel_transfer * duration
    elif config.get("niel"):
        out["niel"] = {
            "status": "not_computed",
            "reason": "niel config present but no table/file supplied",
        }
    return out
