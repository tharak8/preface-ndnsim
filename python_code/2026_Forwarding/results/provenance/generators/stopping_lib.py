"""Closed forms of Section V's stopping analysis, and the log reader that checks them.

Theory (one item, one duty-cycle period, probe m issued m slots into the window):
  belief      b_m = d q^m / (d q^m + 1 - d),  q = 1 - n
  efficiency  eta(m) = rho n (W - m) b_m      (strictly decreasing in m)
  index       M = #{m >= 0 : eta(m) >= lambda}, capped at the window W
  frozen      M0 = floor((logit d + logit(1 - theta0)) / log(1/q)) + 1,  theta0 = lambda/(rho n W)
  service     P_s = d (1 - q^M);  E[X] = d (1 - q^M)/n + (1 - d) M
  delay       E[failures | served] = (q/n) (1 - M q^(M-1) + (M-1) q^M) / (1 - q^M)
W is the window the price is applied over: T_D in the forwarding suite, where R_D = T_D.
"""
from __future__ import annotations

import math
from collections import defaultdict


def belief(m, d, n):
    q = 1.0 - n
    return d * q ** m / (d * q ** m + 1.0 - d)


def eta(m, d, n, rho, W):
    return rho * n * (W - m) * belief(m, d, n)


def m_exact(d, n, rho, lam, W):
    m = 0
    while m < W and eta(m, d, n, rho, W) >= lam:
        m += 1
    return m


def m_frozen(d, n, rho, lam, W):
    th = lam / (rho * n * W)
    if th >= 1.0:
        return 0
    if n >= 1.0:
        return 1
    v = (math.log(d / (1 - d)) + math.log((1 - th) / th)) / math.log(1.0 / (1.0 - n))
    return max(0, min(int(W), math.floor(v) + 1))


def p_serve(M, d, n):
    return d * (1.0 - (1.0 - n) ** M)


def e_probes(M, d, n):
    q = 1.0 - n
    return d * (1.0 - q ** M) / n + (1.0 - d) * M


def e_failures_served(M, n):
    q = 1.0 - n
    if M <= 0:
        return float("nan")
    return (q / n) * (1 - M * q ** (M - 1) + (M - 1) * q ** M) / (1 - q ** M)


def m_lambert(k, d, n):
    """Probes per period M (continuous) whose expected cost E[X](M) equals k (Lambert W)."""
    from scipy.special import lambertw
    A, B, I = 1.0 - d, d / n, math.log(1.0 / (1.0 - n))
    kp = k - B
    return kp / A + lambertw(I * B / A * math.exp(-I * kp / A)).real / I


def read_log(path, td):
    """Per-producer parameters and per-(producer, period) identification records.

    A period's identification phase is every probe sent before its first answered probe; the
    rest are re-acquisitions of a producer already known to be on. Returned per period:
    first: slot offset of the first probe within the period; x: identification probes;
    ok: whether one was answered. Fetch delays come from the E lines.
    """
    hdr, periods, fetch = {}, defaultdict(lambda: dict(first=None, x=0, ok=False)), []
    sent = defaultdict(list)          # producer -> send times not yet resolved
    with open(path) as fh:
        for line in fh:
            p = line.split()
            if not p:
                continue
            if p[0] == "H":
                i = int(p[1])
                hdr[i] = dict(d=float(p[2]), n=float(p[3]), rho=float(p[4]), phase=int(p[5]))
            elif p[0] == "P":
                i, t = int(p[1]), float(p[2])
                sent[i].append(t)
            elif p[0] == "O":
                i, a = int(p[1]), int(p[3])
                if not sent[i]:
                    continue
                t = sent[i].pop(0)
                k = math.floor((t - hdr[i]["phase"]) / td)
                rec = periods[(i, k)]
                if rec["ok"]:
                    continue                  # re-acquisition: the producer is known on
                if rec["first"] is None:
                    rec["first"] = t - hdr[i]["phase"] - k * td
                rec["x"] += 1
                if a:
                    rec["ok"] = True
            elif p[0] == "E" and int(p[3]) == 0:
                fetch.append(dict(i=int(p[1]), age=float(p[4]), waiting=int(p[5])))
    return hdr, dict(periods), fetch
