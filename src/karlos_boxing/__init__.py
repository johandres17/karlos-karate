__all__ = ["BoxingPack"]


def __getattr__(nombre: str):
    if nombre == "BoxingPack":
        from karlos_boxing.pack import BoxingPack
        return BoxingPack
    raise AttributeError(f"module 'karlos_boxing' has no attribute {nombre!r}")
