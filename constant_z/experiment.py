import csv
from pathlib import Path

import numpy as np

from solver import Particle, Simulation
from visualisation import make_figures

# Initial conditions in SI units
electron = Particle(r0=(0, 0, 0), v0=(1e6, 0, 4e5))
B0 = 0.010  # T
periods = 4
steps_per_period = 128
output = Path(__file__).parent / "results"


def measure(sim, time, r, v, exact):
    distance = np.linalg.norm(r - exact, axis=1)
    radius = np.linalg.norm(r[:, :2] - sim.centre, axis=1)
    energy = sim.particle.kinetic_energy(v)
    energy_error = (energy - energy[0]) / energy[0]
    phase = np.unwrap(np.arctan2(v[:, 1], v[:, 0]))
    angle = phase[-1] - phase[0]
    period = 2 * np.pi * time[-1] / abs(angle)

    return {
        "max_position_error_m": distance.max(),
        "final_radius_m": radius[-1],
        "max_rel_radius_error": np.max(np.abs(radius - sim.radius)) / sim.radius,
        "period_s": period,
        "rel_period_error": (period - sim.period) / sim.period,
        "phase_error_rad": angle - sim.omega * time[-1],
        "final_rel_energy_error": energy_error[-1],
        "max_abs_rel_energy_error": np.max(np.abs(energy_error)),
        "max_vz_error_m_s": np.max(np.abs(v[:, 2] - sim.particle.v0[2])),
    }


def compare(sim, n):
    """Run all three methods with n steps per cyclotron period."""
    if n < 4 or periods < 1:
        raise ValueError("Use at least one period with four or more steps.")
    dt = sim.period / n
    time = np.arange(periods * n + 1) * dt
    data = {"time": time, "B": sim.B, "centre": sim.centre}
    data["Analytical_r"], data["Analytical_v"] = sim.analytical(time)

    rows = []
    methods = {"Euler": sim.euler, "RK4": sim.rk4, "Boris": sim.boris}
    for name, step in methods.items():
        r, v = sim.run(step, time)
        data[name + "_r"] = r
        data[name + "_v"] = v
        row = {"method": name, "steps_per_period": n, "dt_s": dt}
        row.update(measure(sim, time, r, v, data["Analytical_r"]))
        rows.append(row)
    return data, rows


def main():
    sim = Simulation(electron, B0)
    print(f"Larmor radius = {sim.radius * 1e3:.6f} mm")
    print(f"Cyclotron period = {sim.period * 1e9:.6f} ns")
    baseline, rows = compare(sim, steps_per_period)
    for factor in (2, 4, 8):
        _, finer = compare(sim, factor * steps_per_period)
        rows.extend(finer)

    print("   N   Method   max dr (m)  max |dR|/R   dT/T    max |dK|/K   max |dvz| (m/s)")
    for row in rows:
        print("{steps_per_period:4}   {method:5}   {max_position_error_m:9.2e}"
              "   {max_rel_radius_error:9.2e}  {rel_period_error:9.2e}"
              "    {max_abs_rel_energy_error:9.2e}   {max_vz_error_m_s:9.2e}".format(**row))

    output.mkdir(exist_ok=True)
    np.savez_compressed(output / "baseline.npz", **baseline)
    with (output / "comparison.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    make_figures(baseline, rows, sim, output)


if __name__ == "__main__":
    main()
