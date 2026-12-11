from __future__ import annotations

import json
import logging
import os as _os
import shutil
import uuid
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path
from time import time as _time
from typing import Any, Optional

from karlos_core.models.annotation import Annotation
from karlos_core.identidad import CARPETA_POR_DEFECTO


class SesionDeOtroDeporte(OSError):
    def __init__(self, ruta: Path, deporte: str) -> None:
        super().__init__(f"{ruta.name} belongs to {deporte}")
        self.ruta = ruta
        self.deporte = deporte


class SessionManager:
    SESSION_EXT = ".karlos"

    _cuaderno: str = ""
    _SUFIJOS = {"time_motion": "tm", "technical_tactical": "tt"}

    @staticmethod
    def poner_cuaderno(analisis: str) -> None:
        SessionManager._cuaderno = SessionManager._SUFIJOS.get(analisis or "", "")

    @staticmethod
    def cuaderno() -> str:
        return SessionManager._cuaderno

    @staticmethod
    def deporte_de_ruta(ruta: Path | None) -> str | None:
        from karlos_core.formato import deporte_del_registro
        if ruta is None or not Path(ruta).exists():
            return None
        return deporte_del_registro(SessionManager._load_from_path(Path(ruta)))

    @staticmethod
    def deporte_ajeno(ruta: Path | None) -> str | None:
        from karlos_core import catalogo
        from karlos_core.deporte import identidad_de
        deporte = SessionManager.deporte_de_ruta(ruta)
        if deporte is None:
            return None
        if deporte != catalogo.activo().id:
            return deporte
        propia = identidad_de(catalogo.activo())
        if propia is None:
            return None
        esquema = SessionManager.protocolo_de_ruta(ruta) or {}
        suya = (esquema.get("fingerprint"), esquema.get("name"), esquema.get("version"))
        return None if suya == propia else deporte

    @staticmethod
    def protocolo_de_ruta(ruta: Path | None) -> dict | None:
        if ruta is None or not Path(ruta).exists():
            return None
        datos = SessionManager._load_from_path(Path(ruta))
        if not isinstance(datos, dict):
            return None
        esquema = datos.get("protocolo")
        return esquema if isinstance(esquema, dict) else None

    @staticmethod
    def migrar_al_cuaderno(video_path: str, evaluator_id: str = "default",
                           occasion: int = 1) -> bool:
        cuaderno = SessionManager._cuaderno
        if not cuaderno:
            return False
        destino = SessionManager._session_path(video_path, evaluator_id, occasion)
        if destino.exists():
            return False
        video = Path(video_path)
        origen = video.parent / ".karlos_sessions" / (
            f"{video.stem}__{evaluator_id}__{occasion}{SessionManager.SESSION_EXT}")
        if not origen.exists():
            return False
        if SessionManager.deporte_ajeno(origen) is not None:
            return False
        try:
            datos = json.loads(origen.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return False
        analisis = (datos.get("bout_info") or {}).get("analysis", "")
        if SessionManager._SUFIJOS.get(analisis) != cuaderno:
            return False
        filas = datos.get("annotations") or []
        if cuaderno == "tm":
            propio = all(f.get("category") == "PHASE" for f in filas)
        else:
            propio = all(f.get("category") != "PHASE"
                         and f.get("f_start") == f.get("f_end") for f in filas)
        if not propio:
            return False
        SessionManager._backup_version(origen)
        _os.replace(origen, destino)
        return True

    _GLOBAL_ROUNDS_DIR = CARPETA_POR_DEFECTO
    _GLOBAL_ROUNDS_PATH = _GLOBAL_ROUNDS_DIR / "rounds.json"

    def __init__(self) -> None:
        self._last_save_time: float = 0.0
        self._save_counter: int = 0
        self._session_id: str = ""


    def save_session(
        self,
        video_path: str,
        bout_info: dict[str, str],
        fight_start: int | None,
        fight_end: int | None,
        records: list[Annotation],
        current_athlete: str = "",
        current_pass: int = 0,
        sequence_counter: int = 0,
        current_sequence_id: str = "",
        last_annotation_end: int = 0,
        last_technique_name: str = "",
        aka_fouls: int = 0,
        ao_fouls: int = 0,
        evaluator_id: str = "default",
        occasion: int = 1,
        concluido: bool | None = None,
        asaltos: list[dict[str, Any]] | None = None,
        fases: list[dict[str, Any]] | None = None,
        asaltos_por_atleta: dict[str, list[dict[str, Any]]] | None = None,
    ) -> str:
        if not self._session_id:
            self._session_id = str(uuid.uuid4())
        self._save_counter += 1

        session_path = self._session_path(video_path, evaluator_id, occasion)
        ajeno = SessionManager.deporte_ajeno(session_path)
        if ajeno is not None:
            raise SesionDeOtroDeporte(session_path, ajeno)
        from karlos_core import catalogo
        from karlos_core.deporte import protocolo_de
        data: dict[str, Any] = {
            "version": "1.0",
            "esquema": __import__("karlos_core.formato", fromlist=["ESQUEMA"]).ESQUEMA,
            "programa": __import__("karlos_core.identidad", fromlist=["programa"]).programa(),
            "deporte": catalogo.activo().id,
            **({"protocolo": protocolo} if (protocolo := protocolo_de(catalogo.activo())) else {}),
            "session_id": self._session_id,
            "save_counter": self._save_counter,
            "video_path": video_path,
            "bout_info": bout_info,
            "fight_start": fight_start,
            "fight_end": fight_end,
            "asaltos": list(asaltos or []),
            "asaltos_por_atleta": dict(asaltos_por_atleta or {}),
            "fases": list(fases or []),
            "current_athlete": current_athlete,
            "current_pass": current_pass,
            "sequence_counter": sequence_counter,
            "current_sequence_id": current_sequence_id,
            "last_annotation_end": last_annotation_end,
            "last_technique_name": last_technique_name,
            "aka_fouls": aka_fouls,
            "ao_fouls": ao_fouls,
            "annotations": [self._annotation_to_dict(r) for r in records],
            "last_saved": datetime.now().isoformat(),
            "evaluator_id": evaluator_id,
            "occasion": occasion,
            "concluido": SessionManager._resolver_concluido(
                session_path, concluido),
        }
        session_path.parent.mkdir(parents=True, exist_ok=True)

        tmp_path = session_path.with_suffix(session_path.suffix + ".tmp")
        json_text = json.dumps(data, indent=2, ensure_ascii=False)
        tmp_path.write_text(json_text, encoding="utf-8")

        if session_path.exists():
            self._backup_version(session_path)

        _os.replace(tmp_path, session_path)
        guardado = getattr(catalogo.activo(), "registro_guardado", None)
        if callable(guardado):
            guardado()
        return str(session_path)

    def load_session(self, video_path: str) -> dict[str, Any] | None:
        return self._load_from_path(self._find_session_file(video_path))

    def has_session(self, video_path: str) -> bool:
        return self._find_session_file(video_path) is not None

    def delete_session(self, video_path: str) -> None:
        session_path = self._find_session_file(video_path)
        if session_path is not None and SessionManager.deporte_ajeno(session_path) is None:
            session_path.unlink()


    @staticmethod
    def _resolver_concluido(ruta: Path, valor: bool | None) -> bool:
        if valor is not None:
            return bool(valor)
        previo = SessionManager._read_session_json(ruta) if ruta.exists() else None
        return bool((previo or {}).get("concluido", False))

    @staticmethod
    def ruta_de_sesion(video_path: str) -> Path | None:
        activa = SessionManager.get_active_round(video_path)
        if activa is None:
            return None
        ruta = SessionManager._session_path(
            video_path, activa["evaluator_id"], activa["occasion"])
        if ruta.exists():
            return ruta
        if activa["occasion"] == 1 and not SessionManager._cuaderno:
            antigua = SessionManager._old_session_path(video_path)
            if antigua.exists():
                return antigua
        return None

    @staticmethod
    def _reescribir(ruta: Path, datos: dict[str, Any]) -> None:
        tmp = ruta.with_suffix(ruta.suffix + ".tmp")
        tmp.write_text(json.dumps(datos, indent=2, ensure_ascii=False),
                       encoding="utf-8")
        SessionManager._backup_version(ruta)
        _os.replace(tmp, ruta)

    @staticmethod
    def esta_concluido(video_path: str) -> bool:
        ruta = SessionManager.ruta_de_sesion(video_path)
        if ruta is None:
            return False
        datos = SessionManager._read_session_json(ruta)
        return bool((datos or {}).get("concluido", False))

    @staticmethod
    def marcar_concluido(video_path: str, valor: bool = True) -> bool:
        ruta = SessionManager.ruta_de_sesion(video_path)
        if ruta is None:
            return False
        datos = SessionManager._read_session_json(ruta)
        if datos is None or SessionManager.deporte_ajeno(ruta) is not None:
            return False
        datos["concluido"] = bool(valor)
        SessionManager._reescribir(ruta, datos)
        return True

    @staticmethod
    def borrar_anotaciones(video_path: str,
                           conservar_paradas: bool = False) -> int:
        ruta = SessionManager.ruta_de_sesion(video_path)
        if ruta is None:
            return 0
        datos = SessionManager._read_session_json(ruta)
        if datos is None or SessionManager.deporte_ajeno(ruta) is not None:
            return 0
        antes = list(datos.get("annotations", []))
        if conservar_paradas:
            quedan = [a for a in antes if a.get("category") == "REFEREE STOP"]
        else:
            quedan = []
        quitadas = len(antes) - len(quedan)
        if quitadas == 0 and not datos.get("concluido"):
            return 0
        datos["annotations"] = quedan
        datos["aka_fouls"] = 0
        datos["ao_fouls"] = 0
        datos["concluido"] = False
        datos["current_pass"] = 0
        SessionManager._reescribir(ruta, datos)
        return quitadas


    @staticmethod
    def _find_session_file(video_path: str) -> Path | None:
        new_path = SessionManager._session_path(video_path)
        if new_path.exists():
            return new_path
        legacy_path = SessionManager._old_session_path(video_path)
        if legacy_path.exists():
            return legacy_path
        return None

    @staticmethod
    def _load_from_path(session_path: Path | None) -> dict[str, Any] | None:
        if session_path is None:
            return None
        data = SessionManager._read_session_json(session_path)
        if data is not None:
            return data
        if not session_path.exists():
            return None

        log = logging.getLogger(__name__)
        backups_dir = session_path.parent / "backups"
        candidates = (
            sorted(
                backups_dir.glob(f"{session_path.stem}__*{SessionManager.SESSION_EXT}"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if backups_dir.is_dir()
            else []
        )
        for backup in candidates:
            data = SessionManager._read_session_json(backup)
            if data is not None:
                log.warning(
                    "Session file %s is corrupt — restored from backup %s",
                    session_path.name, backup.name,
                )
                return data
        log.error(
            "Session file %s is corrupt and no readable backup was found",
            session_path.name,
        )
        return None

    @staticmethod
    def _read_session_json(path: Path) -> dict[str, Any] | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("version") != "1.0":
                return None
            return data
        except (OSError, json.JSONDecodeError, KeyError):
            return None


    @staticmethod
    def _annotation_to_dict(ann: Annotation) -> dict[str, Any]:
        return asdict(ann)

    @staticmethod
    def annotation_from_dict(data: dict[str, Any]) -> Annotation:
        valid_fields = {f.name for f in fields(Annotation)}
        from karlos_core.utils.merge_utils import renombrar_codigos, renombres_del_deporte
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        anotacion = Annotation(**filtered)
        renombrar_codigos(anotacion, renombres_del_deporte())
        return anotacion


    @staticmethod
    def _session_path(
        video_path: str,
        evaluator_id: str = "default",
        occasion: int = 1,
    ) -> Path:
        video = Path(video_path)
        sessions_dir = video.parent / ".karlos_sessions"
        sufijo = f"__{SessionManager._cuaderno}" if SessionManager._cuaderno else ""
        return sessions_dir / f"{video.stem}__{evaluator_id}__{occasion}{sufijo}{SessionManager.SESSION_EXT}"

    @staticmethod
    def _old_session_path(video_path: str) -> Path:
        if SessionManager._cuaderno:
            return SessionManager._session_path(video_path)
        video = Path(video_path)
        sessions_dir = video.parent / ".karlos_sessions"
        return sessions_dir / f"{video.stem}{SessionManager.SESSION_EXT}"

    @staticmethod
    def _normalize_evaluator(evaluator_name: str) -> str:
        if not evaluator_name or not evaluator_name.strip():
            return "default"
        return evaluator_name.strip().lower().replace(" ", "_")

    @staticmethod
    def _backup_version(session_path: Path, max_backups: int = 10) -> None:
        backups_dir = session_path.parent / "backups"
        backups_dir.mkdir(parents=True, exist_ok=True)

        stem = session_path.stem
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backups_dir / f"{stem}__{ts}{SessionManager.SESSION_EXT}"
        shutil.copy2(session_path, backup_path)

        siblings = sorted(
            backups_dir.glob(f"{stem}__*{SessionManager.SESSION_EXT}"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in siblings[max_backups:]:
            old.unlink(missing_ok=True)

    @staticmethod
    def session_lock_path(video_path: str, evaluator_id: str = "default", occasion: int = 1) -> Path:
        return SessionManager._session_path(video_path, evaluator_id, occasion).with_suffix(".lock")

    @staticmethod
    def acquire_lock(video_path: str, evaluator_id: str, occasion: int) -> bool:
        lock_path = SessionManager.session_lock_path(video_path, evaluator_id, occasion)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            lock_path.write_text(str(int(_time())), encoding="utf-8")
            return True
        except OSError:
            return False

    @staticmethod
    def release_lock(video_path: str, evaluator_id: str, occasion: int) -> None:
        lock_path = SessionManager.session_lock_path(video_path, evaluator_id, occasion)
        lock_path.unlink(missing_ok=True)

    @staticmethod
    def has_stale_lock(video_path: str, evaluator_id: str, occasion: int) -> bool:
        return SessionManager.session_lock_path(video_path, evaluator_id, occasion).exists()

    @staticmethod
    def list_sessions(video_path: str) -> list[dict[str, Any]]:
        video = Path(video_path)
        sessions_dir = video.parent / ".karlos_sessions"
        if not sessions_dir.exists():
            return []

        results: list[dict[str, Any]] = []
        prefix = f"{video.stem}__"
        legacy_name = f"{video.stem}{SessionManager.SESSION_EXT}"

        for f in sessions_dir.glob("*.karlos"):
            fname = f.name
            sufijo = f"__{SessionManager._cuaderno}" if SessionManager._cuaderno else ""
            if fname == legacy_name and not sufijo:
                results.append({
                    "evaluator_id": "default",
                    "occasion": 1,
                    "path": str(f),
                    "is_legacy": True,
                })
            elif fname.startswith(prefix) and fname.endswith(SessionManager.SESSION_EXT):
                core = fname[len(prefix):-len(SessionManager.SESSION_EXT)]
                if sufijo:
                    if not core.endswith(sufijo):
                        continue
                    core = core[:-len(sufijo)]
                elif core.endswith(("__tm", "__tt")):
                    continue
                parts = core.rsplit("__", 1)
                if len(parts) == 2:
                    evaluator, occasion_str = parts
                    try:
                        occasion = int(occasion_str)
                    except ValueError:
                        continue
                    results.append({
                        "evaluator_id": evaluator,
                        "occasion": occasion,
                        "path": str(f),
                        "is_legacy": False,
                    })

        results.sort(key=lambda r: (r["evaluator_id"], r["occasion"]))

        for r in results:
            try:
                data = json.loads(Path(r["path"]).read_text(encoding="utf-8"))
                r["annotation_count"] = len(data.get("annotations", []))
                r["bout_info"] = data.get("bout_info", {})
            except (json.JSONDecodeError, OSError):
                r["annotation_count"] = 0
                r["bout_info"] = {}

        return results


    @staticmethod
    def _load_rounds() -> dict[str, Any]:
        rp = SessionManager._GLOBAL_ROUNDS_PATH
        if not rp.exists():
            return {"rounds": [], "active_round_index": -1}
        try:
            data = json.loads(rp.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return {"rounds": [], "active_round_index": -1}
            return {
                "rounds": data.get("rounds", []),
                "active_round_index": data.get("active_round_index", -1),
            }
        except (json.JSONDecodeError, OSError):
            return {"rounds": [], "active_round_index": -1}

    @staticmethod
    def _save_rounds(rounds_data: dict[str, Any]) -> None:
        rp = SessionManager._GLOBAL_ROUNDS_PATH
        rp.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = rp.with_suffix(rp.suffix + ".tmp")
        json_text = json.dumps(rounds_data, indent=2, ensure_ascii=False)
        tmp_path.write_text(json_text, encoding="utf-8")
        _os.replace(tmp_path, rp)

    @staticmethod
    def migrate_rounds(video_path: str) -> dict[str, Any]:
        rounds_data = SessionManager._load_rounds()
        if rounds_data["rounds"]:
            return rounds_data

        seen: set[tuple[str, int]] = set()

        video = Path(video_path)
        sessions_dir = video.parent / ".karlos_sessions"
        if sessions_dir.exists():
            for f in sessions_dir.glob("*.karlos"):
                fname = f.name
                legacy_name = f"{video.stem}{SessionManager.SESSION_EXT}"
                if fname == legacy_name:
                    seen.add(("default", 1))
                    continue
                if "__" not in fname:
                    continue
                core = fname[: -len(SessionManager.SESSION_EXT)]
                all_parts = core.split("__")
                if len(all_parts) >= 3:
                    evaluator = all_parts[-2]
                    try:
                        occasion = int(all_parts[-1])
                    except ValueError:
                        continue
                    seen.add((evaluator, occasion))

        if not seen:
            label = "Pass 1"
            rounds_data = {
                "rounds": [{
                    "evaluator_id": "default",
                    "occasion": 1,
                    "label": label,
                    "created": datetime.now().isoformat(),
                }],
                "active_round_index": 0,
            }
            SessionManager._save_rounds(rounds_data)
            return rounds_data

        rounds: list[dict[str, Any]] = []
        for evaluator, occasion in sorted(seen, key=lambda x: (x[0], x[1])):
            label = SessionManager._round_label(evaluator, occasion)
            rounds.append({
                "evaluator_id": evaluator,
                "occasion": occasion,
                "label": label,
                "created": datetime.now().isoformat(),
            })

        rounds_data = {"rounds": rounds, "active_round_index": 0}
        SessionManager._save_rounds(rounds_data)
        return rounds_data

    @staticmethod
    def _round_label(evaluator_id: str, occasion: int) -> str:
        display_name = evaluator_id.replace("_", " ").title()
        try:
            from karlos_core.utils.i18n import I18n
            pasada = I18n().t("round.label", n=str(occasion))
        except Exception:
            pasada = f"Passagem {occasion}"
        return f"{display_name} — {pasada}"

    @staticmethod
    def get_active_round(video_path: str) -> dict[str, Any] | None:
        rounds_data = SessionManager._load_rounds()
        idx = rounds_data.get("active_round_index", -1)
        rounds = rounds_data.get("rounds", [])
        if 0 <= idx < len(rounds):
            return dict(rounds[idx])
        return None

    @staticmethod
    def set_active_round(video_path: str, index: int) -> bool:
        rounds_data = SessionManager._load_rounds()
        rounds = rounds_data.get("rounds", [])
        if 0 <= index < len(rounds):
            rounds_data["active_round_index"] = index
            SessionManager._save_rounds(rounds_data)
            return True
        return False

    @staticmethod
    def list_rounds(video_path: str) -> list[dict[str, Any]]:
        rounds_data = SessionManager._load_rounds()
        return list(rounds_data.get("rounds", []))

    @staticmethod
    def create_round(
        video_path: str,
        evaluator_id: str,
        occasion: int,
        label: str,
    ) -> int:
        rounds_data = SessionManager._load_rounds()
        rounds: list[dict[str, Any]] = list(rounds_data.get("rounds", []))

        for i, r in enumerate(rounds):
            if r.get("evaluator_id") == evaluator_id and r.get("occasion") == occasion:
                rounds_data["active_round_index"] = i
                SessionManager._save_rounds(rounds_data)
                return i

        new_round: dict[str, Any] = {
            "evaluator_id": evaluator_id,
            "occasion": occasion,
            "label": label or SessionManager._round_label(evaluator_id, occasion),
            "created": datetime.now().isoformat(),
        }
        rounds.append(new_round)
        new_index = len(rounds) - 1
        rounds_data["rounds"] = rounds
        rounds_data["active_round_index"] = new_index
        SessionManager._save_rounds(rounds_data)
        return new_index

    @staticmethod
    def delete_round(video_path: str, index: int) -> bool:
        rounds_data = SessionManager._load_rounds()
        rounds = rounds_data.get("rounds", [])
        if 0 <= index < len(rounds):
            del rounds[index]
            rounds_data["rounds"] = rounds
            active_idx = rounds_data.get("active_round_index", -1)
            if active_idx == index:
                rounds_data["active_round_index"] = 0 if rounds else -1
            elif active_idx > index:
                rounds_data["active_round_index"] = active_idx - 1
            SessionManager._save_rounds(rounds_data)
            return True
        return False

    @staticmethod
    def update_round_label(video_path: str, index: int, new_label: str) -> bool:
        rounds_data = SessionManager._load_rounds()
        rounds = rounds_data.get("rounds", [])
        if 0 <= index < len(rounds):
            rounds[index]["label"] = new_label
            SessionManager._save_rounds(rounds_data)
            return True
        return False

    @staticmethod
    def _active_session_path(video_path: str) -> Path | None:
        active = SessionManager.get_active_round(video_path)
        if active is None:
            return None
        return SessionManager._session_path(
            video_path,
            active["evaluator_id"],
            active["occasion"],
        )

