"""
Features Package — Auto-discovery and version management
Ensures all features can be imported consistently.
"""

from pathlib import Path
from typing import Dict, List, Optional

FEATURE_VERSION = "2.0.0"
MIN_PYTHON_VERSION = (3, 10)

__all__ = [
    "list_available_features",
    "get_feature_version",
    "verify_requirements",
    "load_feature",
]


def list_available_features() -> List[str]:
    """List all available feature modules."""
    features_path = Path(__file__).parent
    features = []
    
    for file in features_path.glob("*.py"):
        if file.name.startswith("_") or file.name == "__init__.py":
            continue
        features.append(file.stem)
        
    return sorted(features)


def get_feature_version() -> str:
    """Get current features package version."""
    return FEATURE_VERSION


def verify_requirements() -> Dict[str, bool]:
    """Verify all required dependencies are installed."""
    requirements = {
        "Pillow": True,
        "spotipy": True,
        "elevenlabs": True,
        "pynput": True,
    }
        
    for package in requirements.keys():
        try:
            __import__(package)
        except ImportError:
            requirements[package] = False
            
    return requirements


def load_feature(name: str) -> Optional[type]:
    """Load a specific feature class."""
    try:
        import importlib
        
        module = importlib.import_module(f"features.{name}")
        
        # Find main class (usually ends with System, Handler, or Controller)
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                isinstance(attr, type)
                and attr.__name__.endswith(("System", "Handler", "Controller"))
            ):
                return attr
                
        return None
        
    except ImportError:
        return None


# Auto-discovery metadata
AVAILABLE_FEATURES = list_available_features()