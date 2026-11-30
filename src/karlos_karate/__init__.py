__all__ = ["KaratePack"]


def __getattr__(nombre: str):
    if nombre == "KaratePack":
        from karlos_karate.pack import KaratePack
        return KaratePack
    raise AttributeError(f"module 'karlos_karate' has no attribute {nombre!r}")
