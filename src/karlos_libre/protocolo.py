from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

FORMATO = 1
ID_DEPORTE = "custom"
PAPELES = ("attack", "defence", "other")
CATEGORIA_DE_PAPEL = {"attack": "ATTACK", "defence": "DEFENSE", "other": "TACTICS"}
ESTADOS = ("fighting", "non_fighting", "stoppage", "unobservable")
ROTULOS_DE_ESTADO = {"fighting": "fighting", "non_fighting": "non-fighting",
                     "stoppage": "stoppage", "unobservable": "unobservable"}
MAX_NIVELES = 12
MAX_OPCIONES = 10
MAX_ASALTOS = 12
MAX_DURACION_S = 3600
RESERVADOS = ("unidentifiable", "referee stop")
CAMPOS_DE_DATOS = ("format", "competitors", "rounds", "levels", "points", "stops", "states")
MAX_ID = 64
_ID = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
_ID_PROTOCOLO = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
_ID_TEMPORAL = re.compile(r"_[0-9]+")
_INVISIBLES = dict.fromkeys(map(ord, "\u200b\u2060\ufeff"))


@dataclass(frozen=True)
class Rechazo:
    clave: str
    datos: dict = field(default_factory=dict)
    nivel: Optional[int] = None


def slug(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    plano = re.sub(r"[^a-z0-9]+", "_", plano.lower()).strip("_")
    return plano or "x"


def _unico(base: str, usados: set[str]) -> str:
    candidato, n = base, 2
    while candidato in usados:
        candidato = f"{base}_{n}"
        n += 1
    usados.add(candidato)
    return candidato


def es_temporal(ident: Any) -> bool:
    return not ident or str(ident).startswith("_")


def id_temporal(p: dict) -> str:
    usados = {str(n.get("id")) for n in p.get("levels", [])}
    usados |= {str(o.get("id")) for n in p.get("levels", []) for o in n.get("options", [])}
    n = 1
    while f"_{n}" in usados:
        n += 1
    return f"_{n}"


def nuevo(nombre: str = "") -> dict:
    return {
        "format": FORMATO,
        "id": "",
        "name": nombre,
        "version": 1,
        "competitors": ["Red", "Blue"],
        "rounds": {"count": 3, "duration_s": 120},
        "levels": [{"id": "_1", "question": "", "options": []}],
        "points": None,
        "stops": [],
        "states": dict(ROTULOS_DE_ESTADO),
    }


def ejemplo() -> dict:
    p = {
        "format": FORMATO,
        "id": "example-protocol",
        "name": "Example protocol",
        "version": 1,
        "competitors": ["Red", "Blue"],
        "rounds": {"count": 3, "duration_s": 120},
        "levels": [
            {"id": "action", "question": "Action", "options": [
                {"id": "attack", "label": "Attack", "role": "attack"},
                {"id": "defence", "label": "Defence", "role": "defence"},
                {"id": "feint", "label": "Feint", "role": "other"}]},
            {"id": "side", "question": "Side", "options": [
                {"id": "left", "label": "Left"},
                {"id": "right", "label": "Right"}]},
            {"id": "result", "question": "Result",
             "when": {"level": "action", "options": ["attack"]},
             "options": [
                 {"id": "scored", "label": "Scored"},
                 {"id": "not_scored", "label": "Not scored"}]},
        ],
        "points": {"level": "result", "values": {"scored": 1, "not_scored": 0}},
        "stops": ["Break"],
        "states": dict(ROTULOS_DE_ESTADO),
    }
    return con_huella(p)


def _texto(valor: Any) -> str:
    texto = unicodedata.normalize("NFC", str(valor or "")).translate(_INVISIBLES)
    return " ".join(texto.split())


def _clave(texto: str) -> str:
    plegado = unicodedata.normalize("NFKC", texto).casefold()
    plegado = "".join(c for c in plegado if unicodedata.category(c) != "Cf")
    return " ".join(plegado.split())


def id_valido(ident: Any, definitivo: bool = False) -> bool:
    texto = str(ident or "")
    if len(texto) > MAX_ID:
        return False
    return bool(_ID.fullmatch(texto) or (not definitivo and _ID_TEMPORAL.fullmatch(texto)))


def id_de_protocolo_valido(ident: Any, definitivo: bool = False) -> bool:
    texto = str(ident or "")
    if not texto:
        return not definitivo
    return len(texto) <= MAX_ID and bool(_ID_PROTOCOLO.fullmatch(texto))


def normalizar(entrada: dict) -> dict:
    p = copy.deepcopy(entrada or {})
    salida: dict[str, Any] = {
        "format": int(p.get("format") or FORMATO),
        "id": str(p.get("id") or ""),
        "name": _texto(p.get("name")),
        "version": max(1, int(p.get("version") or 1)),
    }
    competidores = list(p.get("competitors") or [])[:2]
    competidores += [""] * (2 - len(competidores))
    salida["competitors"] = [_texto(c) for c in competidores]
    asaltos = p.get("rounds") or {}
    salida["rounds"] = {"count": int(asaltos.get("count") or 0),
                        "duration_s": int(asaltos.get("duration_s") or 0)}
    niveles = []
    for i, nivel in enumerate(p.get("levels") or []):
        n = {"id": str(nivel.get("id") or ""), "question": _texto(nivel.get("question")),
             "options": []}
        for opcion in nivel.get("options") or []:
            o = {"id": str(opcion.get("id") or ""), "label": _texto(opcion.get("label"))}
            if i == 0:
                o["role"] = str(opcion.get("role") or "")
            n["options"].append(o)
        cuando = nivel.get("when")
        if i > 0 and cuando and cuando.get("level"):
            n["when"] = {"level": str(cuando["level"]),
                         "options": sorted({str(x) for x in cuando.get("options") or []})}
        niveles.append(n)
    salida["levels"] = niveles
    puntos = p.get("points")
    if puntos and puntos.get("level"):
        nivel_puntos = str(puntos["level"])
        valores = {str(k): v for k, v in (puntos.get("values") or {}).items()}
        donde = nivel_de(salida, nivel_puntos)
        if donde is not None:
            completos = {o["id"]: valores.get(o["id"], 0) for o in niveles[donde]["options"]}
            valores = {**completos, **{k: v for k, v in valores.items() if k not in completos}}
        salida["points"] = {"level": nivel_puntos, "values": valores}
    else:
        salida["points"] = None
    salida["stops"] = [_texto(s) for s in p.get("stops") or []]
    estados = p.get("states") or {}
    salida["states"] = {e: _texto(estados.get(e, ROTULOS_DE_ESTADO[e])) for e in ESTADOS}
    if p.get("fingerprint"):
        salida["fingerprint"] = str(p["fingerprint"])
    return salida


def canonico(p: dict) -> str:
    n = normalizar(p)
    datos = {k: n[k] for k in CAMPOS_DE_DATOS}
    return json.dumps(datos, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def huella(p: dict) -> str:
    return hashlib.sha256(canonico(p).encode("utf-8")).hexdigest()


def con_huella(p: dict) -> dict:
    n = normalizar(p)
    n["fingerprint"] = huella(n)
    return n


def a_json(p: dict) -> str:
    return json.dumps(con_huella(p), indent=2, ensure_ascii=False) + "\n"


def _entero(valor: Any) -> bool:
    return type(valor) is int


def _textos(valor: Any) -> bool:
    return isinstance(valor, list) and all(isinstance(x, str) for x in valor)


def _exigir(condicion: bool) -> None:
    if not condicion:
        raise ValueError("the protocol has an unexpected shape")


def _exigir_forma(datos: Any) -> None:
    _exigir(isinstance(datos, dict))
    _exigir(_entero(datos.get("format")) and _entero(datos.get("version")))
    _exigir(isinstance(datos.get("id"), str) and isinstance(datos.get("name"), str))
    competidores = datos.get("competitors")
    _exigir(_textos(competidores) and len(competidores) == 2)
    asaltos = datos.get("rounds")
    _exigir(isinstance(asaltos, dict) and _entero(asaltos.get("count"))
            and _entero(asaltos.get("duration_s")))
    niveles = datos.get("levels")
    _exigir(isinstance(niveles, list))
    for i, nivel in enumerate(niveles):
        _exigir(isinstance(nivel, dict) and isinstance(nivel.get("id"), str)
                and isinstance(nivel.get("question"), str)
                and isinstance(nivel.get("options"), list))
        for opcion in nivel["options"]:
            _exigir(isinstance(opcion, dict) and isinstance(opcion.get("id"), str)
                    and isinstance(opcion.get("label"), str))
            if i == 0:
                _exigir(isinstance(opcion.get("role"), str))
        cuando = nivel.get("when")
        _exigir(cuando is None or (isinstance(cuando, dict) and isinstance(cuando.get("level"), str)
                                   and _textos(cuando.get("options"))))
    puntos = datos.get("points")
    _exigir(puntos is None or (
        isinstance(puntos, dict) and isinstance(puntos.get("level"), str)
        and isinstance(puntos.get("values"), dict)
        and all(isinstance(k, str) and _entero(v) for k, v in puntos["values"].items())))
    _exigir("stops" not in datos or _textos(datos["stops"]))
    estados = datos.get("states")
    _exigir("states" not in datos or (isinstance(estados, dict) and all(
        isinstance(k, str) and isinstance(v, str) for k, v in estados.items())))
    _exigir("fingerprint" not in datos or isinstance(datos["fingerprint"], str))


def de_dict(datos: Any) -> dict:
    try:
        _exigir_forma(datos)
        if datos["format"] != FORMATO:
            raise ValueError("not a Karlos protocol (format 1)")
        p = normalizar(datos)
        declarada = p.get("fingerprint")
        if declarada and declarada != huella(p):
            raise ValueError("the fingerprint does not match the protocol")
        if validar(p, definitivo=True):
            raise ValueError("the protocol is not valid")
        return con_huella(p)
    except (AttributeError, TypeError, KeyError, RecursionError) as exc:
        raise ValueError("the protocol has an unexpected shape") from exc


def de_json(texto: str) -> dict:
    return de_dict(json.loads(texto))


def nivel_de(p: dict, ident: str) -> Optional[int]:
    for i, n in enumerate(p.get("levels") or []):
        if n.get("id") == ident:
            return i
    return None


def opciones_fijas(p: dict) -> int:
    return 3 if p.get("stops") else 2


def max_opciones(p: dict, indice: int) -> int:
    return MAX_OPCIONES - opciones_fijas(p) if indice == 0 else MAX_OPCIONES


def validar(entrada: dict, definitivo: bool = False) -> list[Rechazo]:
    p = normalizar(entrada)
    fuera: list[Rechazo] = []
    if not id_de_protocolo_valido(p["id"], definitivo):
        fuera.append(Rechazo("studio.err_id_protocolo"))
    if not p["name"]:
        fuera.append(Rechazo("studio.err_nombre"))
    a, b = p["competitors"]
    if not a or not b:
        fuera.append(Rechazo("studio.err_competidor"))
    elif slug(a) == slug(b):
        fuera.append(Rechazo("studio.err_competidores_iguales"))
    if not 1 <= p["rounds"]["count"] <= MAX_ASALTOS:
        fuera.append(Rechazo("studio.err_asaltos", {"max": str(MAX_ASALTOS)}))
    if not 1 <= p["rounds"]["duration_s"] <= MAX_DURACION_S:
        fuera.append(Rechazo("studio.err_duracion", {"max": str(MAX_DURACION_S)}))
    niveles = p["levels"]
    if not niveles:
        fuera.append(Rechazo("studio.err_sin_niveles"))
    if len(niveles) > MAX_NIVELES:
        fuera.append(Rechazo("studio.err_demasiados_niveles", {"max": str(MAX_NIVELES)}))
    ids = [n["id"] for n in niveles]
    for i, n in enumerate(niveles):
        numero = {"n": str(i + 1)}
        if not id_valido(n["id"], definitivo) or ids.count(n["id"]) > 1:
            fuera.append(Rechazo("studio.err_id", numero, i))
        if not n["question"]:
            fuera.append(Rechazo("studio.err_pregunta", numero, i))
        if "|" in n["question"]:
            fuera.append(Rechazo("studio.err_barra", {**numero, "texto": n["question"]}, i))
        opciones = n["options"]
        if not opciones:
            fuera.append(Rechazo("studio.err_sin_opciones", numero, i))
        tope = max_opciones(p, i)
        if len(opciones) > tope:
            fuera.append(Rechazo("studio.err_demasiadas", {**numero, "max": str(tope)}, i))
        vistas: set[str] = set()
        ids_o = [o["id"] for o in opciones]
        for o in opciones:
            etiqueta = o["label"]
            if not etiqueta:
                fuera.append(Rechazo("studio.err_opcion_vacia", numero, i))
                continue
            if _clave(etiqueta) in vistas:
                fuera.append(Rechazo("studio.err_repetida", {**numero, "opcion": etiqueta}, i))
            vistas.add(_clave(etiqueta))
            if "|" in etiqueta:
                fuera.append(Rechazo("studio.err_barra", {**numero, "texto": etiqueta}, i))
            if not id_valido(o["id"], definitivo) or ids_o.count(o["id"]) > 1:
                fuera.append(Rechazo("studio.err_id", numero, i))
            if i == 0:
                if o.get("role") not in PAPELES:
                    fuera.append(Rechazo("studio.err_papel", {"opcion": etiqueta}, i))
                if any(etiqueta.casefold().startswith(r) for r in RESERVADOS):
                    fuera.append(Rechazo("studio.err_reservado", {"opcion": etiqueta}, i))
        cuando = n.get("when")
        if cuando:
            donde = nivel_de(p, cuando["level"])
            if donde is None or donde >= i:
                fuera.append(Rechazo("studio.err_condicion", numero, i))
            elif not cuando["options"] or not set(cuando["options"]) <= {
                    o["id"] for o in niveles[donde]["options"]}:
                fuera.append(Rechazo("studio.err_condicion_opciones", numero, i))
    puntos = p["points"]
    if puntos:
        donde = nivel_de(p, puntos["level"])
        if donde is None:
            fuera.append(Rechazo("studio.err_puntos_nivel"))
        else:
            validos = {o["id"] for o in niveles[donde]["options"]}
            for k, v in puntos["values"].items():
                if k not in validos or type(v) is not int or v < 0:
                    fuera.append(Rechazo("studio.err_puntos", {"n": str(donde + 1)}, donde))
                    break
    vistas_p: set[str] = set()
    for s in p["stops"]:
        if not s:
            fuera.append(Rechazo("studio.err_parada_vacia"))
        elif _clave(s) in vistas_p:
            fuera.append(Rechazo("studio.err_parada_repetida", {"opcion": s}))
        elif "|" in s:
            fuera.append(Rechazo("studio.err_barra", {"texto": s}))
        vistas_p.add(_clave(s))
    if any(not p["states"][e] for e in ESTADOS):
        fuera.append(Rechazo("studio.err_estado"))
    elif len({_clave(v) for v in p["states"].values()}) < len(ESTADOS):
        fuera.append(Rechazo("studio.err_estados_iguales"))
    return fuera


def fijar_ids(entrada: dict) -> dict:
    p = normalizar(entrada)
    if not p["id"]:
        p["id"] = f"{slug(p['name'])[:24].strip('_') or 'x'}-{uuid.uuid4().hex[:6]}"
    usados_n = {n["id"] for n in p["levels"] if not es_temporal(n["id"])}
    cambio_n: dict[str, str] = {}
    for n in p["levels"]:
        if es_temporal(n["id"]):
            nuevo_id = _unico(slug(n["question"])[:40].strip("_") or "x", usados_n)
            cambio_n[n["id"]] = nuevo_id
            n["id"] = nuevo_id
    for n in p["levels"]:
        usados_o = {o["id"] for o in n["options"] if not es_temporal(o["id"])}
        cambio_o: dict[str, str] = {}
        for o in n["options"]:
            if es_temporal(o["id"]):
                nuevo_id = _unico(slug(o["label"])[:40].strip("_") or "x", usados_o)
                cambio_o[o["id"]] = nuevo_id
                o["id"] = nuevo_id
        for otro in p["levels"]:
            cuando = otro.get("when")
            if cuando and cambio_n.get(cuando["level"], cuando["level"]) == n["id"]:
                cuando["options"] = [cambio_o.get(x, x) for x in cuando["options"]]
        puntos = p["points"]
        if puntos and cambio_n.get(puntos["level"], puntos["level"]) == n["id"]:
            puntos["values"] = {cambio_o.get(k, k): v for k, v in puntos["values"].items()}
    for n in p["levels"]:
        cuando = n.get("when")
        if cuando:
            cuando["level"] = cambio_n.get(cuando["level"], cuando["level"])
    if p["points"]:
        p["points"]["level"] = cambio_n.get(p["points"]["level"], p["points"]["level"])
    return p


def categoria_de(p: dict, opcion_id: str) -> str:
    for o in p["levels"][0]["options"]:
        if o["id"] == opcion_id:
            return CATEGORIA_DE_PAPEL.get(o.get("role", ""), "TACTICS")
    return "TACTICS"


def nivel_de_puntos(p: dict) -> Optional[int]:
    puntos = p.get("points")
    return nivel_de(p, puntos["level"]) if puntos else None


def puntos_de(p: dict, opcion_id: str) -> int:
    puntos = p.get("points") or {}
    return int((puntos.get("values") or {}).get(opcion_id, 0) or 0)


def posibles_tras(p: dict, opcion_id: str) -> list[int]:
    posibles: dict[int, set[str] | None] = {0: {opcion_id}}
    salida = []
    for i in range(1, len(p["levels"])):
        n = p["levels"][i]
        cuando = n.get("when")
        if cuando:
            donde = nivel_de(p, cuando["level"])
            if donde is None or donde not in posibles:
                continue
            permitidas = posibles[donde]
            if permitidas is not None and not permitidas & set(cuando["options"]):
                continue
        posibles[i] = None
        salida.append(i)
    return salida


def describir(p: dict) -> str:
    return f"{p.get('name', '')} v{p.get('version', 1)}"
