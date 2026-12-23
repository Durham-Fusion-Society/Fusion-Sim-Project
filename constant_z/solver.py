"""Motion of a charged particle in a uniform field B = (0, 0, B0)."""

from dataclasses import dataclass

import numpy as np


@dataclass
class Particle:
    r0: tuple  # m
    v0: tuple  # m/s
    charge: float = -1.602176634e-19  # C
    mass: float = 9.1093837139e-31    # kg (electron, CODATA 2022)

    def kinetic_energy(self, v):
        return 0.5 * self.mass * np.sum(v**2, axis=-1)


class Simulation:
    def __init__(self, particle, B0):
        self.particle = particle
        self.B = np.array([0., 0., B0])
        self.qm = particle.charge / particle.mass

        # Positive omega means anticlockwise as seen from +z.
        self.omega = -self.qm * B0
        vx, vy, _ = particle.v0
        v_perp = np.hypot(vx, vy)
        if self.omega == 0 or v_perp == 0:
            raise ValueError("A gyro-orbit needs a field and a transverse velocity.")

        self.period = 2 * np.pi / abs(self.omega)
        self.radius = v_perp / abs(self.omega)
        self.centre = np.array(particle.r0[:2]) + np.array([-vy, vx]) / self.omega

    def analytical(self, t):
        x0, y0, z0 = self.particle.r0
        vx, vy, vz = self.particle.v0
        w = self.omega
        c, s = np.cos(w * t), np.sin(w * t)

        # Integrate the rotating velocity components to get the orbit.
        x = x0 + (vx * s - vy * (1 - c)) / w
        y = y0 + (vx * (1 - c) + vy * s) / w
        z = z0 + vz * t
        v = np.column_stack((vx * c - vy * s, vx * s + vy * c, np.full_like(c, vz)))
        return np.column_stack((x, y, z)), v

    def derivative(self, state):
        r, v = state
        return np.array([v, self.qm * np.cross(v, self.B)])

    def euler(self, state, dt):
        return state + dt * self.derivative(state)

    def rk4(self, state, dt):
        k1 = self.derivative(state)
        k2 = self.derivative(state + dt * k1 / 2)
        k3 = self.derivative(state + dt * k2 / 2)
        k4 = self.derivative(state + dt * k3)
        return state + dt * (k1 + 2*k2 + 2*k3 + k4) / 6

    def boris(self, state, dt):
        r, v = state
        t = 0.5 * dt * self.qm * self.B
        s = 2 * t / (1 + np.dot(t, t))
        v_prime = v + np.cross(v, t)
        v_new = v + np.cross(v_prime, s)

        # Drift for half a step on either side of the magnetic rotation.
        r_new = r + 0.5 * dt * (v + v_new)
        return np.array([r_new, v_new])

    def run(self, step, time):
        """Return positions and velocities on a uniformly spaced time grid."""
        dt = time[1] - time[0]
        states = np.empty((len(time), 2, 3))
        states[0] = [self.particle.r0, self.particle.v0]
        for i in range(len(time) - 1):
            states[i + 1] = step(states[i], dt)
        return states[:, 0], states[:, 1]
