COMBATE_S = 180.0
_PELDAÑOS = ("chui", "hansoku", "shikkaku")
DESCRIPCION_DE_SANCION = ("penalty records, actions stored with a linked prohibited act, and records whose category or "
                          "action contains " + ", ".join(f"“{p}”" for p in _PELDAÑOS[:-1])
                          + f" or “{_PELDAÑOS[-1]}” (ignoring case)")


def es_sancion(a) -> bool:
    texto = f"{a.category} {a.technique}".lower()
    ligada = bool((a.sport_specific_data or {}).get("sanction"))
    return bool(ligada or a.category == "PENALTY"
                or any(p in texto for p in _PELDAÑOS))


def _fase(activo: float) -> str:
    if activo <= COMBATE_S:
        return f"Minute_{int(activo // 60) + 1}"
    return "Atoshibaraku"
