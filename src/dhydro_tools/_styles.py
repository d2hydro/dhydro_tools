import sqlite3
from contextlib import closing
from importlib.resources import files


def write_styles(path, layer_styles):
    """Embed the bundled QML for each layer as its default GeoPackage style."""
    qml_by_layer = {}
    for layer, fallback in layer_styles.items():
        qml_by_layer[layer] = bundled_qml(f"{layer}.qml", fallback)
    write_qml_styles(path, qml_by_layer, description="D-HYDRO model inspection")


def bundled_qml(name, fallback=None):
    styles = files("dhydro_tools").joinpath("styles")
    resource = styles.joinpath(name)
    if fallback is not None and not resource.is_file():
        resource = styles.joinpath(fallback)
    return resource.read_text(encoding="utf-8")


def write_qml_styles(path, layer_styles, *, description):
    """Save resolved QML documents as the default styles for their layers."""
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("""
            CREATE TABLE layer_styles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                f_table_catalog TEXT,
                f_table_schema TEXT,
                f_table_name TEXT,
                f_geometry_column TEXT,
                styleName TEXT,
                styleQML TEXT,
                styleSLD TEXT,
                useAsDefault BOOLEAN,
                description TEXT,
                owner TEXT,
                ui TEXT,
                update_time DATETIME DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            )
        """)
        connection.execute("""
            INSERT INTO gpkg_contents (table_name, data_type, identifier, description)
            VALUES ('layer_styles', 'attributes', 'layer_styles', 'QGIS layer styles')
        """)
        for layer, qml in layer_styles.items():
            geometry_column, = connection.execute(
                "SELECT column_name FROM gpkg_geometry_columns WHERE table_name = ?",
                (layer,),
            ).fetchone()
            connection.execute("""
                INSERT INTO layer_styles (
                    f_table_catalog, f_table_schema, f_table_name, f_geometry_column,
                    styleName, styleQML, useAsDefault, description
                )
                VALUES ('', '', ?, ?, ?, ?, 1, ?)
            """, (layer, geometry_column, layer, qml, description))
