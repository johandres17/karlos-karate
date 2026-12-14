from karlos_salidas import libro_combate as libro
from karlos_salidas.calculos_libro import _fundir, _sanciones
from karlos_karate.calculos_salida import _fase, es_sancion

def escribir(ruta, anotaciones, **kw):
    kw.setdefault("force", True)
    return libro.escribir(ruta, anotaciones, **kw)
leer = libro.leer
buscar_video = libro.buscar_video
OtroProtocolo = libro.OtroProtocolo


def celdas(ruta):
    datos, _ = libro.tablas(ruta)
    datos["about"] = [f for f in datos["about"] if f["property"] != "exported_at"]
    return datos


def componer(anotaciones, **kw):
    from tempfile import TemporaryDirectory
    from pathlib import Path
    with TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "book.xlsx"
        libro.escribir(ruta, anotaciones, force=True, **kw)
        return celdas(ruta)


def filas(ruta):
    datos, declaracion = libro.tablas(ruta)
    nombres = {"event_id": "n", "start_s": "t_s", "active_time_s": "active_s", "period": "phase", "start_frame": "f_start", "end_frame": "f_end", "points_a": "pts_aka", "points_b": "pts_ao", "sanctions_a": "pen_aka", "sanctions_b": "pen_ao"}
    paquete = __import__("karlos_core.catalogo", fromlist=["activo"]).activo()
    for lado, c in zip(("a", "b"), paquete.competidores):
        nombres[f"points_{lado}"] = "pts_" + c.etiqueta.lower()
        nombres[f"sanctions_{lado}"] = "pen_" + c.etiqueta.lower()
    for (hoja, col), (_, fuente) in declaracion.items():
        if hoja == "events" and fuente and fuente.startswith("q:"):
            nombres[col] = fuente[2:]
    return [{nombres.get(k, k): "" if v is None else str(v) for k, v in f.items()} for f in datos["events"]]


def texto(ruta):
    return "\n".join(str(v) for filas in celdas(ruta).values() for fila in filas for v in fila.values() if v is not None)


def hoja_tecnica(ws, filas, con_duracion, puntos=None):
    from karlos_core import catalogo
    s = libro.preparar(filas, bout_info={} if con_duracion else {"analysis": "technical_tactical"})
    resumen, cuentas = libro._tecnico(s, catalogo.activo())
    nombres = [c.etiqueta for c in catalogo.activo().competidores]
    ws.append(["Technical-tactical analysis"])
    ws.append(["Overview"] + nombres)
    for metrica in dict.fromkeys(f["metric"] for f in resumen):
        ws.append([metrica] + [f["value"] for f in resumen if f["metric"] == metrica])
    for dimension in dict.fromkeys(f["dimension"] for f in cuentas):
        ws.append([dimension] + nombres)
        for item in dict.fromkeys(f["item"] for f in cuentas if f["dimension"] == dimension):
            ws.append([item] + [f["n"] for f in cuentas if f["dimension"] == dimension and f["item"] == item])


def hoja_tiempo(ws, filas, asaltos, fases, fps, hueco, derivar=True):
    from karlos_core import catalogo, tiempo_movimiento as tm
    from karlos_salidas.tablas_tiempo import tablas
    s = libro.preparar(filas, fps=fps, asaltos_por_atleta=asaltos if isinstance(asaltos, dict) else None,
                       asaltos=asaltos if isinstance(asaltos, list) else None, fases=fases, hueco_s=hueco, derivar=derivar)
    datos = tablas(s, catalogo.activo())
    cab = ["Athlete", "Round", "Source", "Round s"]
    for e in tm.estados_activos():
        cab += [f"{tm.rotulo_de_fase(e)} s", f"{tm.rotulo_de_fase(e)} %"]
    observables = [e for e in tm.estados_activos() if e != "unobservable"] if "unobservable" in tm.estados_activos() else []
    cab += [f"{tm.rotulo_de_fase(e)} % of observed" for e in observables]
    cab += ["Fighting periods", "Mean fighting period s", "Without phase s", "Agreement %", "Frames compared"]
    ws.append(cab)
    for f in datos["tm_rounds"]:
        estados = [x for x in datos["tm_states"] if all(x[k] == f[k] for k in ("athlete_side", "scope", "round", "source"))]
        fila = [f["athlete"] or "Bout (both)", "All" if f["scope"] == "bout" else f["round"], f["source"], f["round_s"]]
        for e in tm.estados_activos():
            x = next(x for x in estados if x["state_key"] == e)
            fila += [x["time_s"], x["pct_of_round"]]
        fila += [next(x["pct_of_observed"] for x in estados if x["state_key"] == e) for e in observables]
        fila += [f.get(k) for k in ("fighting_periods", "mean_fighting_period_s", "without_phase_s", "agreement_pct", "frames_compared")]
        ws.append(fila)
    for f in datos["tm_intervals"]:
        ws.append([f["athlete"] or "Bout (both)", f["round"], f["interval_n"], f["state"], f["duration_s"], f["start_s"], f["end_s"], f["start_frame"], f["end_frame"]])
