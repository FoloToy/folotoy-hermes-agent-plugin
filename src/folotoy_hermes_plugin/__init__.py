"""FoloToy Hermes plugin — MQTT bridge between FoloToy toys and Hermes agent."""
from .adapter import FolotoyAdapter, check_folotoy_requirements
from .config import FolotoyConfig

__all__ = ["FolotoyAdapter", "check_folotoy_requirements", "FolotoyConfig"]
__version__ = "0.1.0"
