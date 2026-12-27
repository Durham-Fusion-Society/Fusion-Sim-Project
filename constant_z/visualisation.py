from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.ticker import MaxNLocator

colours = {"Euler": "#bc4c22", "RK4": "#158160", "Boris": "#2166a2"}
blue = colours["Boris"]

plt.rcParams.update({
    "font.family": "serif", "mathtext.fontset": "dejavuserif", "font.size": 11,
    "axes.grid": True, "grid.color": "0.88", "grid.linewidth": 0.6,
    "axes.linewidth": 0.7, "legend.frameon": False, "savefig.dpi": 300,
    "figure.constrained_layout.w_pad": 0.13, "figure.constrained_layout.h_pad": 0.12,
})


def helix(data, zoom=1.24):
    """Draw the same Boris sample in 3D and in the xy plane."""
    time = data["time"] * 1e9
    x, y, z = data["Boris_r"].T * 1e3
    cx, cy = data["centre"] * 1e3
    radius = np.hypot(x[0] - cx, y[0] - cy)
    B = data["B"][2] * 1e3

    fig = plt.figure(figsize=(10, 4.6))
    ax = fig.add_axes([.023, .06, .51, .87], projection="3d", proj_type="ortho")
    xy = fig.add_axes([.655, .13, .32, .72], aspect="equal")

    # Put the long axis of the helix across the page.
    ax.view_init(elev=24, azim=-47, vertical_axis="y")
    width = 2.5 * radius
    ax.set_xlim(cx - width/2, cx + width/2)
    ax.set_ylim(cy - width/2, cy + width/2)
    ax.set_zlim(z.min() - radius/2, z.max() + radius/2)
    ax.set_box_aspect((width, width, np.ptp(z) + radius), zoom=zoom)
    ax.set_title(f"Electron trajectory ($B_z = {B:g}$ mT)", y=1)
    ax.set_xlabel("$x$ (mm)", labelpad=4)
    ax.set_ylabel("$y$ (mm)", labelpad=2)
    ax.set_zlabel("$z$ (mm)", labelpad=8)
    ax.tick_params(pad=0)
    ax.xaxis.set_major_locator(MaxNLocator(3))
    ax.yaxis.set_major_locator(MaxNLocator(3))
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.fill = False

    start, end = (z.min(), z.max()) if B > 0 else (z.max(), z.min())
    end += np.sign(B) * radius / 2
    ax.quiver(cx, cy, start, 0, 0, end - start, color=".3", lw=1, arrow_length_ratio=.04)
    ax.text(cx, cy, end, "$B$", fontsize=13)
    ax.plot(x, y, z, color="0.8", lw=1)
    trail, = ax.plot([], [], [], color=blue, lw=2)
    spoke, = ax.plot([], [], [], "--", color=".35", lw=1)
    dot, = ax.plot([], [], [], "o", color="#bd3b19", ms=9, mec="white")
    clock = ax.text2D(0, .075, "", transform=ax.transAxes)

    xy.set_title("View from $+z$", pad=14)
    xy.set(xlabel="$x$ (mm)", ylabel="$y$ (mm)")
    xy.yaxis.set_major_locator(MaxNLocator(5))
    xy.plot(x, y, color=blue)
    xy.plot(cx, cy, "+", color=".25", ms=9)
    xy.margins(.12)
    radial, = xy.plot([], [], "--", color=".35", lw=1)
    point, = xy.plot([], [], "o", color="#bd3b19", ms=9, mec="white")

    def update(i):
        trail.set_data_3d(x[:i+1], y[:i+1], z[:i+1])
        spoke.set_data_3d([cx, x[i]], [cy, y[i]], [z[i], z[i]])
        dot.set_data_3d([x[i]], [y[i]], [z[i]])
        radial.set_data([cx, x[i]], [cy, y[i]])
        point.set_data([x[i]], [y[i]])
        clock.set_text(f"$t = {time[i]:.2f}$ ns")

    update(len(time) - 1)
    frames = np.linspace(0, len(time) - 1, min(len(time), 257), dtype=int)
    return fig, FuncAnimation(fig, update, frames=frames, interval=30)


def transverse_orbits(data, n):
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.7), sharex=True, sharey=True)
    exact = (data["Analytical_r"][:n+1, :2] - data["centre"]) * 1e3
    limit = 0
    for ax, (name, colour) in zip(axes, colours.items()):
        x, y = (data[name + "_r"][:, :2] - data["centre"]).T * 1e3
        limit = max(limit, np.max(np.abs(x)), np.max(np.abs(y)))
        ax.plot(x, y, color=colour, lw=2)
        ax.plot(*exact.T, "k--", lw=1.1, label="Analytical orbit")
        ax.plot(x[0], y[0], "o", ms=10, mfc="white", mec="black", label="Start")
        ax.plot(x[-1], y[-1], "ko", ms=5, label="End")
        ax.set(title=name, xlabel="$x-x_c$ (mm)", aspect="equal")

    limit *= 1.1
    axes[0].set(xlim=(-limit, limit), ylim=(-limit, limit), ylabel="$y-y_c$ (mm)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3)
    fig.tight_layout(rect=(0, .13, 1, 1))
    return fig


def position_error(data, turns, n):
    fig, ax = plt.subplots(figsize=(7, 4.4), layout="constrained")
    for name, marker in zip(colours, ["s", "^", "o"]):
        dr = data[name + "_r"] - data["Analytical_r"]
        distance = np.linalg.norm(dr, axis=1)
        # The shared zero at t = 0 cannot be plotted on a log scale.
        ax.semilogy(turns[1:], distance[1:], color=colours[name], label=name,
                    marker=marker, markevery=(n-1, n), ms=5)
    ax.set(xlabel="Time ($t/T_c$)", ylabel="3D position error (m)")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend()
    return fig


def energy_error(data, turns, electron):
    fig, axes = plt.subplots(1, 3, figsize=(11, 4), sharex=True, layout="constrained")
    for ax, (name, colour) in zip(axes, colours.items()):
        k = electron.kinetic_energy(data[name + "_v"])
        ax.axhline(0, ls="--", color=".45", lw=1)
        ax.plot(turns, (k - k[0]) / k[0], color=colour)
        ax.set_title(name, pad=20)
        ax.set_xlabel("Time ($t/T_c$)")
        ax.ticklabel_format(axis="y", scilimits=(-3, 3), useMathText=True)
        ax.yaxis.get_offset_text().set_fontsize(12)
    axes[0].xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    axes[0].set_ylabel("Relative energy error $(K-K_0)/K_0$")
    return fig


def convergence(rows):
    fig, ax = plt.subplots(figsize=(6.5, 4.3), layout="constrained")
    for name, marker in zip(colours, ["s", "^", "o"]):
        runs = [row for row in rows if row["method"] == name]
        dt = [row["dt_s"] * 1e12 for row in runs]
        error = [row["max_position_error_m"] for row in runs]
        order = np.log2(error[-2] / error[-1])
        ax.loglog(dt, error, marker=marker, color=colours[name], label=f"{name} ($p={order:.2f}$)")
    ax.set_xticks(dt, [f"{h:.2f}" for h in dt])
    ax.minorticks_off()
    ax.set(xlabel="Time step (ps)", ylabel="Maximum position error (m)")
    ax.legend()
    return fig


def make_figures(data, rows, sim, output):
    n = rows[0]["steps_per_period"]
    turns = data["time"] / sim.period
    figures = {
        "projection_xy.png": transverse_orbits(data, n),
        "trajectories.png": position_error(data, turns, n),
        "energy_error.png": energy_error(data, turns, sim.particle),
        "convergence.png": convergence(rows),
    }
    for filename, fig in figures.items():
        fig.savefig(output / filename)
        plt.close(fig)

    fig, movie = helix(data)
    fig.savefig(output / "helix.png")
    movie.save(output / "helix.gif", writer="pillow", fps=33, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    with np.load(Path(__file__).parent / "results" / "baseline.npz") as data:
        fig, movie = helix(data, zoom=1)

    paused = False

    def keypress(event):
        global paused
        if event.key == " ":
            paused = not paused
            if paused:
                movie.pause()
            else:
                movie.resume()

    fig.canvas.mpl_connect("key_press_event", keypress)
    plt.show()
