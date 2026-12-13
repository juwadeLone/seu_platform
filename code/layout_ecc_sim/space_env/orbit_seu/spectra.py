"""Tabulated spectrum with log-log interpolation and trapezoid integrals.

A Spectrum is a 1-D table y(x) with x strictly increasing. Units are carried
by the caller; the code only integrates. Typical uses:
  - differential LET flux   x: MeV*cm^2/mg, y: cm^-2 s^-1 (MeV*cm^2/mg)^-1
  - differential proton flux x: MeV,        y: cm^-2 s^-1 MeV^-1
"""
import math


class Spectrum:
    def __init__(self, xs, ys):
        self.xs = [float(v) for v in xs]
        self.ys = [float(v) for v in ys]
        if len(self.xs) != len(self.ys) or len(self.xs) < 2:
            raise ValueError("spectrum needs >=2 aligned points")
        if any(self.xs[k+1] <= self.xs[k] for k in range(len(self.xs)-1)):
            raise ValueError("x must be strictly increasing")
        if any(y < 0 for y in self.ys):
            raise ValueError("flux values must be >= 0")

    def __call__(self, x):
        if x <= self.xs[0] or x >= self.xs[-1]:
            return 0.0
        lo, hi = 0, len(self.xs) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.xs[mid] <= x:
                lo = mid
            else:
                hi = mid
        x0, x1 = self.xs[lo], self.xs[lo+1]
        y0, y1 = self.ys[lo], self.ys[lo+1]
        f = (x - x0) / (x1 - x0)
        # log-log interpolation keeps power laws exact
        lx0, lx1 = math.log(x0), math.log(x1)
        g = (math.log(x) - lx0) / (lx1 - lx0)
        if y0 > 0 and y1 > 0:
            return math.exp(math.log(y0) + g * (math.log(y1) - math.log(y0)))
        return y0 + f * (y1 - y0)

    def integrate_against(self, weight_fn):
        """Integral of y(x)*weight_fn(x) dx by trapezoid over table points."""
        total = 0.0
        for k in range(len(self.xs) - 1):
            x0, x1 = self.xs[k], self.xs[k+1]
            w0 = self.ys[k] * weight_fn(x0)
            w1 = self.ys[k+1] * weight_fn(x1)
            total += 0.5 * (w0 + w1) * (x1 - x0)
        return total

    def total_flux(self):
        return self.integrate_against(lambda x: 1.0)

    def scale(self, factor):
        return Spectrum(self.xs, [factor * y for y in self.ys])

    def as_rows(self):
        return list(zip(self.xs, self.ys))


def inclusive_table_value(tab, x):
    """Evaluate a measured table inside its closed range, zero outside."""
    if x < tab.xs[0] or x > tab.xs[-1]:
        return 0.0
    if x == tab.xs[0]:
        return tab.ys[0]
    if x == tab.xs[-1]:
        return tab.ys[-1]
    return tab(x)


def integrate_against_table(spec, weight_tab):
    """Integrate ``spec(x) * weight_tab(x)`` over the table support.

    The weight table is treated as zero outside its closed endpoint range.
    Spectrum and table endpoints are inserted as split points so the endpoint
    value contributes on the inside of a discontinuity but does not leak as a
    triangular tail into the outside-zero region.
    """
    lo_spec, hi_spec = spec.xs[0], spec.xs[-1]
    points = set(spec.xs)
    for x in (weight_tab.xs[0], weight_tab.xs[-1]):
        if lo_spec <= x <= hi_spec:
            points.add(x)
    xs = sorted(points)
    total = 0.0
    for x0, x1 in zip(xs, xs[1:]):
        mid = 0.5 * (x0 + x1)
        if mid < weight_tab.xs[0] or mid > weight_tab.xs[-1]:
            continue
        y0 = inclusive_table_value(spec, x0) * inclusive_table_value(weight_tab, x0)
        y1 = inclusive_table_value(spec, x1) * inclusive_table_value(weight_tab, x1)
        total += 0.5 * (y0 + y1) * (x1 - x0)
    return total
