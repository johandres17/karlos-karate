import json
import re
from pathlib import Path

import pytest
from openpyxl import load_workbook

from karlos_core import catalogo
from karlos_core.models.annotation import Annotation
from karlos_salidas import libro_combate as livro
from karlos_salidas.esquema_libro import BASE, HIJAS, HOJAS, construir


@pytest.fixture
def ativar():
    estado = catalogo.CATALOGO.estado()

    def trocar(desporto):
        if desporto == "custom":
            from karlos_libre.protocolo import ejemplo
            from karlos_libre.studio import STUDIO
            STUDIO.activar(ejemplo())
        return catalogo.establecer(desporto)
    yield trocar
    catalogo.CATALOGO.reponer(estado)


DERIVAVEIS = {"active_play_s", "video_file"}
ESTADO_DA_INTERFACE = ("athlete_a_color", "athlete_b_color", "current_round")
EXEMPLOS = Path(__file__).resolve().parents[3] / "examples"
TERMOS = ("area_term", "club_term")


def exemplo(pacote, modo):
    grupo = next(g for g in pacote.configuracion()["taxonomy"] if g["category"] == "ATTACK")
    acao = Annotation(athlete=pacote.competidores[0].codigo, category=grupo["category"], subcategory=grupo["name"],
                      technique=grupo["techniques"][0]["name"], f_start=10, f_end=10 if modo == "technical_tactical" else 40,
                      duration_s=None if modo == "technical_tactical" else 1.0, score=next((p.codigo for p in pacote.reglamento.puntuaciones), ""),
                      notes="日本語 😀", timestamp="2000-01-01T10:00:00+00:00")
    if modo == "time_motion":
        acao.category = acao.subcategory = "PHASE"
        acao.technique = "fighting"
    return livro.preparar([acao], bout_info={"analysis": modo, "competition_name": "Test", "tatami": "007", "athlete_a_club": "Club", "num_rounds": "3", "bout_event": "Test", "athlete_a_color": "#FF0000"},
                         video="/source/ID25.mp4", fps=30000 / 1001, fight_start=0, fight_end=200,
                         asaltos=[{"asalto": 1, "inicio": 0, "fin": 100}, {"asalto": 2, "inicio": 130, "fin": 200}],
                         asaltos_por_atleta={pacote.competidores[0].codigo: [{"asalto": 1, "inicio": 0, "fin": 100}]},
                         fases=[{"fotograma": 0, "fase": "fighting", "atleta": pacote.competidores[0].codigo}],
                         session_key="ID25__default__1__" + modo)


def verificar(ruta):
    dados, declaracao = livro.tablas(ruta)
    wb = load_workbook(ruta)
    assert wb.sheetnames == list(HOJAS)
    assert len(declaracao) == sum(w.max_column for w in wb.worksheets)
    chaves = {b["session_key"] for b in dados["bouts"]}
    for folha in HIJAS:
        assert all(f["session_key"] in chaves for f in dados[folha])
    for ws in wb:
        assert ws.freeze_panes == "A2"
        assert not ws.merged_cells.ranges
        assert len(ws.tables) == int(ws.max_row > 1)
        assert all(c.font.bold for c in ws[1])
        assert not any(c.data_type == "f" for linha in ws for c in linha)
    assert len({(f["session_key"], f["event_id"]) for f in dados["events"]}) == len(dados["events"])
    return dados


@pytest.mark.parametrize("desporto", ["karate", "taekwondo", "box", "kickboxing", "custom"])
@pytest.mark.parametrize("modo", ["complete", "technical_tactical", "time_motion"])
def test_esquema_e_ida_e_volta_sem_perdas(desporto, modo, ativar, tmp_path):
    pacote = ativar(desporto)
    sessao = exemplo(pacote, modo)
    ruta = tmp_path / "primeiro.xlsx"
    livro.crear([sessao]).save(ruta)
    dados = verificar(ruta)
    cab, acoes = livro.leer(ruta)
    assert cab["bout_info"] == {k: v for k, v in sessao["bout_info"].items() if k not in ESTADO_DA_INTERFACE}
    assert not set(ESTADO_DA_INTERFACE + ("bout_event",)) & {c.nombre for c in BASE["bouts"]}
    assert "gap_s" not in {c.nombre for c in BASE["tm_rounds"]}
    for chave in ("asaltos", "asaltos_por_atleta", "fases"):
        assert cab[chave] == sessao[chave]
    original = vars(sessao["annotations"][0])
    assert {k: v for k, v in vars(acoes[0]).items() if k not in DERIVAVEIS} == {k: v for k, v in original.items() if k not in DERIVAVEIS}
    segundo = tmp_path / "segundo.xlsx"
    livro.escribir(segundo, acoes, **cab)
    outra = verificar(segundo)
    for d in (dados, outra):
        d["about"] = [f for f in d["about"] if f["property"] != "exported_at"]
    assert dados == outra
    if modo == "technical_tactical":
        assert not dados["tm_rounds"] and not dados["tm_intervals"]
    if modo == "time_motion":
        assert not dados["tt_summary"] and not dados["tt_counts"]


@pytest.mark.parametrize("nota", ["=1+1", "+x", "-x", "@x", "007", "a\nb", "a\tb", " a ", "'a", "a\x01b", "a\r\nb", "_x0001_", "日本語😀"])
def test_textos_dificeis_voltam_identicos(nota, tmp_path):
    acao = Annotation(athlete="AKA", category="ATTACK", subcategory="ATTACK", technique="Test", notes=nota)
    ruta = tmp_path / "texto.xlsx"
    livro.escribir(ruta, [acao])
    _, (outra,) = livro.leer(ruta)
    assert outra.notes == nota
    ws = load_workbook(ruta)["events"]
    celula = ws.cell(2, [c.value for c in ws[1]].index("notes") + 1)
    assert celula.data_type == "s"


def test_texto_longo_falha_sem_truncar(tmp_path):
    acao = Annotation(athlete="AKA", category="ATTACK", subcategory="ATTACK", technique="Test", notes="x" * 32768)
    ruta = tmp_path / "longo.xlsx"
    with pytest.raises(ValueError, match="32767"):
        livro.escribir(ruta, [acao])
    assert not ruta.exists()


def test_dataset_e_exportacoes_seguidas_nao_se_contaminam(ativar, tmp_path):
    pacote = ativar("taekwondo")
    tm, tt = exemplo(pacote, "time_motion"), exemplo(pacote, "technical_tactical")
    livro.crear([tm]).save(tmp_path / "tm.xlsx")
    livro.crear([tt]).save(tmp_path / "tt.xlsx")
    livro.crear([tm, tt]).save(tmp_path / "dataset.xlsx")
    dados = verificar(tmp_path / "dataset.xlsx")
    assert len(dados["bouts"]) == 2
    assert {f["session_key"] for f in dados["tm_rounds"]} == {tm["session_key"]}
    assert {f["session_key"] for f in dados["tt_summary"]} == {tt["session_key"]}
    with pytest.raises(ValueError, match="single-session"):
        livro.leer(tmp_path / "dataset.xlsx")


@pytest.mark.parametrize("desporto", ["taekwondo", "box", "kickboxing", "custom"])
def test_termos_e_propriedades_nao_herdam_karate(desporto, ativar, tmp_path):
    pacote = ativar(desporto)
    sessao = exemplo(pacote, "complete")
    ruta = tmp_path / "termos.xlsx"
    livro.crear([sessao]).save(ruta)
    wb = load_workbook(ruta)
    proibidos = re.compile(r"\b(?:AKA|AO|Tatami|Dojo|Jodan|Chudan|Gedan|Ippon|Waza|Yuko|Senshu|Chui|Hansoku|Shikkaku|Atoshibaraku|Kumite|Kata)\b|Minute_", re.I)
    textos = [str(c.value) for ws in wb for linha in ws for c in linha if c.value is not None]
    textos += [str(v) for _, v in wb.properties]
    assert not [t for t in textos if proibidos.search(t)]
    dados, _ = livro.tablas(ruta)
    codigos = {(f["field"], f["code"]) for f in dados["codebook"]}
    for c in pacote.competidores:
        assert ("athlete", c.etiqueta) in codigos
    for p in pacote.reglamento.puntuaciones:
        assert next(f["points"] for f in dados["codebook"] if f["field"] == "score" and f["code"] == p.codigo) == p.puntos


@pytest.mark.parametrize("alteracao", ["formato", "versao", "duplicado", "formula", "tipo"])
def test_livros_invalidos_sao_rejeitados(alteracao, tmp_path):
    ruta = tmp_path / "invalido.xlsx"
    livro.escribir(ruta, [Annotation(athlete="AKA", category="ATTACK", subcategory="ATTACK", technique="Test")])
    wb = load_workbook(ruta)
    if alteracao == "formato":
        wb["about"]["B2"] = "Other"
    elif alteracao == "versao":
        wb["about"]["B3"] = "3.0"
    elif alteracao == "duplicado":
        wb["events"].append([c.value for c in wb["events"][2]])
    elif alteracao == "formula":
        wb["events"]["AC2"] = "=1+1"
    else:
        wb["events"]["B2"] = "invalid"
    wb.save(ruta)
    with pytest.raises(ValueError):
        livro.leer(ruta)


def _livro_de(desporto, modo, ativar, tmp_path):
    pacote = ativar(desporto)
    sessao = exemplo(pacote, modo)
    sessao["bout_info"]["analysis_date"] = "01/01/2000"
    ruta = tmp_path / f"{desporto}_{modo}.xlsx"
    livro.crear([sessao]).save(ruta)
    return ruta


@pytest.mark.parametrize("desporto", ["karate", "taekwondo", "box", "kickboxing", "custom"])
@pytest.mark.parametrize("modo", ["complete", "technical_tactical", "time_motion"])
def test_dicionario_descreve_cada_coluna_com_nome_limpo(desporto, modo, ativar, tmp_path):
    ruta = _livro_de(desporto, modo, ativar, tmp_path)
    dados, _ = livro.tablas(ruta)
    wb = load_workbook(ruta)
    colunas = {(ws.title, c.value) for ws in wb for c in ws[1]}
    assert {(f["sheet"], f["column"]) for f in dados["dictionary"]} == colunas
    for f in dados["dictionary"]:
        assert re.fullmatch(r"[a-z][a-z0-9_]*", f["column"]) and not re.search(r"_x_[0-9a-f]{4,}", f["column"])
        descricao = f["description"] or ""
        assert descricao.strip() and descricao.endswith(".")
        assert descricao.rstrip(".").strip().lower() != f["column"].replace("_", " ")
        assert "sport_specific_data" not in descricao and "{" not in descricao
    valores = {(f["sheet"], f["column"]): f["values"] for f in dados["dictionary"]}
    for chave in (("bouts", "tm_derive"), ("tm_rounds", "scope"), ("tm_rounds", "source"), ("events", "athlete_side")):
        assert valores[chave]


@pytest.mark.parametrize("desporto", ["karate", "taekwondo", "box", "kickboxing", "custom"])
@pytest.mark.parametrize("modo", ["complete", "technical_tactical", "time_motion"])
def test_nenhuma_coluna_mistura_numeros_e_palavras(desporto, modo, ativar, tmp_path):
    ruta = _livro_de(desporto, modo, ativar, tmp_path)
    dados, declaracao = livro.tablas(ruta)
    for folha, filas in dados.items():
        if folha == "about":
            continue
        for coluna in (filas[0] if filas else {}):
            tipos = {"numero" if isinstance(f[coluna], (int, float)) else "texto"
                     for f in filas if f[coluna] is not None}
            assert len(tipos) <= 1
    for folha in ("tm_rounds", "tm_states"):
        for f in dados[folha]:
            assert f["scope"] in ("round", "bout")
            assert (f["round"] is None) == (f["scope"] == "bout")
            assert f["round"] is None or isinstance(f["round"], int)


def _fechado(dados):
    codigos = {}
    for f in dados["codebook"]:
        codigos.setdefault(f["field"], set()).add(f["code"])
    usados = 0
    for d in dados["dictionary"]:
        if not (d["values"] or "").startswith("codebook: "):
            continue
        campo = d["values"][len("codebook: "):]
        assert campo in codigos
        if d["origin"] == "metadata" and d["sheet"] == "bouts":
            continue
        for f in dados[d["sheet"]]:
            if f[d["column"]] is not None:
                usados += 1
                assert str(f[d["column"]]) in codigos[campo]
    return codigos, usados


def _coerente(dados):
    citados = {d["values"][len("codebook: "):] for d in dados["dictionary"] if (d["values"] or "").startswith("codebook: ")}
    campos = [f["field"] for f in dados["codebook"]]
    assert citados <= set(campos)
    assert set(campos) - citados <= set(TERMOS)
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*", c) and not c.endswith(("_types", "ies", "_list")) for c in campos)
    pares = [(f["field"], f["code"]) for f in dados["codebook"]]
    assert len(pares) == len(set(pares))


@pytest.mark.parametrize("desporto", ["karate", "taekwondo", "box", "kickboxing", "custom"])
@pytest.mark.parametrize("modo", ["complete", "technical_tactical", "time_motion"])
def test_cada_valor_codificado_esta_no_codebook(desporto, modo, ativar, tmp_path):
    ruta = _livro_de(desporto, modo, ativar, tmp_path)
    dados, _ = livro.tablas(ruta)
    pacote = catalogo.activo()
    codigos, usados = _fechado(dados)
    _coerente(dados)
    assert usados
    assert {c.etiqueta for c in pacote.competidores} == codigos["athlete"]
    assert {p.codigo for p in pacote.reglamento.puntuaciones} | {"NONE"} == codigos["score"]
    for f in dados["codebook"]:
        if f["field"] == "score":
            p = next((p for p in pacote.reglamento.puntuaciones if p.codigo == f["code"]), None)
            assert (f["label"], f["points"]) == ((p.nombre, p.puntos) if p else ("No score", 0))


def _exemplos():
    for ruta in sorted(EXEMPLOS.glob("**/*.karlos")):
        yield pytest.param(ruta, id=ruta.parent.name + "-" + ruta.stem.split("_bout_")[-1])


@pytest.mark.parametrize("ruta", list(_exemplos()))
def test_vocabulario_fechado_nos_exemplos(ruta, ativar, tmp_path):
    from karlos_core.controllers.session_manager import SessionManager
    from karlos_core.utils.merge_utils import migrate_legacy_combined_levels
    registro = json.loads(ruta.read_text(encoding="utf-8"))
    if registro.get("protocolo"):
        from karlos_libre.studio import STUDIO
        STUDIO.activar(registro["protocolo"])
    pacote = catalogo.establecer(registro.get("deporte") or "karate")
    acoes = [SessionManager.annotation_from_dict(a) for a in registro["annotations"]]
    migrate_legacy_combined_levels(acoes)
    sessao = livro.preparar(acoes, bout_info=registro.get("bout_info") or {}, video=registro.get("video_path", ""),
                            fight_start=registro.get("fight_start"), fight_end=registro.get("fight_end"),
                            asaltos=registro.get("asaltos"), asaltos_por_atleta=registro.get("asaltos_por_atleta"),
                            fases=registro.get("fases"))
    destino = tmp_path / "exemplo.xlsx"
    livro.crear([sessao], force=True).save(destino)
    dados, _ = livro.tablas(destino)
    _coerente(dados)
    _codigos, usados = _fechado(dados)
    assert usados >= len(acoes)
    assert {(f["field"], f["code"]) for f in dados["codebook"]} == {
        (f["field"], f["code"]) for f in livro._vocabulario(pacote, construir(pacote, [sessao])[1], pacote.vocabulario())}
    assert not _celulas_de_ausencia(destino)


AUSENCIAS = {"none", "na", "n/a", "null", "nan"}


def _celulas_de_ausencia(ruta):
    return [(ws.title, c.coordinate, c.value) for ws in load_workbook(ruta) for linha in ws.iter_rows() for c in linha
            if isinstance(c.value, str) and c.value.strip().lower() in AUSENCIAS and c.value.strip() != "NONE"]


@pytest.mark.parametrize("desporto", ["karate", "taekwondo", "box", "kickboxing", "custom"])
def test_duracao_do_assalto_no_periodo_e_a_do_pacote(desporto, ativar, tmp_path):
    pacote = ativar(desporto)
    dados, _ = livro.tablas(_livro_de(desporto, "complete", ativar, tmp_path))
    periodo = next(d["description"] for d in dados["dictionary"] if (d["sheet"], d["column"]) == ("events", "period"))
    regra = pacote.reglamento
    if regra.asaltos > 1:
        assert f"each round lasts {regra.duracion_s / regra.asaltos:g} s of effective time" in periodo
        assert f"each round lasts {regra.duracion_s:g} s" not in periodo
    else:
        assert f"regulation time {regra.duracion_s:g} s" in periodo
    citados = {float(x) for x in re.findall(r"(\d+(?:\.\d+)?) s", periodo)}
    assert citados <= {k * regra.duracion_s / regra.asaltos for k in range(regra.asaltos + 1)} | (
        {60.0, 120.0} if desporto == "karate" else set())


def test_nenhuma_definicao_cita_regra_de_outro_desporto(ativar, tmp_path):
    from karlos_salidas.esquema_libro import periodos, terminos_del_deporte
    desportos = ("karate", "taekwondo", "box", "kickboxing", "custom")
    frases, descricoes = {}, {}
    for d in desportos:
        pacote = ativar(d)
        termos = terminos_del_deporte(pacote, pacote.vocabulario())
        frases[d] = {v for v in termos.values() if v} | {periodos(pacote)[0]}
        dados, _ = livro.tablas(_livro_de(d, "complete", ativar, tmp_path))
        descricoes[d] = " ".join(f["description"] for f in dados["dictionary"]) + " " + " ".join(
            str(f["value"]) for f in dados["about"])
    for d in desportos:
        alheias = set().union(*(frases[o] for o in desportos if o != d)) - frases[d]
        assert alheias
        assert not [f for f in alheias if f in descricoes[d]]
        if d != "karate":
            assert not re.search(r"chui|hansoku|shikkaku|penalty records|Minute_", descricoes[d], re.I)
        if d != "taekwondo":
            assert not re.search(r"gam-jeom|point for opponent", descricoes[d], re.I)


def test_a_celula_corrigida_em_events_manda_ao_importar(tmp_path):
    catalogo.establecer("karate")
    acoes = [Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki",
                        level="Chudan", f_start=10, f_end=20, notes="antes")]
    ruta = tmp_path / "corrigido.xlsx"
    livro.escribir(ruta, acoes, fps=30.0)
    wb = load_workbook(ruta)
    ws = wb["events"]
    nomes = [c.value for c in ws[1]]
    ws.cell(2, nomes.index("notes") + 1).value = "depois"
    ws.cell(2, nomes.index("level") + 1).value = "Jodan"
    ws.cell(2, nomes.index("action") + 1).value = "Kizami Tsuki"
    wb.save(ruta)
    _, (lida,) = livro.leer(ruta)
    assert (lida.notes, lida.level, lida.technique) == ("depois", "Jodan", "Kizami Tsuki")


def test_datas_teclhadas_sao_texto_e_recorded_at_e_iso(tmp_path):
    catalogo.establecer("karate")
    ruta = tmp_path / "datas.xlsx"
    livro.escribir(ruta, [Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                                     technique="Gyaku Tsuki", timestamp="2000-01-01T10:00:00+00:00")],
                   bout_info={"analysis_date": "2000-01-01"})
    wb = load_workbook(ruta)
    for folha, coluna, esperado in (("bouts", "analysis_date", "2000-01-01"),
                                    ("events", "recorded_at", "2000-01-01T10:00:00+00:00")):
        ws = wb[folha]
        celula = ws.cell(2, [c.value for c in ws[1]].index(coluna) + 1)
        assert celula.data_type == "s" and celula.value == esperado
    cab, _ = livro.leer(ruta)
    assert cab["bout_info"]["analysis_date"] == "2000-01-01"


@pytest.mark.parametrize("desporto", ["karate", "taekwondo", "box", "kickboxing", "custom"])
def test_colunas_do_protocolo_sao_as_que_o_desporto_grava(desporto, ativar, tmp_path):
    from karlos_core.vocabulario import campos_grabables
    from karlos_salidas.esquema_libro import EXTRAS_COMUNES
    pacote = ativar(desporto)
    dados, _ = livro.tablas(_livro_de(desporto, "complete", ativar, tmp_path))
    fixas = [c.nombre for c in BASE["events"]]
    assert fixas[-1] == "recorded_at"
    colunas = [d for d in dados["dictionary"] if d["sheet"] == "events" and d["column"] not in fixas]
    grabaveis = [k for k in campos_grabables(pacote.vocabulario()) if k not in EXTRAS_COMUNES]
    preguntas = ["q:" + i for i, _t, _o in getattr(pacote, "preguntas", lambda: ())()]
    assert [d["source"] for d in colunas] == grabaveis + [k for k in preguntas if k not in grabaveis]
    assert set(grabaveis) | set(preguntas) <= {d["source"] for d in colunas}
    nomes = {d["column"] for d in colunas}
    if desporto == "box":
        assert not {"base_technique", "follow_up"} & nomes
    if desporto == "custom":
        assert nomes and all(n.startswith("q_") for n in nomes)
    if desporto == "karate":
        assert "base_technique" in nomes


def test_dataset_migra_niveis_como_a_exportacao_do_combate(ativar, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from karlos_core.controllers.anotador.exportacion import ExportacionMixin
    from karlos_core.models.state import FightSession
    from karlos_core.utils.i18n import I18n
    ativar("karate")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Ok))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: pytest.fail(str(a))))
    pasta = tmp_path / "dataset"
    pasta.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(pasta)))

    def sessao(video, inicio):
        acoes = [Annotation(athlete=c, category="ATTACK", subcategory="HAND TECHNIQUES", technique="Tsuki",
                            level="Stance: Rear | Level: Jodan | Action: Counter", score="YUKO",
                            f_start=inicio + 30 * i, f_end=inicio + 30 * i + 10, duration_s=0.3)
                 for i, c in enumerate(("AKA", "AO"))]
        return FightSession(id=0, video_path=video, status="Completed", annotations=acoes, fps=30.0)

    sessoes = [sessao("/v/A.mp4", 10), sessao("/v/B.mp4", 50)]
    yo = ExportacionMixin()
    yo.session_manager = SimpleNamespace(load_session=lambda _r: {})
    yo._video_path, yo._i18n, yo.sessions = None, I18n(), sessoes
    yo.window = SimpleNamespace(set_status_message=lambda *_a: None)
    yo._on_export_unified_dataset()
    assert all(" | " in a.level for s in sessoes for a in s.annotations)
    (ruta,) = pasta.glob("*.xlsx")
    conjunto, _ = livro.tablas(ruta)
    assert not conjunto["validation"]
    individuais = []
    for n, s in enumerate(sessoes):
        destino = tmp_path / f"{n}.xlsx"
        assert yo._export_session(s, destino)
        individuais += livro.tablas(destino)[0]["events"]
    assert conjunto["events"] == individuais
    assert all(f["level"] == "Jodan" and f["stance"] == "Rear" for f in conjunto["events"])


def test_gam_jeom_automatico_nao_e_sancao_de_quem_recebe(ativar, tmp_path):
    pacote = ativar("taekwondo")
    gj = pacote._config["gam_jeom"]

    def parada(atleta, tecnica, pontos="", f=0):
        return Annotation(athlete=atleta, category="REFEREE STOP", subcategory="Gam-jeom", technique=tecnica,
                          score=pontos, f_start=f, f_end=f + 10)

    um, dois = gj["label"], gj["label_last_10s"]
    assert "2 points for opponent" in dois
    assert not pacote.es_sancion(parada("AO", um, "1_PT"))
    assert not pacote.es_sancion(parada("AO", dois, "2_PTS"))
    infrator = parada("AKA", "Referee Stop - Gam-jeom (passivity, last 10 s)", f=100)
    assert pacote.es_sancion(infrator)
    acoes = [parada("AKA", "Referee Stop - Gam-jeom", f=10), parada("AO", um, "1_PT", f=10),
             infrator, parada("AO", dois, "2_PTS", f=100),
             Annotation(athlete="AO", category="ATTACK", subcategory="LINEAR KICKS", technique="Ap-chagi",
                        level="Trunk", score="2_PTS", f_start=200, f_end=210)]
    ruta = livro.escribir(tmp_path / "gj.xlsx", acoes, bout_info={"analysis_type": "technical_tactical"})
    dados, _ = livro.tablas(ruta)
    ultimo = dados["events"][-1]
    assert (ultimo["sanctions_a"], ultimo["sanctions_b"]) == (2, 0)
    sancoes = {f["athlete_side"]: f["value"] for f in dados["tt_summary"] if f["metric_key"] == "sanctions"}
    assert len(sancoes) == 2 and sancoes.pop(ultimo["athlete_side"]) == 0 and list(sancoes.values()) == [2]
    dicionario = " ".join(f["description"] for f in dados["dictionary"])
    assert um in dicionario and dois in dicionario


@pytest.mark.parametrize("desporto, campo, novo", [("taekwondo", "target", "No zone"), ("karate", "follow_up", "No follow-up")])
def test_sessao_antiga_com_none_abre_igual_e_exporta_o_codigo_novo(desporto, campo, novo, ativar, tmp_path):
    from dataclasses import asdict
    from karlos_core.controllers.session_manager import SessionManager
    pacote = ativar(desporto)
    grupo, tecnica = next((g, t) for g in pacote.configuracion()["taxonomy"] for t in g["techniques"]
                          if any(novo in o for o in (t.get("levels_config") or {}).values()))
    dimensao, opcoes = next((d, o) for d, o in tecnica["levels_config"].items() if novo in o)
    antiga = asdict(Annotation(athlete=pacote.competidores[0].codigo, category=grupo["category"], subcategory=grupo["name"],
                               technique=tecnica["name"], level="None" if campo == "target" else "",
                               f_start=10, f_end=20, sport_specific_data={campo: "None"}))
    acao = SessionManager.annotation_from_dict(antiga)
    assert antiga["sport_specific_data"][campo] == "None"
    assert acao.sport_specific_data[campo] == novo
    assert opcoes.index(novo) == (0 if campo == "follow_up" else len(opcoes) - 1)
    if campo == "target":
        from karlos_core.utils.i18n import I18n
        from karlos_taekwondo.guided_tree import _r
        assert acao.level == novo and _r(novo) == I18n().t("tkd.z_ninguna")
    ruta = livro.escribir(tmp_path / "antiga.xlsx", [acao])
    dados, _ = livro.tablas(ruta)
    (fila,) = dados["events"]
    assert fila[campo] == novo
    assert not _celulas_de_ausencia(ruta)


def test_paragem_antiga_do_boxe_sem_prefixo_abre_com_o_codigo_do_livro(ativar, tmp_path):
    from dataclasses import asdict
    from karlos_core.controllers.session_manager import SessionManager
    pacote = ativar("box")
    lados = [c.codigo for c in pacote.competidores]
    antigas = [asdict(Annotation(athlete=lado, category="REFEREE STOP", subcategory="", technique="Break",
                                 f_start=100, f_end=180)) for lado in lados]
    antigas.append(asdict(Annotation(athlete=lados[0], category="REFEREE STOP", subcategory="",
                                     technique="Referee Stop - Warning", f_start=300, f_end=360)))
    antigas.append(asdict(Annotation(athlete=lados[0], category="ATTACK", subcategory="", technique="Break",
                                     f_start=400, f_end=410)))
    acoes = [SessionManager.annotation_from_dict(a) for a in antigas]
    assert [a["technique"] for a in antigas[:2]] == ["Break", "Break"]
    assert [a.technique for a in acoes] == ["Referee Stop - Break"] * 2 + ["Referee Stop - Warning", "Break"]
    ruta = livro.escribir(tmp_path / "paragem.xlsx", acoes[:3])
    dados, _ = livro.tablas(ruta)
    codigos = {(f["field"], f["code"]) for f in dados["codebook"]}
    assert [f["action"] for f in dados["events"]] == ["Referee Stop - Break"] * 2 + ["Referee Stop - Warning"]
    assert all(("action", f["action"]) in codigos for f in dados["events"])


@pytest.mark.parametrize("desporto", ["taekwondo", "box"])
def test_nota_do_metodo_propria_sem_inicio_do_ataque(desporto, ativar, tmp_path):
    from karlos_salidas.libro_combate import NOTA_DEL_METODO
    pacote = ativar(desporto)
    nota = pacote.tiempo_movimiento()["method_note"]
    assert nota == NOTA_DEL_METODO.replace(": the attack time starts when their foot leaves the floor.", ".")
    assert nota != NOTA_DEL_METODO and "foot leaves" not in nota and "attack time starts" not in nota
    dados, _ = livro.tablas(_livro_de(desporto, "complete", ativar, tmp_path))
    assert [f["value"] for f in dados["about"] if f["property"] == "time_motion_method"] == [nota]
