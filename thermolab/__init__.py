#Defines the Python package

from pathlib import Path


def data_path(filename: str) -> Path:
    """Use legacy root saved data if present, otherwise the organized data folder."""
    project = Path(__file__).resolve().parent.parent
    previous = project / filename
    if previous.exists():
        return previous
    return project / "data" / filename
