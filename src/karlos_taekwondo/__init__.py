__all__ = ["TaekwondoPack"]


def __getattr__(nombre: str):
    if nombre == "TaekwondoPack":
        from karlos_taekwondo.pack import TaekwondoPack
        return TaekwondoPack
    raise AttributeError(f"module 'karlos_taekwondo' has no attribute {nombre!r}")
