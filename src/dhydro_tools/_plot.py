from os.path import lexists
from pathlib import Path
from textwrap import wrap

import numpy as np
import pandas as pd
from netCDF4 import date2num, num2date

from ._output import staged_output
from ._timeseries import _series_label, read_fm_timeseries


def export_fm_plot(
    input_path, output_path, *, station=None, structure=None, node_id=None, edge_id=None, face_id=None,
    layer=None, source_index=None, xy=None, structure_type=None, domain=None,
    right_axis="velocity", signed_velocity=False, crs=None, native_id_only=False,
) -> Path:
    """Write a PNG or SVG of the stored series at one D-Flow FM location."""
    frame = _plot_data(
        input_path, output_path, station=station, structure=structure, node_id=node_id, edge_id=edge_id,
        face_id=face_id, layer=layer, source_index=source_index, xy=xy, structure_type=structure_type,
        domain=domain, right_axis=right_axis, signed_velocity=signed_velocity, crs=crs, native_id_only=native_id_only,
    )
    return _save_plot(frame, output_path)


def _plot_data(input_path, output_path, **options):
    path = Path(output_path).absolute()
    if path.suffix.casefold() not in (".png", ".svg"):
        raise ValueError(f"Output path must end in .png or .svg: {path}")
    if lexists(path):
        raise FileExistsError(f"Output already exists: {path}")
    return read_fm_timeseries(input_path, **options)


def _save_plot(frame, output_path):
    path = Path(output_path).absolute()
    figure = plot_time_series(frame)
    with staged_output(path) as temporary:
        figure.savefig(temporary, format=path.suffix[1:].casefold(), dpi=150)
    return path


def plot_time_series(frame):
    """Render a one-location DataFrame on a headless Matplotlib figure."""
    if not np.isfinite(frame.to_numpy()).any():
        raise ValueError("No valid samples to plot. " + " | ".join(frame.attrs["messages"]))
    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as error:
        raise RuntimeError("Plot export requires Matplotlib. Install dhydro-tools[plot] or use Pixi.") from error

    location = frame.attrs["location"]
    fields = frame.attrs["series"]
    messages = [line for message in frame.attrs["messages"] for line in wrap(message, 104)]
    figure = Figure(figsize=(10.5, 5 + 0.18 * len(messages)), layout="constrained")
    FigureCanvasAgg(figure)
    if messages:
        chart, caption = figure.subfigures(2, 1, height_ratios=(5, 0.18 * len(messages)))
        caption.text(0.06, 1, "\n".join(messages), va="top", fontsize=8)
    else:
        chart = figure
    chart.suptitle(_title(location))
    left = chart.subplots()
    right = left.twinx()
    x = _plot_time(left, frame.index, frame.attrs["time"]["calendar"])

    datums = {info.get("vertical_datum") for info in fields.values()
              if info["quantity"] in ("bed", "water") and info["status"] == "available"}
    datum = next(iter(datums)) if len(datums) == 1 else None
    left.set_ylabel(f"Elevation (m {datum})" if datum else "Elevation (m)")
    right_kind = location["right_axis"]
    right.set_ylabel("Discharge (m³/s)" if right_kind == "discharge" else "Velocity (m/s)")
    left.grid(axis="y", alpha=0.25)
    for column, info in fields.items():
        values = frame[column].to_numpy()
        if not np.isfinite(values).any():
            continue
        indices = info["sample_positions"]
        if indices is not None:
            values, times = values[indices], x[indices]
        else:
            times = x
        side = info["side"]
        label = _series_label(info)
        if side and info["location_kind"] in ("node", "face"):
            native = info["location_id"]
            detail = native if native is not None else f"#{info['source_index']}"
            label += f" · {info['location_kind']} {detail}"
        if info.get("vertical_datum") and info["vertical_datum"] != datum:
            label += f" ({info['vertical_datum']})"
        use_right = info["quantity"] in ("velocity", "discharge")
        axis = right if use_right else left
        color = {"bed": "#80563e", "water": "#146082"}.get(info["quantity"], "#a4362a")
        marker_indices = _isolated_samples(values)
        axis.plot(times, values, label=label, color=color,
                  linestyle="--" if side in ("end", "downstream") else "-",
                  marker="o" if marker_indices else None, markevery=marker_indices, markersize=3)

    _fill_water(left, x, frame, fields)
    left_handles, left_labels = left.get_legend_handles_labels()
    right_handles, right_labels = right.get_legend_handles_labels()
    if left_handles or right_handles:
        left.legend(left_handles + right_handles, left_labels + right_labels, loc="best", fontsize=8)
    if not right_handles:
        right.set_yticks([])
    if not left_handles:
        left.set_yticks([])
    return figure


def _fill_water(axis, x, frame, fields):
    beds = {info["side"]: column for column, info in fields.items() if info["quantity"] == "bed"}
    for water, info in fields.items():
        if info["quantity"] != "water" or info["side"] not in beds:
            continue
        bed = beds[info["side"]]
        if fields[bed].get("vertical_datum") != info.get("vertical_datum"):
            continue
        bottom, level = frame[bed].to_numpy(), frame[water].to_numpy()
        wet = np.isfinite(bottom) & np.isfinite(level) & (level > bottom)
        if np.any(wet[1:] & wet[:-1]):
            axis.fill_between(x, bottom, level, where=wet, color="#a6d8ee", alpha=0.48)


def _isolated_samples(values):
    valid = np.isfinite(values)
    return np.flatnonzero(valid & ~np.r_[False, valid[:-1]] & ~np.r_[valid[1:], False]).tolist()


def _plot_time(axis, index, calendar):
    from matplotlib.dates import AutoDateLocator, ConciseDateFormatter, DateFormatter
    from matplotlib.ticker import FuncFormatter, MaxNLocator

    if isinstance(index, pd.DatetimeIndex):
        axis.set_xlabel("Simulation time (UTC)")
        if len(index) == 1:
            axis.set_xticks(index)
            axis.xaxis.set_major_formatter(DateFormatter("%Y-%m-%d %H:%M:%S"))
            axis.set_xlim(index[0] - pd.Timedelta(minutes=1), index[0] + pd.Timedelta(minutes=1))
        else:
            locator = AutoDateLocator(minticks=3, maxticks=8)
            axis.xaxis.set_major_locator(locator)
            axis.xaxis.set_major_formatter(ConciseDateFormatter(locator))
        return index.to_numpy()

    axis.set_xlabel(f"Simulation time ({calendar} calendar)")
    units = f"seconds since {index[0].isoformat()}"
    x = np.asarray(date2num(index.to_numpy(), units, calendar), dtype=float)
    if len(index) == 1:
        axis.set_xticks([x[0]])
        axis.set_xlim(x[0] - 60, x[0] + 60)
    else:
        axis.xaxis.set_major_locator(MaxNLocator(nbins=5))
    axis.xaxis.set_major_formatter(FuncFormatter(
        lambda value, _: num2date(value, units, calendar).isoformat().replace("T", "\n")
    ))
    return x


def _title(location):
    selected = location["id"]
    if selected is None:
        selected = f"source index {location['source_index']}"
    kind = location.get("structure_type", location["kind"])
    if location.get("domain"):
        kind = f"{location['domain'].upper()} {kind}"
    source = f"{location['source'].upper()} · {Path(location['file']).name}"
    xy = location.get("requested_xy")
    if xy is not None:
        source += f" · Contains XY ({xy[0]:g}, {xy[1]:g})"
    return f"{kind[0].upper() + kind[1:]} {selected}\n{source}"
