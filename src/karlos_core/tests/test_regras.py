from __future__ import annotations


from karlos_core.models import regras
from karlos_core.models.annotation import Annotation

FPS = 30.0


def _a(atleta, categoria, tecnica, f0, f1, nivel=""):
    return Annotation(athlete=atleta, category=categoria, subcategory="",
                      technique=tecnica, level=nivel, score="",
                      f_start=f0, f_end=f1, duration_s=(f1 - f0) / FPS, round=1)


def _parada(atleta, f0, f1):
    return _a(atleta, "REFEREE STOP", "Referee", f0, f1)


class TestLasReglasRetiradas:
    def test_ninguna_de_las_cinco_sigue_en_pie(self):
        for retirada in ("finta_a_extender",
                         "finta_corta",
                         "ataque_rival_reciente",
                         "prohibida_en_pausa",
                         "parada_que_contiene",
                         "parada_solapada"):
            assert not hasattr(regras, retirada), retirada

    def test_los_numeros_de_la_calibracion_se_quedan_como_referencia(self):
        assert regras.TANDA_S == 1.5
        assert regras.FINTA_MIN_REFERENCIA == 8
        assert regras.ESQUIVA_JANELA_S == 1.0

    def test_tampoco_queda_la_auditoria_de_huecos(self):
        assert not hasattr(regras, "lacunas")


class TestNadaSeJunta:
    def test_la_regla_de_juntar_fintas_ya_no_existe(self):
        assert not hasattr(regras, "finta_a_extender")

    def test_el_flujo_no_alarga_ninguna_anotacion(self):
        import inspect
        from karlos_core.controllers import annotation_flow_controller as afc
        fuente = inspect.getsource(afc)
        assert "finta_a_extender" not in fuente
        assert "ExtenderAnotacionCommand" not in fuente


class TestNingunaFintaSeRechaza:
    def test_ya_no_hay_regla_que_juzgue_la_duracion(self):
        assert not hasattr(regras, "finta_corta")
        assert not hasattr(regras, "FINTA_MIN_FRAMES")

    def test_el_ocho_sigue_como_referencia_de_la_calibracion(self):
        assert regras.FINTA_MIN_REFERENCIA == 8
