"""Public tutorial loading boundary. Heavy playback and Blender code load elsewhere."""
from .loader import load, resolve


def load_tutorial(source=None, validate=None):
    """Load a built-in tutorial ID or lesson file through one stable API."""
    return load(source, validate)


def run_generation_worker(argv=None):
    """Run the isolated tutorial-generation worker's command-line entry point."""
    from .generation.worker import main
    return main(argv)
