#!/usr/bin/env python3
"""Sink-to-ambient model for a small finned aluminium module in still air.

* natural convection between fins: Bar-Cohen & Rohsenow isothermal parallel-plate
  correlation (composite Elenbaas form); outer faces: vertical/horizontal plate
  correlations; all with fin efficiency
* grey-body radiation from the envelope (fin channels radiate mostly to each other,
  so only the envelope area is counted)
* lumped transient for TX/RX duty cycling (thermal mass of the aluminium + board)

All of this is first-order engineering correlation, good to roughly +/-20 %.
"""
import math
from dataclasses import dataclass

import numpy as np

G = 9.81
SIGMA = 5.670e-8


def air(T):
    """Air properties at film temperature T [K]: k, nu, alpha, beta, Pr."""
    k = 0.02624 * (T / 300) ** 0.8646
    nu = 1.568e-5 * (T / 300) ** 1.778
    alpha = 2.216e-5 * (T / 300) ** 1.80
    return k, nu, alpha, 1 / T, nu / alpha


@dataclass
class FinnedSink:
    length: float          # mm, along fins (flow direction when mounted with fins vertical)
    width: float           # mm, across fins
    base_t: float          # mm, base plate thickness
    fin_h: float           # mm
    fin_t: float           # mm
    n_fins: int
    extra_area_mm2: float = 0.0   # other exposed envelope area (lid, side walls) at ~sink temperature
    emissivity: float = 0.85      # black anodised
    k_al: float = 167.0           # 6061-T6
    rho_c: float = 2700 * 896     # J/m^3/K
    extra_heat_capacity: float = 0.0  # J/K (lid, board, connectors)

    @property
    def spacing(self):
        return (self.width - self.n_fins * self.fin_t) / (self.n_fins - 1) if self.n_fins > 1 else self.width

    def heat_capacity(self):
        vol = self.length * self.width * self.base_t + self.n_fins * self.fin_h * self.fin_t * self.length
        return vol * 1e-9 * self.rho_c + self.extra_heat_capacity

    def mass_g(self):
        vol = self.length * self.width * self.base_t + self.n_fins * self.fin_h * self.fin_t * self.length
        return vol * 1e-9 * 2700 * 1e3

    def q_out(self, dT, T_amb=313.15):
        """Heat rejected [W] at sink rise dT [K] over ambient."""
        if dT <= 0:
            return 0.0
        Ts = T_amb + dT
        k, nu, alpha, beta, Pr = air((Ts + T_amb) / 2)
        L = self.length * 1e-3
        s = self.spacing * 1e-3
        H = self.fin_h * 1e-3
        # channels between fins
        q_fin = 0.0
        if self.n_fins > 1 and H > 0:
            El = G * beta * dT * s ** 4 / (nu * alpha * L)
            Nu_s = (576 / El ** 2 + 2.873 / math.sqrt(El)) ** -0.5
            h = Nu_s * k / s
            m = math.sqrt(2 * h / (self.k_al * self.fin_t * 1e-3))
            eta = math.tanh(m * H) / (m * H)
            a_fin = 2 * H * L * (self.n_fins - 1) * eta + s * L * (self.n_fins - 1)
            q_fin = h * a_fin * dT
        # outer envelope (two outer fin faces + extra area) as vertical plates of height L
        Ra = G * beta * dT * L ** 3 / (nu * alpha)
        Nu_L = 0.68 + 0.67 * Ra ** 0.25 / (1 + (0.492 / Pr) ** (9 / 16)) ** (4 / 9)
        h_o = Nu_L * k / L
        a_out = (2 * (H + self.base_t * 1e-3) * L) + self.extra_area_mm2 * 1e-6
        q_out = h_o * a_out * dT
        # radiation from the envelope
        a_env = (self.width * self.length + 2 * (self.fin_h + self.base_t) * (self.length + self.width)) * 1e-6 + self.extra_area_mm2 * 1e-6
        q_rad = self.emissivity * SIGMA * a_env * (Ts ** 4 - T_amb ** 4)
        return q_fin + q_out + q_rad

    def rise(self, P, T_amb=313.15):
        lo, hi = 0.0, 400.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if self.q_out(mid, T_amb) < P:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def theta(self, P, T_amb=313.15):
        return self.rise(P, T_amb) / P

    def transient(self, p_tx, t_tx, t_rx, n_cycles=30, p_rx=0.0, T_amb=313.15, dt=0.5):
        """Lumped sink temperature rise vs time for a TX/RX cycle. Returns (t, dT)."""
        C = self.heat_capacity()
        T = 0.0
        ts, Ts = [0.0], [0.0]
        t = 0.0
        for _ in range(n_cycles):
            for (dur, p) in ((t_tx, p_tx), (t_rx, p_rx)):
                for _ in range(int(dur / dt)):
                    T += (p - self.q_out(T, T_amb)) * dt / C
                    t += dt
                    ts.append(t)
                    Ts.append(T)
        return np.array(ts), np.array(Ts)


def optimum_spacing(length_mm, dT=40.0, T_amb=313.15):
    """Bar-Cohen/Rohsenow optimum fin spacing for isothermal plates [mm]."""
    k, nu, alpha, beta, Pr = air(T_amb + dT / 2)
    L = length_mm * 1e-3
    return 2.714 * (nu * alpha * L / (G * beta * dT)) ** 0.25 * 1e3


if __name__ == "__main__":
    hs = FinnedSink(length=40, width=24, base_t=3, fin_h=8, fin_t=1.2, n_fins=6, extra_area_mm2=2 * 40 * 10 + 40 * 24)
    for P in (1, 2, 3.3):
        print(f"P={P} W  rise={hs.rise(P):.1f} K  theta={hs.theta(P):.1f} K/W")
    print("optimum spacing", round(optimum_spacing(40), 2), "mm; mass", round(hs.mass_g(), 1), "g; C", round(hs.heat_capacity(), 1), "J/K")
