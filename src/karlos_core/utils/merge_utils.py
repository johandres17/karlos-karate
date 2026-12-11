from __future__ import annotations

from typing import Sequence

from karlos_core.models.annotation import Annotation


def merge_referee_stop_intervals(
    records: Sequence[Annotation],
    fps: float,
    *,
    end_before: int | None = None,
) -> float:
    intervals = sorted(
        (
            (r.f_start, r.f_end)
            for r in records
            if r.category == "REFEREE STOP"
            and (end_before is None or r.f_end < end_before)
        ),
        key=lambda iv: iv[0],
    )
    if not intervals or fps <= 0:
        return 0.0

    merged = [intervals[0]]
    for start, end in intervals[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))

    total_frames = sum(end - start for start, end in merged)
    return total_frames / fps


def parse_combined_level(tech_level: str) -> dict[str, str]:
    result: dict[str, str] = {}
    if not tech_level:
        return result

    for segment in tech_level.split(" | "):
        segment = segment.strip()
        if segment.startswith("Stance: "):
            result["stance"] = segment[len("Stance: "):]
        elif segment.startswith("Level: "):
            result["level"] = segment[len("Level: "):]
        elif segment.startswith("Action: "):
            result["action"] = segment[len("Action: "):]
        elif segment.startswith("Target: "):
            result["target"] = segment[len("Target: "):]
        elif segment.startswith("Contact: "):
            result["contact"] = segment[len("Contact: "):]
        elif segment.startswith("Limb: "):
            result["limb"] = segment[len("Limb: "):]
        elif segment.startswith("Follow-up: "):
            result["follow_up"] = segment[len("Follow-up: "):]
        elif segment.startswith("Sanction: "):
            result["sanction"] = segment[len("Sanction: "):]
        elif segment.startswith("Reason: "):
            result["reason"] = segment[len("Reason: "):]
        elif ": " in segment:
            pregunta, valor = segment.split(": ", 1)
            result.setdefault("extra", {})[pregunta.strip()] = valor.strip()
        else:
            result.setdefault("raw", "")
            if result["raw"]:
                result["raw"] += " | "
            result["raw"] += segment

    return result


def migrate_legacy_combined_levels(records: Sequence[Annotation]) -> int:
    migrated = 0
    renombres = renombres_del_deporte()
    for ann in records:
        if ann.level and " | " in ann.level:
            parsed = parse_combined_level(ann.level)
            if parsed.get("stance") and not ann.stance:
                ann.stance = parsed["stance"]
            if parsed.get("target") and not ann.target:
                ann.target = parsed["target"]
            if parsed.get("action") and not ann.sport_specific_data.get("action_type"):
                ann.sport_specific_data["action_type"] = parsed["action"]
            guardar_respuestas_extra(ann.sport_specific_data, parsed)
            ann.level = parsed.get("level") or parsed.get("limb") or ""
            renombrar_codigos(ann, renombres)
            migrated += 1
    return migrated


def renombrar_codigos(ann: Annotation, renombres: dict[str, dict[str, str]]) -> bool:
    cambiado = False
    for campo, cambios in renombres.items():
        if campo == "referee_stop":
            if ann.category == "REFEREE STOP" and ann.technique in cambios:
                ann.technique, cambiado = cambios[ann.technique], True
        elif campo == "level":
            if ann.level in cambios:
                ann.level, cambiado = cambios[ann.level], True
        elif ann.sport_specific_data.get(campo) in cambios:
            ann.sport_specific_data = {**ann.sport_specific_data, campo: cambios[ann.sport_specific_data[campo]]}
            cambiado = True
    return cambiado


def renombres_del_deporte() -> dict[str, dict[str, str]]:
    from karlos_core import catalogo
    try:
        paquete = catalogo.activo()
    except Exception:
        return {}
    return getattr(paquete, "codigos_renombrados", dict)()


def guardar_respuestas_extra(datos: dict, parsed: dict) -> None:
    from karlos_core.formato import PREFIJO_PREGUNTA
    for pregunta, respuesta in (parsed.get("extra") or {}).items():
        if respuesta:
            datos[f"{PREFIJO_PREGUNTA}{pregunta}"] = respuesta

