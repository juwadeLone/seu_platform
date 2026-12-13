"""Parser for the UNIRAD/SPENVIS structured tabular output format.

The parser implements the documented generic structure: a first ``'*'``
record with header/body dimensions, quoted comment/meta/variable records,
comma-separated float body rows, and quoted footer records.  It does not
interpret physics or units; callers must choose the variable and conversion
explicitly.
"""
import csv
import io
import math

from .spectra import Spectrum


def _fields(line):
    return [x.strip() for x in next(csv.reader(
        io.StringIO(line), delimiter=",", quotechar="'", skipinitialspace=True))]


def _floats(fields):
    out = []
    for x in fields:
        try:
            out.append(float(x.replace("D", "E").replace("d", "e")))
        except ValueError:
            return None
    return out


def _definition(fields):
    if len(fields) < 3:
        return None
    name = fields[0].strip()
    try:
        dim = int(float(fields[2 if len(fields) > 3 and not _is_int(fields[1]) else 1]))
    except (ValueError, TypeError):
        return None
    # Meta variables are NAME, dim, values. Body variables are
    # NAME, unit, dim, description. Distinguish by whether field 1 is integer.
    if _is_int(fields[1]):
        return {"name": name, "dimension": int(fields[1]),
                "values": fields[2:], "kind": "meta"}
    return {"name": name, "unit": fields[1], "dimension": dim,
            "description": fields[3] if len(fields) > 3 else "",
            "kind": "variable"}


def _is_int(x):
    try:
        return float(x).is_integer()
    except ValueError:
        return False


def parse_unirad(path):
    """Parse a UNIRAD/SPENVIS structured table into a list of blocks."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    blocks = []
    i = 0
    while i < len(lines):
        fields = _fields(lines[i])
        if not fields or fields[0] != "*":
            i += 1
            continue
        if len(fields) < 9:
            raise ValueError(f"bad UNIRAD header record at line {i + 1}")
        try:
            nheader, ntext, nmeta, nfut, nvar, ncol, nbody, npart = [
                int(float(x)) for x in fields[1:9]]
        except ValueError as exc:
            raise ValueError(f"bad UNIRAD header counts at line {i + 1}") from exc
        header_lines = lines[i + 1:i + nheader]
        if len(header_lines) != nheader - 1:
            raise ValueError("truncated UNIRAD header")
        pos = 0
        comments = header_lines[pos:pos + ntext]
        pos += ntext
        meta = {}
        for ln in header_lines[pos:pos + nmeta]:
            d = _definition(_fields(ln))
            if d:
                vals = []
                for x in d["values"]:
                    try:
                        vals.append(float(x.replace("D", "E").replace("d", "e")))
                    except ValueError:
                        vals.append(x)
                meta[d["name"]] = {**d, "values": vals}
        pos += nmeta
        annotations = header_lines[pos:pos + nfut]
        pos += nfut
        variables = []
        for ln in header_lines[pos:pos + nvar]:
            d = _definition(_fields(ln))
            if d and d.get("kind") == "variable":
                variables.append(d)
        if len(variables) != nvar:
            raise ValueError("could not parse all UNIRAD variable definitions")
        data_start = i + nheader
        rows = []
        j = data_start
        while j < len(lines):
            f = _fields(lines[j])
            vals = _floats(f)
            if vals is None or f[0].startswith("End"):
                break
            if len(vals) == ncol:
                rows.append(vals)
            j += 1
        if nbody >= 0 and len(rows) != nbody:
            raise ValueError(
                f"UNIRAD block has {len(rows)} rows, header declares {nbody}")
        # Column offsets: a variable of dimension n occupies n columns.
        off = 0
        for var in variables:
            var["column_start"] = off
            off += max(1, int(var["dimension"]))
        blocks.append({
            "header": {"ncol": ncol, "nbody": len(rows),
                       "npart_following": npart},
            "comments": comments,
            "meta": meta,
            "annotations": annotations,
            "variables": variables,
            "rows": rows,
        })
        i = j + 1 if j < len(lines) else len(lines)
    if not blocks:
        raise ValueError(f"no UNIRAD/SPENVIS structured blocks found in {path}")
    return blocks


def extract_vector_spectrum(block, energy_meta="ENERGY", variable=None,
                            row_index=None):
    """Extract ``(energy, vector)`` as a Spectrum from one parsed block.

    This covers the common SPENVIS pattern where a metavariable gives energy
    bin centres and one body variable has the same vector dimension.  If the
    body has several rows the caller must select ``row_index``; averaging or
    concatenating rows is not a hidden default because their meaning is
    model-specific.
    """
    if energy_meta not in block["meta"]:
        raise ValueError(f"block has no {energy_meta} metavariable")
    energies = [float(x) for x in block["meta"][energy_meta]["values"]]
    n = len(energies)
    candidates = [v for v in block["variables"]
                  if int(v["dimension"]) == n]
    if variable:
        needle = variable.lower()
        candidates = [v for v in candidates if needle in v["name"].lower()]
    if len(candidates) != 1:
        names = [v["name"] for v in block["variables"]]
        raise ValueError(
            f"need exactly one vector variable of dimension {n}; "
            f"candidates={len(candidates)}, variables={names}")
    var = candidates[0]
    rows = block["rows"]
    if row_index is None:
        if len(rows) != 1:
            raise ValueError(
                f"body has {len(rows)} rows; select row_index explicitly")
        row_index = 0
    row = rows[int(row_index)]
    start = var["column_start"]
    vals = row[start:start + n]
    if len(vals) != n:
        raise ValueError("selected row is truncated")
    return Spectrum(energies, vals), {
        "variable": var["name"], "unit": var.get("unit", ""),
        "description": var.get("description", ""),
        "energy_meta": energy_meta, "row_index": int(row_index),
    }


def _find_row_variable(block, name):
    """Find one scalar body variable by exact name, then unique substring."""
    needle = str(name).strip().lower()
    variables = block["variables"]
    exact = [v for v in variables if v["name"].strip().lower() == needle]
    if len(exact) == 1:
        return exact[0]
    partial = [v for v in variables if needle in v["name"].strip().lower()]
    if len(partial) == 1:
        return partial[0]
    names = [v["name"] for v in variables]
    raise ValueError(
        f"need exactly one scalar variable matching {name!r}; "
        f"exact={len(exact)}, partial={len(partial)}, variables={names}")


def _meta_first(block, name, default=""):
    meta = block.get("meta", {}).get(name)
    if not meta:
        return default
    values = meta.get("values") or []
    return values[0] if values else default


def extract_row_spectrum(block, x_variable="Energy", y_variable="DFlux"):
    """Extract a row-wise ``x, y`` spectrum from a UNIRAD/SPENVIS block.

    This is the layout used by solar-particle spectrum files: every body row
    is one energy point and both variables are scalar columns.  Unlike the
    vector extraction used for trapped-radiation maps, no row averaging or
    block concatenation is performed here; the caller chooses the block.
    """
    xv = _find_row_variable(block, x_variable)
    yv = _find_row_variable(block, y_variable)
    if int(xv["dimension"]) != 1 or int(yv["dimension"]) != 1:
        raise ValueError("row-wise extraction requires scalar x/y variables")
    rows = block["rows"]
    if len(rows) < 2:
        raise ValueError("row-wise spectrum needs at least two rows")
    xi = int(xv["column_start"])
    yi = int(yv["column_start"])
    xs, ys = [], []
    for row in rows:
        xs.append(row[xi])
        ys.append(row[yi])
    meta = {
        "layout": "rows",
        "x_variable": xv["name"],
        "y_variable": yv["name"],
        "energy_unit": xv.get("unit", ""),
        "unit": yv.get("unit", ""),
        "description": yv.get("description", ""),
        "species": str(_meta_first(block, "SPECIES", "")).strip(),
        "plot_header": str(_meta_first(block, "PLT_HDR", "")).strip(),
        "model_abbrev": str(_meta_first(block, "MOD_ABB", "")).strip(),
    }
    return Spectrum(xs, ys), meta


def _compact_unit(unit):
    return "".join(str(unit or "").lower().split())


def convert_extracted_spectrum_units(spec, extract_meta, spectrum_kind,
                                     assume_isotropic=False):
    """Convert a row-wise SPENVIS spectrum to calculation units.

    The damage/SEU calculators expect x in MeV and y in either
    cm^-2 s^-1 MeV^-1 (flux) or cm^-2 MeV^-1 (fluence).  SPENVIS solar peak
    flux files instead use directional units per square metre and per
    steradian.  Area conversion m^-2 -> cm^-2 is deterministic; removing the
    per-sr dimension is not.  Therefore a directional spectrum is rejected
    unless ``assume_isotropic`` is true, in which case an explicit 4*pi
    multiplier is applied and recorded in the returned provenance.
    """
    kind = spectrum_kind
    if kind not in ("flux", "fluence"):
        raise ValueError("spectrum_kind must be 'flux' or 'fluence'")
    unit = extract_meta.get("unit", "")
    energy_unit = extract_meta.get("energy_unit", "")
    cu = _compact_unit(unit)
    ce = _compact_unit(energy_unit)
    # SPENVIS writes per-nucleon proton energies as either MeV/nuc or MeV/n.
    if ce not in ("mev", "mev/nuc", "mev/n"):
        raise ValueError(
            f"unsupported extracted energy unit {energy_unit!r}; expected MeV or MeV/nuc")
    species = str(extract_meta.get("species", "")).strip().lower()
    if ce in ("mev/nuc", "mev/n") and species and species not in ("h", "proton"):
        raise ValueError(
            f"MeV/nuc spectrum species {species!r} is not a proton/H spectrum")

    per_sr = ("sr!u-1!n" in cu or "sr^-1" in cu or "sr-1" in cu)
    per_s = ("s!u-1!n" in cu or "s^-1" in cu or "s-1" in cu)
    area_cm2 = (cu.startswith("cm!u-2!n") or cu.startswith("cm^-2")
                or cu.startswith("cm-2"))
    area_m2 = (cu.startswith("m!u-2!n") or cu.startswith("m^-2")
               or cu.startswith("m-2"))
    if not (area_cm2 or area_m2):
        raise ValueError(f"unsupported spectral area unit in {unit!r}")
    if kind == "flux" and not per_s:
        raise ValueError(f"flux calculation requires per-second units, got {unit!r}")
    if kind == "fluence" and per_s:
        raise ValueError(f"fluence calculation cannot use per-second flux units {unit!r}")
    if per_sr and not assume_isotropic:
        raise ValueError(
            "SPENVIS spectrum is directional per steradian; set "
            "assume_isotropic=True only if you intentionally want the 4*pi "
            "isotropic approximation")

    factor = 1e-4 if area_m2 else 1.0
    area_note = "m^-2 to cm^-2" if area_m2 else "already cm^-2"
    angular_note = "not directional per-sr; no 4*pi applied"
    if per_sr:
        factor *= 4.0 * math.pi
        angular_note = "explicit 4*pi isotropic approximation applied"
    out_unit = "cm^-2 s^-1 MeV^-1" if kind == "flux" else "cm^-2 MeV^-1"
    if ce in ("mev/nuc", "mev/n"):
        out_unit = out_unit.replace("MeV^-1", "(MeV/nuc)^-1")
    conversion = {
        "source_unit": unit,
        "source_energy_unit": energy_unit,
        "output_unit": out_unit,
        "factor": factor,
        "area_conversion": area_note,
        "angular_conversion": angular_note,
        "assume_isotropic": bool(assume_isotropic),
    }
    return spec.scale(factor), conversion


def select_block(blocks, index):
    """Select an explicit non-negative block index with a useful error."""
    try:
        idx = int(index)
    except (TypeError, ValueError) as exc:
        raise ValueError("UNIRAD block index must be an integer") from exc
    if idx < 0 or idx >= len(blocks):
        raise ValueError(
            f"UNIRAD block index {idx} out of range; file has {len(blocks)} block(s)")
    return blocks[idx]


def parse_bool(value):
    """Parse config booleans without treating the string ``'false'`` as true."""
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)
