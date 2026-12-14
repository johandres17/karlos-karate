__all__ = ["LibrePack", "STUDIO"]


def __getattr__(nombre: str):
    if nombre == "LibrePack":
        from karlos_libre.pack import LibrePack
        return LibrePack
    if nombre == "STUDIO":
        from karlos_libre.studio import STUDIO
        return STUDIO
    raise AttributeError(f"module 'karlos_libre' has no attribute {nombre!r}")
