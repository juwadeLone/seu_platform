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
    if env.get("proton_file"):
        env["proton_file"] = os.path.normpath(
            os.path.join(_SPACE_ENV, env["proton_file"]))
    coefficients = env.get("coefficients_csv")
    if coefficients and not os.path.isabs(coefficients):
        env["coefficients_csv"] = os.path.normpath(
            os.path.join(_SPACE_ENV, coefficients))

    from orbit_seu.gui import _safe
    from orbit_seu.mission import run
    return _safe(run(config))
