"""Parser for the UNIRAD/SPENVIS structured tabular output format.

The parser implements the documented generic structure: a first ``'*'``
record with header/body dimensions, quoted comment/meta/variable records,
comma-separated float body rows, and quoted footer records.  It does not
interpret physics or units; callers must choose the variable and conversion
explicitly.
"""
import csv
import io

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
