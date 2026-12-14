__all__ = ["KickboxingPack"]


def __getattr__(nombre: str):
    if nombre == "KickboxingPack":
        from karlos_kickboxing.pack import KickboxingPack
        return KickboxingPack
    raise AttributeError(f"module 'karlos_kickboxing' has no attribute {nombre!r}")
