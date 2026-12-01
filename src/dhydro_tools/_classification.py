import re
from copy import deepcopy
from dataclasses import dataclass
from itertools import pairwise
from xml.etree import ElementTree as ET

import numpy as np

from ._styles import bundled_qml


@dataclass(frozen=True)
class Classification:
    """Set inclusive upper bounds in m/s and labels and colors for the legend."""

    upper_bounds: tuple[float, ...] = (5, 10, 20)
    labels: tuple[str, ...] = ("0–5 m/s", "> 5–10 m/s", "> 10–20 m/s", "> 20 m/s")
    colors: tuple[str, ...] = ("#008000", "#FFFF00", "#FFA500", "#FF0000")
    nodata_label: str = "No data"
    nodata_color: str = "#808080"

    def __post_init__(self):
        bounds = tuple(float(value) for value in self.upper_bounds)
        labels = tuple(self.labels)
        colors = tuple(self.colors)
        if (
            any(not np.isfinite(value) or value < 0 for value in bounds)
            or any(left >= right for left, right in pairwise(bounds))
        ):
            raise ValueError("Classification bounds must be finite, nonnegative and strictly increasing")
        if len(labels) != len(bounds) + 1 or len(colors) != len(labels):
            raise ValueError("Provide one more label and color than classification bounds")
        for label in (*labels, self.nodata_label):
            if (
                not isinstance(label, str) or not label.strip()
                or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", label)
            ):
                raise ValueError("Classification labels must be nonempty XML text")
        for color in (*colors, self.nodata_color):
            if not isinstance(color, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
                raise ValueError("Classification colors must be hex RGB values, e.g. #008000")
        object.__setattr__(self, "upper_bounds", bounds)
        object.__setattr__(self, "labels", labels)
        object.__setattr__(self, "colors", colors)

    def _classes(self, speed):
        ids = np.where(np.isfinite(speed), np.searchsorted(self.upper_bounds, speed, side="left") + 1, 0)
        labels = np.asarray((self.nodata_label, *self.labels), dtype=object)[ids]
        return ids, labels

    def _qml(self, layer):
        qgis = ET.fromstring(bundled_qml(f"{layer}.qml"))
        renderer = qgis.find("renderer-v2")
        renderer.set("type", "categorizedSymbol")
        renderer.set("attr", "class_id")
        symbols = renderer.find("symbols")
        template = symbols[0]
        symbols.remove(template)
        categories = ET.Element("categories")
        renderer.insert(0, categories)
        entries = [
            *zip(range(1, len(self.labels) + 1), self.labels, self.colors),
            (0, self.nodata_label, self.nodata_color),
        ]
        for class_id, label, color in entries:
            key = str(class_id)
            ET.SubElement(categories, "category", value=key, type="long",
                          label=label, symbol=key, render="true")
            symbol = deepcopy(template)
            symbol.set("name", key)
            color_property = "line_color" if symbol.get("type") == "line" else "color"
            color_option = symbol.find(f".//Option[@name='{color_property}']")
            if color_option is None:
                raise ValueError(f"{layer}.qml must define the symbol's {color_property} option")
            rgba = [int(color[start:start + 2], 16) for start in (1, 3, 5)] + [255]
            color_option.set("value", ",".join(map(str, rgba)))
            symbols.append(symbol)
        return ET.tostring(qgis, encoding="unicode")
