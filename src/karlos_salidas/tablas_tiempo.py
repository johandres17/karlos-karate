from karlos_core.tiempo_movimiento import (
    marcas_por_atleta, atletas_con_fases, por_asaltos, asaltos_de, filas_de,
    estados_activos, rotulo_de_fase, filas_csv, _por_atleta_y_asalto,
    pausas, asaltos_o_combate, separar_fases,
)


def tablas(s, paquete):
    from karlos_salidas.libro_combate import _atleta
    fps, hueco, derivar = s["fps"], s["gap_s"], s["derive"]
    filas = s["annotations"]
    fases = s["fases"]
    if fases is None:
        _, fases = separar_fases(filas)
    asaltos = asaltos_o_combate(s["asaltos_por_atleta"] or s["asaltos"], s["fight_start"], s["fight_end"])
    marcas = marcas_por_atleta(fases)
    atletas = atletas_con_fases(fases, filas)
    observables = [e for e in estados_activos() if e != "unobservable"] if "unobservable" in estados_activos() else []
    salida = {"tm_rounds": [], "tm_states": [], "tm_intervals": []}

    def guardar(atleta, asalto, fuente, total_s, estados, observados, ataques, media_s, sin_fase_s, acuerdo=None):
        base = {"session_key": s["session_key"], **_atleta(atleta, paquete),
                "scope": "bout" if asalto is None else "round", "round": asalto,
                "source": "marked" if fuente == "marcadas" else "derived"}
        for e in estados_activos():
            segundos, porcentaje = estados[e]
            salida["tm_states"].append({**base, "state_key": e, "state": rotulo_de_fase(e), "time_s": segundos,
                                        "pct_of_round": porcentaje, "pct_of_observed": observados.get(e)})
        fila = {**base, "round_s": total_s, "fighting_periods": ataques, "mean_fighting_period_s": media_s,
                "without_phase_s": sin_fase_s}
        if acuerdo is not None:
            fila["agreement_pct"], fila["frames_compared"] = round(100.0 * acuerdo[0], 1), acuerdo[1]
        salida["tm_rounds"].append(fila)

    for atleta in atletas:
        tabla = por_asaltos(asaltos_de(asaltos, atleta), filas_de(atleta, filas),
                            marcas.get(atleta, []), fps, hueco, derivar,
                            estados=estados_activos())
        if not tabla:
            continue
        totales: dict[str, dict] = {}
        for fila in tabla:
            for fuente in ("marcadas", "derivadas"):
                r = fila[fuente]
                if r is None:
                    continue
                guardar(atleta, int(fila["asalto"]), fuente, round(r["total_s"], 2),
                        {e: (round(r["segundos"][e], 2), round(r["porcentaje"][e], 1)) for e in estados_activos()},
                        {e: round(r["porcentaje_observado"].get(e, 0.0), 1) for e in observables},
                        r["ataques"], round(r["ataque_medio_s"], 2), round(r["sin_fase_s"], 2), fila["acuerdo"])
                t = totales.setdefault(fuente, {"total_s": 0.0, "ataques": 0, "ataque_s": 0.0,
                                                "sin_fase_s": 0.0, **{e: 0.0 for e in estados_activos()}})
                t["total_s"] += r["total_s"]
                t["ataques"] += r["ataques"]
                t["ataque_s"] += r["ataque_medio_s"] * r["ataques"]
                t["sin_fase_s"] += r["sin_fase_s"]
                for e in estados_activos():
                    t[e] += r["segundos"][e]
        for fuente, t in totales.items():
            estados = {}
            for e in estados_activos():
                pct = 100.0 * t[e] / t["total_s"] if t["total_s"] else 0.0
                estados[e] = (round(t[e], 2), round(pct, 1))
            visto = t["total_s"] - t.get("unobservable", 0.0)
            observados = {e: round(100.0 * t[e] / visto, 1) if visto > 0 else 0.0 for e in observables}
            media = t["ataque_s"] / t["ataques"] if t["ataques"] else 0.0
            guardar(atleta, None, fuente, round(t["total_s"], 2), estados, observados,
                    t["ataques"], round(media, 2), round(t["sin_fase_s"], 2))

    for atleta, ronda, tramos in _por_atleta_y_asalto(filas_csv(fases, asaltos, fps)):
        base = {"session_key": s["session_key"], **_atleta(atleta, paquete)}
        for n, a in enumerate(tramos, 1):
            salida["tm_intervals"].append({**base, "round": int(ronda), "interval_n": n, "state_key": a.technique,
                                           "state": rotulo_de_fase(a.technique), "start_frame": a.f_start,
                                           "end_frame": a.f_end, "start_s": round(a.f_start / fps, 2),
                                           "end_s": round(a.f_end / fps, 2), "duration_s": round(a.duration_s, 2)})
        pausa = pausas(asaltos, atleta, fps).get(int(ronda))
        for f in salida["tm_rounds"]:
            if (f["athlete_side"] == base["athlete_side"] and f["scope"] == "round" and f["round"] == int(ronda)
                    and f["source"] == "marked"):
                f["marked_intervals_total_s"] = round(sum(a.duration_s for a in tramos), 2)
                f["pause_after_s"] = round(pausa, 2) if pausa is not None else None
    return salida
