from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QSpinBox

from karlos_core import catalogo
from karlos_core.controllers.session_manager import SessionManager
from karlos_core.controllers.undo_commands import AddAnnotationCommand
from karlos_core.models.annotation import Annotation
from karlos_core.utils.config_loader import load_config


@pytest.fixture(autouse=True)
def qt(monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    for nome in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, nome, staticmethod(lambda *a, **k: None))


def _video(pasta: Path, nome: str) -> Path:
    import cv2
    import numpy as np
    caminho = pasta / nome
    w = cv2.VideoWriter(str(caminho), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (64, 48))
    for i in range(40):
        w.write(np.full((48, 64, 3), i * 5 % 255, dtype=np.uint8))
    w.release()
    return caminho


def _acao(tecnica: str, ini: int, fim: int, atleta: str = "AKA") -> Annotation:
    return Annotation(athlete=atleta, category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique=tecnica, level="Chudan", f_start=ini, f_end=fim)


def _gravar(video: Path, acoes: list[Annotation]) -> None:
    SessionManager().save_session(video_path=str(video), bout_info={"competition_name": "x"},
                                  fight_start=1, fight_end=39, records=acoes)


def _disco(video: Path) -> list[str]:
    caminho = video.parent / ".karlos_sessions" / f"{video.stem}__default__1.karlos"
    return [a["technique"] for a in json.loads(caminho.read_text(encoding="utf-8"))["annotations"]]


def _tecnicas(registos) -> list[str]:
    return [r.technique for r in registos]


def _preparar(tmp_path: Path, b_na_lista: bool = True, b_abre: bool = True, b_com_sessao: bool = True):
    catalogo.establecer("karate")
    pasta_a = tmp_path / "videos"
    pasta_a.mkdir()
    pasta_b = pasta_a if b_na_lista else tmp_path / "outra"
    pasta_b.mkdir(exist_ok=True)
    a = _video(pasta_a, "A.mp4")
    if b_abre:
        b = _video(pasta_b, "B.mp4")
        if b_com_sessao:
            _gravar(b, [_acao("Kizami Tsuki", 3, 4)])
    else:
        b = pasta_b / "B.mp4"
        b.write_bytes(b"nao e um video")
    _gravar(a, [_acao("Gyaku Tsuki", 5, 8), _acao("Mae Geri", 10, 12)])
    livro = pasta_b / "B_karlos.xlsx"
    catalogo.activo().salidas().libro_del_combate().escribir(
        livro, [_acao("Uraken", 6, 9), _acao("Mawashi Geri", 15, 18, "AO")],
        video=str(b), fps=25.0, fight_start=1, fight_end=39)
    from karlos_core.controllers.annotation_controller import AnnotationController
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c._load_sessions_from_folder(str(pasta_a))
    c._on_session_selected(0)
    return c, a, b, livro


def _trocar(c, via: str, b: Path, livro: Path, monkeypatch) -> None:
    if via == "hub":
        c._on_back_to_hub()
        c._on_session_selected(next(i for i, s in enumerate(c.sessions) if s.video_path == str(b)))
    elif via == "importacao":
        monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(livro), "")))
        c._cargar_libro_combate()
    else:
        monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(b), "")))
        c._open_video()


@pytest.mark.parametrize("b_na_lista", [True, False])
def test_ctrl_o_nao_grava_as_acoes_de_a_no_karlos_de_b(tmp_path, monkeypatch, b_na_lista):
    c, a, b, livro = _preparar(tmp_path, b_na_lista)
    _trocar(c, "ctrl_o", b, livro, monkeypatch)
    c.undo_stack.push(AddAnnotationCommand(_acao("Ushiro Geri", 25, 27), c.window.table_view))
    c._save_session()
    assert _disco(b) == ["Kizami Tsuki", "Ushiro Geri"]
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri"]
    sessao_a = next(s for s in c.sessions if s.video_path == str(a))
    assert c.sessions[c.active_session_idx].video_path == str(b)
    assert _tecnicas(sessao_a.annotations) == ["Gyaku Tsuki", "Mae Geri"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("via, de_b", [("hub", ["Kizami Tsuki"]),
                                       ("importacao", ["Uraken", "Mawashi Geri"]),
                                       ("ctrl_o", ["Kizami Tsuki"])])
def test_desfazer_depois_de_trocar_de_video_nao_mete_em_b_o_que_se_apagou_em_a(
        tmp_path, monkeypatch, via, de_b):
    c, a, b, livro = _preparar(tmp_path)
    c._borrar_anotacion(0)
    c._save_session()
    assert _disco(a) == ["Mae Geri"]
    _trocar(c, via, b, livro, monkeypatch)
    c._deshacer()
    c._save_session()
    assert _disco(b) == de_b
    assert _disco(a) == ["Mae Geri"]
    c.shortcuts.unregister()


def test_livro_cujo_video_nao_abre_nao_duplica_as_acoes_de_a(tmp_path, monkeypatch):
    c, a, b, livro = _preparar(tmp_path, b_abre=False)
    _trocar(c, "importacao", b, livro, monkeypatch)
    assert c._video_path == str(a) and c.video_manager.is_loaded
    c._save_session()
    assert _tecnicas(c.window.table_view.records) == ["Gyaku Tsuki", "Mae Geri"]
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri"]
    assert _tecnicas(c.sessions[0].annotations) == ["Gyaku Tsuki", "Mae Geri"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("via", ["importacao", "ctrl_o"])
def test_o_que_se_anotou_em_a_antes_de_trocar_chega_ao_disco(tmp_path, monkeypatch, via):
    c, a, b, livro = _preparar(tmp_path)
    c.undo_stack.push(AddAnnotationCommand(_acao("Ura Mawashi", 20, 22), c.window.table_view))
    assert c._save_timer is not None and c._save_timer.isActive()
    _trocar(c, via, b, livro, monkeypatch)
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    c._on_back_to_hub()
    assert _tecnicas(c.sessions[0].annotations) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    c.shortcuts.unregister()


def _preparar_video_que_nao_carrega(tmp_path: Path):
    catalogo.establecer("karate")
    pasta = tmp_path / "videos"
    pasta.mkdir()
    x = pasta / "X.mp4"
    x.write_bytes(b"nao e um video")
    _gravar(x, [_acao("Gyaku Tsuki", 5, 8), _acao("Mae Geri", 10, 12)])
    b = _video(pasta, "B.mp4")
    livro = catalogo.activo().salidas().libro_del_combate()
    livro_b, livro_x = pasta / "B_karlos.xlsx", pasta / "X_karlos.xlsx"
    livro.escribir(livro_b, [_acao("Uraken", 6, 9)], video=str(b), fps=25.0, fight_start=1, fight_end=39)
    livro.escribir(livro_x, [_acao("Ura Mawashi", 6, 9)], video=str(x), fps=25.0, fight_start=2, fight_end=30)
    from karlos_core.controllers.annotation_controller import AnnotationController
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c._load_sessions_from_folder(str(pasta))
    return c, x, livro_b, livro_x, next(i for i, s in enumerate(c.sessions) if s.video_path == str(x))


@pytest.mark.parametrize("saida", ["fechar", "analise", "inicio", "importar_outro",
                                   "trocar_de_desporto", "carregar_dados"])
def test_video_que_nao_carrega_nunca_escreve_no_seu_karlos(tmp_path, monkeypatch, saida):
    from karlos_core.views import dialogo_analisis, dialogo_deporte
    c, x, livro_b, livro_x, ix = _preparar_video_que_nao_carrega(tmp_path)
    karlos_x = x.parent / ".karlos_sessions" / f"{x.stem}__default__1.karlos"
    antes = karlos_x.read_bytes()
    monkeypatch.setattr(dialogo_deporte, "elegir_inicio", lambda *a, **k: None)
    monkeypatch.setattr(dialogo_analisis, "elegir_al_inicio", lambda *a, **k: None)
    livro = livro_x if saida == "carregar_dados" else livro_b
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(livro), "")))
    if saida == "carregar_dados":
        c._cargar_datos_de_fila(ix)
    else:
        c._on_session_selected(ix)
        assert not c.video_manager.is_loaded
        {"fechar": c.window._close_callback,
         "analise": lambda: c._cambiar_de_analisis("time_motion"),
         "inicio": c._volver_al_inicio,
         "importar_outro": c._cargar_libro_combate,
         "trocar_de_desporto": c.cerrar}[saida]()
    assert _disco(x) == ["Gyaku Tsuki", "Mae Geri"]
    assert karlos_x.read_bytes() == antes
    if saida != "trocar_de_desporto":
        c.shortcuts.unregister()


@pytest.mark.parametrize("saida", ["fechar", "hub"])
def test_se_nem_b_nem_a_voltam_a_carregar_o_karlos_de_a_fica_intacto(tmp_path, monkeypatch, saida):
    c, a, b, livro = _preparar(tmp_path, b_abre=False)
    a.write_bytes(b"ja nao e um video")
    _trocar(c, "importacao", b, livro, monkeypatch)
    assert not c.video_manager.is_loaded
    karlos_a = a.parent / ".karlos_sessions" / f"{a.stem}__default__1.karlos"
    antes = karlos_a.read_bytes()
    if saida == "fechar":
        c.window._close_callback()
    else:
        c._on_back_to_hub()
        sessao_a = next(s for s in c.sessions if s.video_path == str(a))
        assert _tecnicas(sessao_a.annotations) == ["Gyaku Tsuki", "Mae Geri"]
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri"]
    assert karlos_a.read_bytes() == antes
    c.shortcuts.unregister()


def test_importar_o_livro_do_mesmo_video_esvazia_o_desfazer(tmp_path, monkeypatch):
    c, a, b, livro = _preparar(tmp_path)
    c._borrar_anotacion(0)
    c._save_session()
    proprio = a.parent / "A_karlos.xlsx"
    catalogo.activo().salidas().libro_del_combate().escribir(
        proprio, [_acao("Uraken", 6, 9)], video=str(a), fps=25.0, fight_start=1, fight_end=39)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(proprio), "")))
    c._cargar_libro_combate()
    assert _disco(a) == ["Uraken"]
    c._deshacer()
    c._save_session()
    assert _disco(a) == ["Uraken"]
    c.shortcuts.unregister()


def _indice(c, video: Path) -> int:
    return next(i for i, s in enumerate(c.sessions) if s.video_path == str(video))


@pytest.mark.parametrize("b_com_sessao", [True, False])
def test_desfazer_no_hub_nao_mete_acoes_de_a_no_karlos_de_b(tmp_path, monkeypatch, b_com_sessao):
    c, a, b, livro = _preparar(tmp_path, b_com_sessao=b_com_sessao)
    c._borrar_anotacion(0)
    c._save_session()
    c._on_back_to_hub()
    c._deshacer()
    c._on_session_selected(_indice(c, b))
    c._save_session()
    de_b = ["Kizami Tsuki"] if b_com_sessao else []
    assert _disco(b) == de_b
    assert _tecnicas(c.sessions[c.active_session_idx].annotations) == de_b
    assert _disco(a) == ["Mae Geri"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("gatilho", ["desfazer_no_hub", "guardado_pendente"])
def test_guardado_pendente_nao_escreve_no_video_que_nao_carrega(tmp_path, monkeypatch, gatilho):
    from PySide6.QtTest import QTest
    c, x, livro_b, livro_x, ix = _preparar_video_que_nao_carrega(tmp_path)
    c._on_session_selected(_indice(c, livro_b.with_name("B.mp4")))
    c.undo_stack.push(AddAnnotationCommand(_acao("Uraken", 6, 9), c.window.table_view))
    c._borrar_anotacion(0)
    c._on_back_to_hub()
    if gatilho == "desfazer_no_hub":
        c._deshacer()
    else:
        c._schedule_save()
    karlos_x = x.parent / ".karlos_sessions" / f"{x.stem}__default__1.karlos"
    antes = karlos_x.read_bytes()

    def aviso_que_demora(*a, **k):
        if c._save_timer is not None and c._save_timer.isActive():
            c._save_timer.start(0)
            QTest.qWait(30)

    monkeypatch.setattr(QMessageBox, "critical", staticmethod(aviso_que_demora))
    c._on_session_selected(ix)
    assert _disco(x) == ["Gyaku Tsuki", "Mae Geri"]
    assert karlos_x.read_bytes() == antes
    c.shortcuts.unregister()


def test_se_o_guardado_de_a_falha_a_importacao_nao_segue(tmp_path, monkeypatch):
    c, a, b, livro = _preparar(tmp_path, b_na_lista=False)
    c.undo_stack.push(AddAnnotationCommand(_acao("Ura Mawashi", 20, 22), c.window.table_view))
    guardar, falhar = SessionManager.save_session, [True]

    def guardar_que_falha_em_a(self, *args, **kw):
        if falhar[0] and kw.get("video_path") == str(a):
            raise PermissionError(13, "Permission denied")
        return guardar(self, *args, **kw)

    monkeypatch.setattr(SessionManager, "save_session", guardar_que_falha_em_a)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(livro), "")))
    c._cargar_libro_combate()
    assert _disco(b) == ["Kizami Tsuki"]
    assert c._video_path == str(a)
    assert _tecnicas(c.window.table_view.records) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    falhar[0] = False
    c._save_session()
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("via", ["ctrl_o", "importacao"])
def test_a_entrada_de_um_video_novo_exporta_com_o_fps_do_video(tmp_path, monkeypatch, via):
    from karlos_salidas.libro_combate import tablas
    c, a, b, livro = _preparar(tmp_path, b_na_lista=False)
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda *x, **k: (str(b if via == "ctrl_o" else livro), "")))
    if via == "ctrl_o":
        c._open_video()
    else:
        c._cargar_libro_combate()
    c._on_back_to_hub()
    saida = tmp_path / "exportado"
    saida.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *x, **k: str(saida)))
    c._on_export_selected([_indice(c, b)])
    dados, _ = tablas(saida / "B_karlos.xlsx")
    combate, acao = dados["bouts"][0], dados["events"][0]
    assert combate["fps"] == 25.0
    assert combate["fight_duration_s"] == round(38 / 25, 2)
    assert acao["start_s"] == round(acao["start_frame"] / 25, 2)
    c.shortcuts.unregister()


def _karlos(video: Path, avaliador: str = "default", ocasiao: int = 1) -> Path:
    return video.parent / ".karlos_sessions" / f"{video.stem}__{avaliador}__{ocasiao}.karlos"


def _acoes_em(caminho: Path) -> list[str]:
    return [a["technique"] for a in json.loads(caminho.read_text(encoding="utf-8"))["annotations"]]


def _conteudo(caminho: Path) -> dict:
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    for carimbo in ("last_saved", "save_counter"):
        dados.pop(carimbo, None)
    return dados


def _fotografia(pasta: Path) -> dict:
    return {p.name: (p.read_bytes(), _conteudo(p)) for p in (pasta / ".karlos_sessions").glob("*.karlos")}


def _passada_ativa(video: Path) -> tuple:
    ativa = SessionManager.get_active_round(str(video))
    return ativa["evaluator_id"], ativa["occasion"]


def _livro_da_passada(b: Path, avaliador, ocasiao) -> Path:
    livro = b.parent / f"B_{avaliador}_{ocasiao}.xlsx"
    catalogo.activo().salidas().libro_del_combate().escribir(
        livro, [_acao("Uraken", 6, 9), _acao("Mawashi Geri", 15, 18, "AO")],
        video=str(b), fps=25.0, fight_start=1, fight_end=39, evaluador=avaliador, ocasion=ocasiao)
    return livro


def _abrir(c, aberto: str, a: Path, b: Path) -> Path:
    if aberto == "B":
        c._on_back_to_hub()
        c._on_session_selected(_indice(c, b))
    c._save_session()
    return a if aberto == "A" else b


def _importar(c, livro: Path, monkeypatch) -> None:
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(livro), "")))
    c._cargar_libro_combate()


@pytest.mark.parametrize("aberto", ["A", "B"])
def test_o_livro_vai_para_a_passada_do_seu_cabecalho(tmp_path, monkeypatch, aberto):
    c, a, b, _ = _preparar(tmp_path)
    o_aberto = _abrir(c, aberto, a, b)
    antes = _fotografia(a.parent)
    _importar(c, _livro_da_passada(b, "ana", 2), monkeypatch)
    depois = _fotografia(a.parent)
    assert set(depois) == set(antes) | {"B__ana__2.karlos"}
    for nome, (bytes_antes, conteudo) in antes.items():
        assert depois[nome][1] == conteudo
        if nome != f"{o_aberto.stem}__default__1.karlos":
            assert depois[nome][0] == bytes_antes
    assert _acoes_em(_karlos(b)) == ["Kizami Tsuki"]
    assert _acoes_em(_karlos(b, "ana", 2)) == ["Uraken", "Mawashi Geri"]
    assert _passada_ativa(b) == ("ana", 2)
    c.undo_stack.push(AddAnnotationCommand(_acao("Ushiro Geri", 25, 27), c.window.table_view))
    c._save_session()
    assert _acoes_em(_karlos(b, "ana", 2)) == ["Uraken", "Mawashi Geri", "Ushiro Geri"]
    assert _acoes_em(_karlos(b)) == ["Kizami Tsuki"]
    assert _acoes_em(_karlos(a)) == ["Gyaku Tsuki", "Mae Geri"]
    assert not _karlos(a, "ana", 2).exists()
    c.shortcuts.unregister()


@pytest.mark.parametrize("aberto", ["A", "B"])
def test_livro_default_1_com_a_passada_default_1_ativa_segue_como_antes(tmp_path, monkeypatch, aberto):
    c, a, b, livro = _preparar(tmp_path)
    _abrir(c, aberto, a, b)
    passadas = SessionManager.list_rounds(str(b))
    _importar(c, livro, monkeypatch)
    assert _acoes_em(_karlos(b)) == ["Uraken", "Mawashi Geri"]
    assert _acoes_em(_karlos(a)) == ["Gyaku Tsuki", "Mae Geri"]
    assert sorted(p.name for p in (a.parent / ".karlos_sessions").glob("*.karlos")) == [
        "A__default__1.karlos", "B__default__1.karlos"]
    assert SessionManager.list_rounds(str(b)) == passadas
    assert _passada_ativa(b) == ("default", 1)
    c.shortcuts.unregister()


def test_livro_sem_avaliador_nem_ocasiao_fica_na_passada_ativa(tmp_path, monkeypatch):
    from openpyxl import load_workbook
    c, a, b, livro = _preparar(tmp_path)
    c._on_back_to_hub()
    indice = SessionManager.create_round(str(a), "joao", 3, "")
    c._update_round_selector()
    c._on_round_changed(indice)
    wb = load_workbook(livro)
    ws = wb["bouts"]
    cabecalho = [celula.value for celula in ws[1]]
    for coluna in ("evaluator_id", "occasion"):
        ws.cell(row=2, column=cabecalho.index(coluna) + 1).value = None
    wb.save(livro)
    antes = _karlos(b).read_bytes()
    _importar(c, livro, monkeypatch)
    assert _passada_ativa(b) == ("joao", 3)
    assert _acoes_em(_karlos(b, "joao", 3)) == ["Uraken", "Mawashi Geri"]
    assert _karlos(b).read_bytes() == antes
    c.shortcuts.unregister()


def test_o_que_se_anotou_antes_vai_para_a_sua_passada_e_se_falha_o_livro_nao_entra(tmp_path, monkeypatch):
    c, a, b, _ = _preparar(tmp_path)
    _abrir(c, "B", a, b)
    c.undo_stack.push(AddAnnotationCommand(_acao("Ushiro Geri", 25, 27), c.window.table_view))
    guardar, falhar = SessionManager.save_session, [True]

    def guardar_que_falha_em_b(self, *args, **kw):
        if falhar[0] and kw.get("video_path") == str(b):
            raise PermissionError(13, "Permission denied")
        return guardar(self, *args, **kw)

    monkeypatch.setattr(SessionManager, "save_session", guardar_que_falha_em_b)
    livro = _livro_da_passada(b, "ana", 2)
    antes = _karlos(b).read_bytes()
    _importar(c, livro, monkeypatch)
    assert _passada_ativa(b) == ("default", 1)
    assert not _karlos(b, "ana", 2).exists()
    assert _karlos(b).read_bytes() == antes
    assert _tecnicas(c.window.table_view.records) == ["Kizami Tsuki", "Ushiro Geri"]
    falhar[0] = False
    _importar(c, livro, monkeypatch)
    assert _acoes_em(_karlos(b)) == ["Kizami Tsuki", "Ushiro Geri"]
    assert _acoes_em(_karlos(b, "ana", 2)) == ["Uraken", "Mawashi Geri"]
    assert _passada_ativa(b) == ("ana", 2)
    c.shortcuts.unregister()


@pytest.mark.parametrize("saida", ["hub", "ctrl_o", "analise", "inicio", "desporto", "concluir"])
def test_se_nao_se_pode_guardar_o_combate_fica_aberto(tmp_path, monkeypatch, saida):
    from karlos_core import main
    from karlos_core.views import dialogo_analisis, dialogo_deporte
    c, a, b, livro = _preparar(tmp_path)
    c.undo_stack.push(AddAnnotationCommand(_acao("Ura Mawashi", 20, 22), c.window.table_view))
    antes = _karlos(a).read_bytes()
    guardar, falhar = SessionManager.save_session, [True]

    def guardar_que_falha_em_a(self, *args, **kw):
        if falhar[0] and kw.get("video_path") == str(a):
            raise PermissionError(13, "Permission denied")
        return guardar(self, *args, **kw)

    monkeypatch.setattr(SessionManager, "save_session", guardar_que_falha_em_a)
    dialogos, abertos = [], []
    monkeypatch.setattr(dialogo_deporte, "elegir_inicio", lambda *x, **k: dialogos.append(1))
    monkeypatch.setattr(dialogo_analisis, "elegir_al_inicio", lambda *x, **k: dialogos.append(1))
    monkeypatch.setattr(main, "abrir_anotador", lambda deporte: abertos.append(deporte))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(b), "")))
    {"hub": c._on_back_to_hub,
     "ctrl_o": c._open_video,
     "analise": lambda: c._cambiar_de_analisis("time_motion"),
     "inicio": c._volver_al_inicio,
     "desporto": lambda: main.cambiar_de_deporte(c, lambda: abertos.append("ativar") or "taekwondo"),
     "concluir": c._on_finish_and_export}[saida]()
    assert c._video_path == str(a) and c.video_manager.is_loaded
    assert c.active_session_idx == _indice(c, a)
    assert c.window._stack.currentIndex() == 1
    assert _tecnicas(c.window.table_view.records) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    assert _karlos(a).read_bytes() == antes
    assert c.window._status_bar.currentMessage() == c.window.traducir_teclas(c._i18n.t("stat.autosave_falhou"))
    assert dialogos == [] and abertos == []
    assert c.window._close_callback is not None
    falhar[0] = False
    assert c._save_session()
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    c.shortcuts.unregister()


def _falhar_guardado_de(video: Path, monkeypatch) -> list:
    guardar, falhar = SessionManager.save_session, [True]

    def guardar_que_falha(self, *args, **kw):
        if falhar[0] and kw.get("video_path") == str(video):
            raise PermissionError(13, "Permission denied")
        return guardar(self, *args, **kw)

    monkeypatch.setattr(SessionManager, "save_session", guardar_que_falha)
    return falhar


def _responder_ao_fechar(monkeypatch, papel) -> list:
    vistas = []

    def exec_(caixa):
        botoes = {caixa.buttonRole(b): b for b in caixa.buttons()}
        vistas.append((caixa.text(), caixa.buttonRole(caixa.defaultButton()),
                       caixa.buttonRole(caixa.escapeButton()), sorted(r.name for r in botoes)))
        botoes[papel].click()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", exec_)
    return vistas


@pytest.mark.parametrize("resposta", ["seguir_aberto", "fechar_igualmente"])
def test_fechar_com_o_guardado_falhado_pergunta(tmp_path, monkeypatch, resposta):
    c, a, b, livro = _preparar(tmp_path)
    c.window.show()
    c.undo_stack.push(AddAnnotationCommand(_acao("Ura Mawashi", 20, 22), c.window.table_view))
    antes = _karlos(a).read_bytes()
    falhar = _falhar_guardado_de(a, monkeypatch)
    papel = (QMessageBox.ButtonRole.RejectRole if resposta == "seguir_aberto"
             else QMessageBox.ButtonRole.DestructiveRole)
    vistas = _responder_ao_fechar(monkeypatch, papel)
    fechou = c.window.close()
    assert vistas == [(c._i18n.t("dialog.cerrar_sin_guardar"), QMessageBox.ButtonRole.RejectRole,
                       QMessageBox.ButtonRole.RejectRole, ["DestructiveRole", "RejectRole"])]
    assert _karlos(a).read_bytes() == antes
    if resposta == "seguir_aberto":
        assert not fechou and c.window.isVisible()
        assert c._video_path == str(a) and c.video_manager.is_loaded
        assert _tecnicas(c.window.table_view.records) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
        falhar[0] = False
        assert c._save_session()
        assert _disco(a) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    else:
        assert fechou and not c.window.isVisible()
        assert _disco(a) == ["Gyaku Tsuki", "Mae Geri"]
    c.shortcuts.unregister()


def test_fechar_com_o_guardado_correto_nao_pergunta_nada(tmp_path, monkeypatch):
    c, a, b, livro = _preparar(tmp_path)
    c.window.show()
    c.undo_stack.push(AddAnnotationCommand(_acao("Ura Mawashi", 20, 22), c.window.table_view))
    perguntas = []
    monkeypatch.setattr(QMessageBox, "exec", lambda caixa: perguntas.append(caixa.text()))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *x, **k: perguntas.append(x)))
    assert c.window.close() and not c.window.isVisible()
    assert perguntas == []
    assert _disco(a) == ["Gyaku Tsuki", "Mae Geri", "Ura Mawashi"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("via", ["hub", "livro"])
def test_um_video_sem_ficheiro_na_passada_nova_com_ocasiao_1_comeca_vazio(tmp_path, monkeypatch, via):
    c, a, b, livro = _preparar(tmp_path)
    if via == "hub":
        c._on_back_to_hub()
        indice = SessionManager.create_round(str(a), "ana", 1, "")
        c._update_round_selector()
        c._on_round_changed(indice)
    else:
        _importar(c, _livro_da_passada(b, "ana", 1), monkeypatch)
        c._on_back_to_hub()
    assert _passada_ativa(a) == ("ana", 1)
    assert _tecnicas(c.sessions[_indice(c, a)].annotations) == []
    c._on_session_selected(_indice(c, a))
    assert _tecnicas(c.window.table_view.records) == []
    c._save_session()
    assert _acoes_em(_karlos(a, "ana", 1)) == []
    assert _acoes_em(_karlos(a)) == ["Gyaku Tsuki", "Mae Geri"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("avaliador", ["default", "ana"])
def test_ficheiro_antigo_de_um_so_ficheiro_continua_a_abrir_com_ocasiao_1(tmp_path, monkeypatch, avaliador):
    c, a, b, livro = _preparar(tmp_path)
    c._on_back_to_hub()
    x = _video(a.parent, "X.mp4")
    _gravar(x, [_acao("Ura Mawashi", 20, 22)])
    _karlos(x).rename(_karlos(x).with_name("X.karlos"))
    if avaliador != "default":
        indice = SessionManager.create_round(str(a), avaliador, 1, "")
        c._update_round_selector()
        c._on_round_changed(indice)
    c._load_sessions_from_folder(str(a.parent))
    assert _tecnicas(c.sessions[_indice(c, x)].annotations) == ["Ura Mawashi"]
    c._on_session_selected(_indice(c, x))
    assert _tecnicas(c.window.table_view.records) == ["Ura Mawashi"]
    c.shortcuts.unregister()


ESTADO = ("current_pass", "current_athlete", "sequence_counter", "current_sequence_id",
          "last_annotation_end", "last_technique_name")


def _estado(caminho: Path) -> tuple:
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return tuple(dados[campo] for campo in ESTADO)


def _gravar_com_estado(video: Path, estado: tuple, avaliador: str = "default", ocasiao: int = 1) -> None:
    SessionManager().save_session(video_path=str(video), bout_info={"competition_name": "x"},
                                  fight_start=1, fight_end=39, records=[_acao("Kizami Tsuki", 3, 4)],
                                  evaluator_id=avaliador, occasion=ocasiao, **dict(zip(ESTADO, estado)))


@pytest.mark.parametrize("aberto", ["A", "B"])
def test_uma_passada_nova_comeca_como_um_video_novo(tmp_path, monkeypatch, aberto):
    c, a, b, livro = _preparar(tmp_path)
    c._on_back_to_hub()
    _gravar_com_estado(b, (2, "AO", 7, "S7", 30, "Kizami Tsuki"))
    if aberto == "A":
        c._on_session_selected(_indice(c, a))
    else:
        c._on_session_selected(_indice(c, b))
        assert c.fight_controller.current_pass == 2
    _importar(c, _livro_da_passada(b, "ana", 2), monkeypatch)
    assert _estado(_karlos(b, "ana", 2)) == (0, "AKA", 0, "", 0, "")
    assert _estado(_karlos(b)) == (2, "AO", 7, "S7", 30, "Kizami Tsuki")
    c.shortcuts.unregister()


def test_uma_passada_que_ja_tem_ficheiro_carrega_o_seu_estado(tmp_path, monkeypatch):
    c, a, b, livro = _preparar(tmp_path)
    c._on_back_to_hub()
    _gravar_com_estado(b, (2, "AO", 7, "S7", 30, "Kizami Tsuki"))
    _gravar_com_estado(b, (1, "AKA", 3, "S3", 12, "Uraken"), "ana", 2)
    c._on_session_selected(_indice(c, b))
    _importar(c, _livro_da_passada(b, "ana", 2), monkeypatch)
    assert _acoes_em(_karlos(b, "ana", 2)) == ["Uraken", "Mawashi Geri"]
    assert _estado(_karlos(b, "ana", 2)) == (1, "AKA", 3, "S3", 12, "Uraken")
    c.shortcuts.unregister()


DADOS_DO_HUB = {"athlete_a_name": "Rui", "competition_name": "Open"}


def _escrever_dados_no_hub(c, video: Path, monkeypatch) -> None:
    from karlos_core.controllers.anotador import sesiones

    class Janela:
        Accepted = 1

        def __init__(self, **kw):
            self.bout_info = dict(DADOS_DO_HUB)

        def exec(self):
            return 1

    monkeypatch.setattr(sesiones, "BoutInfoPopup", Janela)
    c._on_edit_bout_info_from_hub(_indice(c, video))


def _indice_da_passada(video: Path, avaliador: str, ocasiao: int) -> int:
    return next(i for i, r in enumerate(SessionManager.list_rounds(str(video)))
                if (r["evaluator_id"], r["occasion"]) == (avaliador, ocasiao))


@pytest.mark.parametrize("caminho", ["volta_ao_hub", "apagar_outra_passada"])
def test_os_dados_do_combate_escritos_no_hub_sobrevivem_sem_mudar_de_passada(tmp_path, monkeypatch, caminho):
    c, a, b, livro = _preparar(tmp_path, b_com_sessao=False)
    c._on_back_to_hub()
    if caminho == "apagar_outra_passada":
        indice = SessionManager.create_round(str(a), "ana", 2, "")
        c._update_round_selector()
        c._on_round_changed(indice)
        c._on_round_changed(_indice_da_passada(a, "default", 1))
    _escrever_dados_no_hub(c, b, monkeypatch)
    if caminho == "volta_ao_hub":
        c._on_session_selected(_indice(c, a))
        c._on_back_to_hub()
    else:
        c._delete_round(_indice_da_passada(a, "ana", 2), QDialog())
        assert len(SessionManager.list_rounds(str(a))) == 1
    assert _passada_ativa(b) == ("default", 1)
    assert c.sessions[_indice(c, b)].bout_metadata == DADOS_DO_HUB
    c._on_session_selected(_indice(c, b))
    assert c._bout_info == DADOS_DO_HUB
    c.shortcuts.unregister()


@pytest.mark.parametrize("via", ["nova_passada", "apagar_a_ativa"])
def test_um_video_sem_ficheiro_comeca_vazio_ao_voltar_a_passada_default_1(tmp_path, monkeypatch, via):
    c, a, b, livro = _preparar(tmp_path, b_com_sessao=False)
    c._on_back_to_hub()
    SessionManager().save_session(video_path=str(b), bout_info={"competition_name": "x"}, fight_start=1,
                                  fight_end=39, records=[_acao("Uraken", 6, 9)], evaluator_id="ana", occasion=1)
    ana = SessionManager.create_round(str(a), "ana", 1, "")
    c._update_round_selector()
    c._on_round_changed(ana)
    assert _tecnicas(c.sessions[_indice(c, b)].annotations) == ["Uraken"]
    if via == "nova_passada":
        monkeypatch.setattr(QDialog, "exec", lambda janela: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(QSpinBox, "value", lambda caixa: 1)
        c._on_new_round()
    else:
        c._delete_round(ana, QDialog())
    assert _passada_ativa(b) == ("default", 1)
    assert _tecnicas(c.sessions[_indice(c, b)].annotations) == []
    c._on_session_selected(_indice(c, b))
    assert _tecnicas(c.window.table_view.records) == []
    c._save_session()
    assert _acoes_em(_karlos(b)) == []
    assert _acoes_em(_karlos(b, "ana", 1)) == ["Uraken"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("modo, sufixo", [("time_motion", "tm"), ("technical_tactical", "tt")])
@pytest.mark.parametrize("via", ["hub", "livro"])
def test_nos_cadernos_a_passada_ana_1_nao_recebe_as_acoes_de_default_1(tmp_path, monkeypatch, via, modo, sufixo):
    c, a, b, livro = _preparar(tmp_path)
    c._on_back_to_hub()
    SessionManager.poner_cuaderno(modo)
    _gravar(a, [_acao("Ura Mawashi", 20, 22)])
    caderno = a.parent / ".karlos_sessions" / f"A__default__1__{sufixo}.karlos"
    assert caderno.exists()
    assert c._cambiar_de_analisis(modo)
    c._on_session_selected(_indice(c, a))
    assert _tecnicas(c.window.table_view.records) == ["Ura Mawashi"]
    if via == "hub":
        c._on_back_to_hub()
        indice = SessionManager.create_round(str(a), "ana", 1, "")
        c._update_round_selector()
        c._on_round_changed(indice)
    else:
        _importar(c, _livro_da_passada(b, "ana", 1), monkeypatch)
        c._on_back_to_hub()
    assert _passada_ativa(a) == ("ana", 1)
    assert _tecnicas(c.sessions[_indice(c, a)].annotations) == []
    assert c._borrar_anotaciones(_indice(c, a), conservar_paradas=False) == 0
    assert c._marcar_concluido(_indice(c, a), True) is False
    c._on_session_selected(_indice(c, a))
    assert _tecnicas(c.window.table_view.records) == []
    c._save_session()
    assert _acoes_em(caderno.with_name(f"A__ana__1__{sufixo}.karlos")) == []
    assert _acoes_em(caderno) == ["Ura Mawashi"]
    assert not json.loads(caderno.read_text(encoding="utf-8")).get("concluido")
    c.shortcuts.unregister()


@pytest.mark.parametrize("modo, sufixo, categoria", [("time_motion", "tm", "PHASE"),
                                                      ("technical_tactical", "tt", "ATTACK")])
def test_a_migracao_para_o_caderno_continua_na_passada_ana_1(tmp_path, monkeypatch, modo, sufixo, categoria):
    c, a, b, livro = _preparar(tmp_path)
    c._on_back_to_hub()
    linha = Annotation(athlete="AKA", category=categoria, subcategory="", technique="Uraken", f_start=6, f_end=6)
    SessionManager().save_session(video_path=str(a), bout_info={"analysis": modo}, fight_start=1, fight_end=39,
                                  records=[linha], evaluator_id="ana", occasion=1)
    plano = _karlos(a, "ana", 1)
    assert plano.exists()
    assert c._cambiar_de_analisis(modo)
    indice = SessionManager.create_round(str(a), "ana", 1, "")
    c._update_round_selector()
    c._on_round_changed(indice)
    assert _tecnicas(c.sessions[_indice(c, a)].annotations) == ["Uraken"]
    assert not plano.exists()
    assert _acoes_em(plano.with_name(f"A__ana__1__{sufixo}.karlos")) == ["Uraken"]
    assert _acoes_em(_karlos(a)) == ["Gyaku Tsuki", "Mae Geri"]
    c.shortcuts.unregister()


@pytest.mark.parametrize("via", ["hub", "livro", "passada_ana_2"])
def test_um_video_sem_sessao_comeca_do_zero_depois_de_outro_video(tmp_path, monkeypatch, via):
    c, a, b, livro = _preparar(tmp_path, b_com_sessao=False)
    c._on_back_to_hub()
    _gravar_com_estado(a, (2, "AO", 7, "S7", 30, "Kizami Tsuki"))
    if via == "passada_ana_2":
        _gravar_com_estado(a, (2, "AO", 7, "S7", 30, "Kizami Tsuki"), "ana", 2)
        indice = SessionManager.create_round(str(a), "ana", 2, "")
        c._update_round_selector()
        c._on_round_changed(indice)
    c._on_session_selected(_indice(c, a))
    assert c.fight_controller.current_pass == 2
    assert c.window.annotation_panel.athlete == "AO"
    if via == "livro":
        _importar(c, livro, monkeypatch)
    else:
        c._on_back_to_hub()
        c._on_session_selected(_indice(c, b))
        c._save_session()
    avaliador, ocasiao = _passada_ativa(b)
    assert _estado(_karlos(b, avaliador, ocasiao)) == (0, "AKA", 0, "", 0, "")
    c.shortcuts.unregister()


def test_os_dados_do_hub_sobrevivem_tambem_com_ocasiao_2(tmp_path, monkeypatch):
    c, a, b, livro = _preparar(tmp_path, b_com_sessao=False)
    c._on_back_to_hub()
    indice = SessionManager.create_round(str(a), "ana", 2, "")
    c._update_round_selector()
    c._on_round_changed(indice)
    _escrever_dados_no_hub(c, b, monkeypatch)
    c._on_session_selected(_indice(c, a))
    c._on_back_to_hub()
    assert _passada_ativa(b) == ("ana", 2)
    assert c.sessions[_indice(c, b)].bout_metadata == DADOS_DO_HUB
    c._on_session_selected(_indice(c, b))
    assert c._bout_info == DADOS_DO_HUB
    c._on_back_to_hub()
    c._on_round_changed(_indice_da_passada(a, "default", 1))
    assert c.sessions[_indice(c, b)].bout_metadata == {}
    c.shortcuts.unregister()
