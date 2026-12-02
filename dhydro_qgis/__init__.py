def classFactory(iface):
    """Create the QGIS plugin."""
    from .plugin import DHydroPlugin

    return DHydroPlugin(iface)
