from pathlib import Path

from karlos_core import catalogo
from karlos_salidas import libro_combate as libro


class ExportManager:
    def __init__(self):
        self.records = []
        self._bout_info = {}
        self._fps = 30.0
        self._fight_start = self._fight_end = self._fight_duration = None
        self._analisis = None
        self._tiempo_movimiento = None
        self._contexto = {}

    def set_records(self, records):
        self.records = list(records)

    def set_bout_info(self, bout_info):
        self._bout_info = dict(bout_info or {})

    def set_fps(self, fps):
        self._fps = fps if fps > 0 else 30.0

    def set_sport_id(self, sport_id):
        if sport_id != catalogo.activo().id:
            raise ValueError("The export sport must be active.")

    def set_fight_info(self, fight_start, fight_end, fight_duration):
        self._fight_start, self._fight_end, self._fight_duration = fight_start, fight_end, fight_duration

    def set_analisis(self, analisis):
        self._analisis = analisis

    def set_tiempo_movimiento(self, asaltos, fases, hueco_s=2.0, derivar=True):
        self._tiempo_movimiento = (asaltos, fases, hueco_s, derivar)

    def sin_tiempo_movimiento(self):
        self._tiempo_movimiento = None
        self._analisis = None

    def contexto(self, **kw):
        self._contexto = dict(kw)

    def sesion(self):
        info = dict(self._bout_info)
        if self._analisis:
            info["analysis"] = self._analisis
        kw = dict(self._contexto)
        if self._tiempo_movimiento:
            asaltos, fases, hueco, derivar = self._tiempo_movimiento
            kw.setdefault("asaltos_por_atleta" if isinstance(asaltos, dict) else "asaltos", asaltos)
            kw.setdefault("fases", fases)
            kw.update(hueco_s=hueco, derivar=derivar)
        return libro.preparar(self.records, bout_info=info, fps=self._fps, fight_start=self._fight_start,
                              fight_end=self._fight_end, fight_duration=self._fight_duration, **kw)

    def _collect_validation_issues(self):
        return libro.avisos(self.sesion())

    def export_xlsx(self, output_path=None, *, force=False):
        if not self.records:
            raise ValueError("No records to export.")
        ruta = Path(output_path or "Karlos.xlsx")
        libro.crear([self.sesion()], force=force).save(ruta)
        return str(ruta)

    @property
    def record_count(self):
        return len(self.records)
