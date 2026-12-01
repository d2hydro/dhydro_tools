import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def staged_output(path):
    """Publish a complete file exclusively from the destination filesystem."""
    with TemporaryDirectory(prefix=".dhydro-", dir=path.parent) as directory:
        temporary = Path(directory) / ("output" + path.suffix)
        yield temporary
        # Windows rename fails when the destination already exists.
        if os.name == "nt":
            temporary.rename(path)
        else:
            os.link(temporary, path)
