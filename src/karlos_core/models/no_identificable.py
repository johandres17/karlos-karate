from __future__ import annotations

from karlos_core.utils.i18n import I18n


def _t(clave: str) -> str:
    return I18n().t(clave)


MOTIVOS = [
    (_t("tree.m_arbitro"), "Mot:Referee"),
    (_t("tree.m_fuera"), "Mot:OutOfFrame"),
    (_t("tree.m_tapado"), "Mot:Occluded"),
    (_t("tree.m_corte"), "Mot:CameraCut"),
    (_t("tree.m_rapido"), "Mot:TooFast"),
    (_t("tree.m_video"), "Mot:VideoFault"),
    (_t("tree.m_otro"), "Mot:Other"),
]


def motivos_no_identificable() -> list[tuple[str, str]]:
    return [(etiqueta, clave[4:]) for etiqueta, clave in MOTIVOS]
