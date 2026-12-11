"""Built-in tutorial identifiers and their manifests."""
from pathlib import Path

CONTENT = Path(__file__).resolve().parent / 'content'
DEFAULT_TUTORIAL = 'phone_stand'


def manifest_path(ident):
    path = CONTENT / str(ident) / 'manifest.json'
    if not path.is_file():
        raise FileNotFoundError('Unknown tutorial: ' + str(ident))
    return path
