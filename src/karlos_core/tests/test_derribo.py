from __future__ import annotations

from karlos_core.tests import apoyo_libro as libro_combate


def test_ya_no_existe_ninguna_pieza_de_la_regla():
    for retirada in ("derribo_vigente", "corta_la_tanda", "COMBINACION_S"):
        assert not hasattr(libro_combate, retirada)
