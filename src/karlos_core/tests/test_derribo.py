from __future__ import annotations

from karlos_karate import csv_combate


def test_ya_no_existe_ninguna_pieza_de_la_regla():
    for retirada in ("derribo_vigente", "corta_la_tanda", "COMBINACION_S"):
        assert not hasattr(csv_combate, retirada), retirada
