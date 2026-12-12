"""Minimal ESA Network-of-Models REST adapter.

The public web API is documented by ESA NOM as ``POST /api/models/run`` with
a bearer API key.  This adapter deliberately performs no model-parameter
invention: callers supply the complete model input group, and the returned
raw JSON is preserved.  API keys come from the explicit argument or the
``NOM_API_KEY`` environment variable; they are never written to results.
"""
import json
import math
import os
import urllib.error
import urllib.request

from .spectra import Spectrum

NOM_RUN_URL = "https://nom.esa.int/api/models/run"


class NomApiError(RuntimeError):
    pass


def run_model(model_name, inputs, api_key=None, tag="seu_platform",
              project_name="seu_platform", timeout_s=300, url=NOM_RUN_URL):
    key = api_key or os.environ.get("NOM_API_KEY")
    if not key:
        raise NomApiError(
            "ESA NOM API key missing; set NOM_API_KEY or pass api_key")
    payload = {
        "model_name": model_name,
        "tag": tag,
        "project_name": project_name,
        "inputs": inputs,
    }
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[-500:]
        raise NomApiError(f"NOM HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise NomApiError(f"NOM request failed: {exc}") from exc
    result = json.loads(body)
    if result.get("status") != "COMPLETED":
        raise NomApiError(
            f"NOM model {model_name} did not complete: "
            f"{result.get('status')} {result.get('message')}")
    return result


def _values(var):
    vals = var.get("values")
    if vals is None:
        raise NomApiError(f"NOM variable {var.get('name')} has no values")
    return vals


def _flatten_single_series(vals, n):
    if len(vals) == n and all(isinstance(x, (int, float)) for x in vals):
        return list(vals)
    if len(vals) == 1 and isinstance(vals[0], list) and len(vals[0]) == n:
        return list(vals[0])
    raise NomApiError(
        "unsupported NOM array shape; inspect raw JSON rather than guessing")


def extract_creme96_sep_proton(result, assume_isotropic=False):
    """Extract CREME96-SEP proton differential spectrum from a NOM result.

    NOM documents the output as directional differential flux in
    m^-2 s^-1 MeV^-1 sr^-1.  We convert only the area unit to cm^-2 by
    default.  Setting ``assume_isotropic=True`` additionally applies 4π;
    that is an explicit user assumption, not a property of the model.
    """
    try:
        variables = result["results"]["results"]["sep_proton_spectrum"]["variables"]
    except KeyError as exc:
        raise NomApiError("result has no sep_proton_spectrum variables") from exc
    energy_var = variables["energy"]
    flux_var = variables["differential_flux"]
    energies = [float(x) for x in _values(energy_var)]
    flux = [float(x) for x in _flatten_single_series(_values(flux_var), len(energies))]
    factor = 1e-4  # m^-2 -> cm^-2
    conversion = "m^-2 to cm^-2; directional per-sr preserved"
    if assume_isotropic:
        factor *= 4.0 * math.pi
        conversion = "m^-2 to cm^-2 plus explicit isotropic 4*pi assumption"
    ys = [y * factor for y in flux]
    return Spectrum(energies, ys), {
        "source_units": flux_var.get("units"),
        "output_units": ("cm^-2 s^-1 MeV^-1" + ("" if assume_isotropic else " sr^-1")),
        "conversion": conversion,
        "energy_units": energy_var.get("units"),
        "run_id": (result.get("results") or {}).get("run_id"),
    }
