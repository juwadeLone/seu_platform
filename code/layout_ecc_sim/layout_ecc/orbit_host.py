"""Host the vendored orbit_seu web UI and API inside layout_ecc.

This module is intentionally small and side-effect free: it only rewrites the
legacy absolute paths used by the orbit_seu pages, resolves environment files
relative to the vendored ``space_env`` tree, and invokes ``mission.run``.
"""
import json
import os
import sys

_SPACE_ENV = os.path.normpath(os.path.join(
    os.path.dirname(__file__), "..", "space_env"))

_BANNER = (
    '<div style="padding:6px 14px;font:12px \'Segoe UI\',\'Microsoft YaHei\';'
    'background:rgba(10,20,36,.92);border-bottom:1px solid #1b3350;'
    'color:#7f93ab">'
    '<a href="/" style="color:#eaf6ff;text-decoration:none">软件总览</a>'
    '&nbsp;|&nbsp;'
    '<a href="/strike" style="color:#00e5ff;text-decoration:none">打击</a>'
    '&nbsp;|&nbsp;'
    '<a href="/orbit" style="color:#eaf6ff;text-decoration:none">轨道</a>'
    '&nbsp;|&nbsp;'
    '<a href="/effects" style="color:#00e5ff;text-decoration:none">效应总览</a>'
    '&nbsp;|&nbsp;'
    '<a href="/damage" style="color:#eaf6ff;text-decoration:none">TID/NIEL</a>'
    '&nbsp;&nbsp;·&nbsp;&nbsp;'
    '<a href="/orbit3d" style="color:#00e5ff;text-decoration:none">⛶ 独立 3D 视图</a>'
    '</div>')


def available():
    return os.path.isfile(os.path.join(
        _SPACE_ENV, "orbit_seu", "webapp", "index.html"))


def _rewrite_oseu_prefixes(text):
    if isinstance(text, bytes):
        for old, new in ((b"/static/", b"/oseu-static/"),
                         (b"/api/run", b"/oseu/api/run")):
            for q in (b'"', b"'"):
                text = text.replace(q + old, q + new)
        return text
    for old, new in (("/static/", "/oseu-static/"),
                     ("/api/run", "/oseu/api/run")):
        for q in ('"', "'"):
            text = text.replace(q + old, q + new)
    return text


def orbit_page(name):
    webapp = os.path.join(_SPACE_ENV, "orbit_seu", "webapp")
    with open(os.path.join(webapp, name), "rb") as fh:
        html = fh.read().decode("utf-8")
    html = _rewrite_oseu_prefixes(html)
    html = html.replace("<body>", "<body>" + _BANNER, 1)
    return html.encode("utf-8")


def orbit_static(name):
    webapp = os.path.join(_SPACE_ENV, "orbit_seu", "webapp")
    full = os.path.join(webapp, os.path.basename(name))
    ext = os.path.splitext(full)[1].lower()
    mime = {".js": "application/javascript; charset=utf-8",
            ".jpg": "image/jpeg", ".png": "image/png"}.get(ext)
    if not mime or not os.path.isfile(full):
        return None, None
    with open(full, "rb") as fh:
        body = fh.read()
    if ext == ".js":
        body = _rewrite_oseu_prefixes(body)
    return body, mime


def run_mission(config):
    if _SPACE_ENV not in sys.path:
        sys.path.append(_SPACE_ENV)
    config = json.loads(json.dumps(config))  # deep-copy JSON-like input
    env = config.get("environment") or {}
    for key in ("let_spectra_files",):
        for k, rel in list((env.get(key) or {}).items()):
            env[key][k] = os.path.normpath(os.path.join(_SPACE_ENV, rel))
    for proton_key in ("proton_file", "solar_proton_flux_file",
                       "solar_proton_fluence_file"):
        if env.get(proton_key):
            env[proton_key] = os.path.normpath(
                os.path.join(_SPACE_ENV, env[proton_key]))
    coefficients = env.get("coefficients_csv")
    if coefficients and not os.path.isabs(coefficients):
        env["coefficients_csv"] = os.path.normpath(
            os.path.join(_SPACE_ENV, coefficients))
    device = config.get("device") or {}
    if device.get("sigma_table") and not os.path.isabs(device["sigma_table"]):
        device["sigma_table"] = os.path.normpath(
            os.path.join(_SPACE_ENV, device["sigma_table"]))
    for spec in (device.get("proton_sigma_by_domain") or {}).values():
        if spec.get("file") and not os.path.isabs(spec["file"]):
            spec["file"] = os.path.normpath(os.path.join(_SPACE_ENV, spec["file"]))

    from orbit_seu.gui import _safe
    from orbit_seu.mission import run
    return _safe(run(config))


def _ensure_orbit_importable():
    if _SPACE_ENV not in sys.path:
        sys.path.append(_SPACE_ENV)


def run_damage(config):
    """Run the vendored proton damage calculator with repo-relative paths."""
    _ensure_orbit_importable()
    from orbit_seu.damage import run_damage as _run
    return _run(config, base_dir=_SPACE_ENV)


def run_solar_event(config):
    """Run event-level solar-proton SEU table integration."""
    _ensure_orbit_importable()
    from orbit_seu.solar_event import run_solar_event as _run
    return _run(config, base_dir=_SPACE_ENV)


def ae9ap9_preflight(config=None):
    """Inspect the external AE9/AP9 package configuration without running it."""
    _ensure_orbit_importable()
    from orbit_seu.ae9ap9_preflight import preflight
    return preflight(config)
