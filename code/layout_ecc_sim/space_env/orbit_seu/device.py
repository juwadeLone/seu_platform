"""Device sensitivity models.

Heavy-ion cross-section: two-parameter-saturated Weibull in LET
(sigma in cm^2 per bit or per device -- the caller defines the normalization
and must use the same normalization for the reported rates).

Proton cross-section: measured table sigma(E) only. Analytic Bendel fits are
deliberately not implemented in v0.1 because getting their constants wrong
is worse than requiring a table; see README roadmap.
"""
import math
from .spectra import Spectrum, inclusive_table_value, integrate_against_table
from .rates import (heavy_ion_rate_per_s, proton_rate_per_s,
                    proton_expected_events)


class WeibullLET:
    """sigma(L) = sigma_sat * [1 - exp(-((L - Lth)/W)^s)], L > Lth."""

    def __init__(self, let_threshold, width, shape, sigma_sat):
        if let_threshold < 0 or width <= 0 or shape <= 0 or sigma_sat < 0:
            raise ValueError("invalid Weibull parameters")
        self.lth = float(let_threshold)
        self.w = float(width)
        self.s = float(shape)
        self.sat = float(sigma_sat)

    def sigma(self, let):
        if let <= self.lth:
            return 0.0
        x = (let - self.lth) / self.w
        return self.sat * (1.0 - math.exp(-(x ** self.s)))

    def describe(self):
        return (f"Weibull LET: Lth={self.lth} MeV*cm^2/mg, W={self.w}, "
                f"s={self.s}, sigma_sat={self.sat:g} cm^2")


class TableSigma:
    """Arbitrary measured cross-section table sigma(x), x = LET or energy."""

    def __init__(self, xs, ys):
        self._tab = Spectrum(xs, ys)

    def sigma(self, x):
        return inclusive_table_value(self._tab, x)

    def integrate_spectrum(self, energy_spectrum):
        return integrate_against_table(energy_spectrum, self._tab)

    def describe(self):
        return (f"table sigma: {len(self._tab.xs)} points, "
                f"x in [{self._tab.xs[0]:g}, {self._tab.xs[-1]:g}]")


def build_device_sigma(spec):
    """spec: dict with either 'heavy_ion_weibull' or 'sigma_table'
    (path to whitespace column file; configurable x/y columns)."""
    if "heavy_ion_weibull" in spec and spec["heavy_ion_weibull"]:
        w = spec["heavy_ion_weibull"]
        return WeibullLET(w["let_threshold"], w["width"], w["shape"],
                          w["sigma_sat_cm2_per_bit"])
    if "heavy_ion_weibull_by_domain" in spec and spec["heavy_ion_weibull_by_domain"]:
        return DomainWeibull(
            spec["heavy_ion_weibull_by_domain"],
            proton_tables=spec.get("proton_sigma_by_domain"))
    if "sigma_table" in spec and spec["sigma_table"]:
        from .environment import load_spectrum_file
        cols = spec.get("sigma_table_columns", {"x": 0, "y": 1})
        tab = load_spectrum_file(spec["sigma_table"],
                                 x_col=cols["x"], y_col=cols["y"])
        return TableSigma(tab.xs, tab.ys)
    raise ValueError("device needs heavy_ion_weibull or sigma_table")


class DomainWeibull:
    """Per-domain (CRAM/BRAM/FF/...) heavy-ion Weibull cross-sections.

    Each domain carries its own WeibullLET and an optional bit count. The
    device-level rate is the sum over domains of (bits_d * rate_per_bit_d).
    Single-group 'heavy_ion_weibull' remains the fallback path.
    """
    def __init__(self, per_domain, proton_tables=None):
        self.domains = {}
        for name, v in per_domain.items():
            wb = WeibullLET(v["let_threshold"], v["width"], v["shape"],
                            v["sigma_sat_cm2_per_bit"])
            self.domains[name] = {"wb": wb, "bits": v.get("bits")}
        self.proton_tables = {}
        for name, spec in (proton_tables or {}).items():
            if name not in self.domains:
                raise ValueError(f"proton sigma table for unknown domain {name}")
            self.proton_tables[name] = self._build_proton_table(name, spec)

    @staticmethod
    def _build_proton_table(name, spec):
        """Build a measured proton sigma(E) table for one domain.

        Accepted forms are inline arrays ``energy_mev``/``sigma_cm2_per_bit``
        or a whitespace column file.  A single measured energy point is not
        silently broadened into a curve.
        """
        if "energy_mev" in spec and "sigma_cm2_per_bit" in spec:
            return TableSigma(spec["energy_mev"], spec["sigma_cm2_per_bit"])
        if spec.get("file"):
            from .environment import load_spectrum_file
            cols = spec.get("columns") or {}
            tab = load_spectrum_file(
                spec["file"], x_col=cols.get("energy", 0),
                y_col=cols.get("sigma", cols.get("diff_flux", 1)),
                strict=True)
            return TableSigma(tab.xs, tab.ys)
        raise ValueError(f"proton sigma table for {name} needs inline arrays or file")

    def domain_sigma(self, domain, let):
        return self.domains[domain]["wb"].sigma(let)

    def species_domain_rates_day(self, spectra):
        """{species: {domain: events/day/bit}} for each input spectrum."""
        return {name: {k: heavy_ion_rate_per_s(sp, d["wb"]) * 86400.0
                       for k, d in self.domains.items()}
                for name, sp in spectra.items()}

    def domain_rates_day(self, spectra):
        """Return (per_domain /day/bit, total /day/device).

        spectra: dict name -> Spectrum (LET differential flux).
        per_domain value is the domain-averaged upset rate per bit;
        total is summed over domains that declare a bit count.
        """
        per = {k: 0.0 for k in self.domains}
        for sp in spectra.values():
            for k, d in self.domains.items():
                per[k] += heavy_ion_rate_per_s(sp, d["wb"]) * 86400.0
        total_dev = 0.0
        for k, d in self.domains.items():
            if d["bits"]:
                total_dev += d["bits"] * per[k]
        return per, total_dev

    def missing_proton_domains(self):
        return [k for k in self.domains if k not in self.proton_tables]

    def proton_domain_rates_day(self, proton_spectrum):
        """Return (per_domain /day/bit, total /day/device) for protons.

        Every domain must have an explicit measured/table sigma(E).  Missing
        domains are an error here; silently treating them as zero would
        understate the device rate without making the assumption visible.
        """
        missing = self.missing_proton_domains()
        if missing:
            raise ValueError(
                "missing per-domain proton sigma(E) tables for: "
                + ", ".join(missing))
        per = {k: proton_rate_per_s(proton_spectrum, self.proton_tables[k])
               * 86400.0 for k in self.domains}
        total_dev = sum(int(d["bits"] or 0) * per[k]
                        for k, d in self.domains.items())
        return per, total_dev

    def proton_domain_expected_events(self, proton_fluence_spectrum):
        """Per-domain and device expected events for a proton fluence."""
        missing = self.missing_proton_domains()
        if missing:
            raise ValueError(
                "missing per-domain proton sigma(E) tables for: "
                + ", ".join(missing))
        per = {k: proton_expected_events(
            proton_fluence_spectrum, self.proton_tables[k])
            for k in self.domains}
        total_dev = sum(int(d["bits"] or 0) * per[k]
                        for k, d in self.domains.items())
        return per, total_dev

    def describe(self):
        parts = []
        for k, d in self.domains.items():
            b = d["bits"]
            parts.append(f"{k}: {d['wb'].describe()}"
                         + (f" bits={b}" if b else " bits=n/a"))
        return "DomainWeibull [" + " | ".join(parts) + "]"
