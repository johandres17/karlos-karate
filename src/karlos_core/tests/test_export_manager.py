from __future__ import annotations

import pytest
from openpyxl import load_workbook

from karlos_core.tests.apoyo_libro import celdas

from karlos_salidas.export_manager import ExportManager
from karlos_core.models.annotation import Annotation
from karlos_core.utils.merge_utils import (
    migrate_legacy_combined_levels,
    parse_combined_level,
)


def _legacy_row() -> Annotation:
    return Annotation(
        athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
        technique="Kizami Tsuki",
        level="Stance: Lead | Target: Jodan | Action: Direct",
        score="CONNECTED", f_start=100, f_end=130, duration_s=1.0,
    )


def _clean_row() -> Annotation:
    return Annotation(
        athlete="AO", category="ATTACK", subcategory="KICK TECHNIQUES",
        technique="Mawashi Geri", level="Jodan",
        f_start=200, f_end=230, duration_s=1.0,
        sport_specific_data={"sequence_id": "SEQ_001"},
    )


def _manager(records, sport_id="karate") -> ExportManager:
    em = ExportManager()
    em.set_records(records)
    em.set_sport_id(sport_id)
    em.set_bout_info({"athlete_a_name": "A", "athlete_b_name": "B"})
    return em


class TestMigrateLegacyCombinedLevels:
    def test_combined_string_is_split(self):
        ann = _legacy_row()
        assert migrate_legacy_combined_levels([ann]) == 1
        assert ann.stance == "Lead"
        assert ann.target == "Jodan"
        assert ann.sport_specific_data["action_type"] == "Direct"
        assert ann.level == ""

    def test_karate_combined_string_keeps_level(self):
        ann = Annotation(
            athlete="AKA", category="ATTACK", subcategory="HAND",
            technique="Gyaku-tsuki",
            level="Stance: Rear | Level: Jodan | Action: Direct",
        )
        migrate_legacy_combined_levels([ann])
        assert ann.level == "Jodan"
        assert ann.stance == "Rear"

    def test_feint_limb_becomes_level(self):
        ann = Annotation(
            athlete="AO", category="TACTICS", subcategory="TACTICS",
            technique="Feint", level="Stance: Lead | Limb: Lead Leg",
        )
        migrate_legacy_combined_levels([ann])
        assert ann.level == "Lead Leg"

    def test_clean_rows_untouched(self):
        ann = _clean_row()
        assert migrate_legacy_combined_levels([ann]) == 0
        assert ann.level == "Jodan"

    def test_existing_fields_not_overwritten(self):
        ann = _legacy_row()
        ann.stance = "Rear"
        migrate_legacy_combined_levels([ann])
        assert ann.stance == "Rear"
        assert ann.target == "Jodan"

    def test_parse_combined_level_components(self):
        parsed = parse_combined_level("Stance: Lead | Target: Jodan | Action: Direct")
        assert parsed == {"stance": "Lead", "target": "Jodan", "action": "Direct"}


class TestValidation:
    def test_strict_export_aborts_on_combined_level(self, tmp_path):
        em = _manager([_legacy_row()])
        with pytest.raises(ValueError, match="unparsed"):
            em.export_xlsx(str(tmp_path / "out.xlsx"))

    def test_all_issues_collected_not_just_first(self):
        em = _manager([_legacy_row(), _legacy_row()])
        issues = em._collect_validation_issues()
        assert len(issues) == 2
        assert all("unparsed" in i for i in issues)
        assert [i[:6] for i in issues] == ["Row 0:", "Row 1:"]

    def test_clean_records_have_no_issues(self):
        em = _manager([_clean_row()])
        assert em._collect_validation_issues() == []


class TestExportXlsx:
    def test_plain_export_has_no_technical_tactical_analysis_sheet(self, tmp_path):
        em = _manager([_clean_row()], sport_id="karate")
        wb = load_workbook(em.export_xlsx(str(tmp_path / "karate.xlsx")))
        assert "Technical-Tactical Analysis" not in wb.sheetnames

    def test_force_export_writes_warnings_sheet(self, tmp_path):
        em = _manager([_legacy_row(), _legacy_row(), _clean_row()])
        saved = em.export_xlsx(str(tmp_path / "forced.xlsx"), force=True)
        wb = load_workbook(saved)
        rows = list(wb["validation"].iter_rows(values_only=True))
        assert rows[0] == ("session_key", "issue_n", "issue")
        assert len(rows) == 3
        assert [r[1] for r in rows[1:]] == [1, 2]

    def test_force_export_clean_data_has_no_warnings_sheet(self, tmp_path):
        em = _manager([_clean_row()])
        wb = load_workbook(em.export_xlsx(str(tmp_path / "clean.xlsx"), force=True))
        assert wb["validation"].max_row == 1

    def test_export_without_records_raises(self, tmp_path):
        em = ExportManager()
        em.set_records([])
        with pytest.raises(ValueError):
            em.export_xlsx(str(tmp_path / "empty.xlsx"))


class TestExportBook:
    def test_book_written_with_rows(self, tmp_path):
        em = _manager([_clean_row()])
        saved = em.export_xlsx(str(tmp_path / "out.xlsx"))
        assert saved.endswith("out.xlsx")
        assert [f["action"] for f in celdas(saved)["events"]] == ["Mawashi Geri"]

    def test_events_sheet_has_one_bold_header_row(self, tmp_path):
        from karlos_salidas.esquema_libro import BASE
        em = _manager([_clean_row()])
        ws = load_workbook(em.export_xlsx(str(tmp_path / "header.xlsx")))["events"]
        cabecera = [c.value for c in ws[1]]
        assert cabecera[:len(BASE["events"])] == [c.nombre for c in BASE["events"]]
        assert all(c.font.bold for c in ws[1])
        assert ws.max_row == 2
        assert ws.cell(2, cabecera.index("action") + 1).value == "Mawashi Geri"

    @staticmethod
    def _bout(em, path) -> dict:
        em.set_fight_info(0, 3000, 100.0)
        (fila,) = celdas(em.export_xlsx(str(path)))["bouts"]
        return fila

    TIEMPOS = ("active_time_s", "stopped_time_s", "athlete_a_active_time_s", "athlete_a_stopped_time_s",
               "athlete_b_active_time_s", "athlete_b_stopped_time_s")

    @pytest.mark.parametrize("analysis", ["time_motion", "technical_tactical"])
    def test_time_summary_is_left_out_without_referee_stop_rows(self, tmp_path, analysis):
        em = _manager([_clean_row()])
        em.set_bout_info({"analysis": analysis})
        em.set_analisis(analysis)
        fila = self._bout(em, tmp_path / f"{analysis}.xlsx")
        assert fila["fight_duration_s"] == 100.0
        assert all(fila[k] is None for k in self.TIEMPOS)

    def test_time_summary_stays_in_the_combined_record(self, tmp_path):
        em = _manager([_clean_row()])
        em.set_analisis("complete")
        fila = self._bout(em, tmp_path / "complete.xlsx")
        assert fila["stopped_time_s"] == 0.0 and fila["active_time_s"] == 100.0
        assert all(fila[k] is not None for k in self.TIEMPOS)
