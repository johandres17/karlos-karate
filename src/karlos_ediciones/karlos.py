from __future__ import annotations

from pathlib import Path

from karlos_boxing import BoxingPack
from karlos_core import identidad
from karlos_karate import KaratePack
from karlos_kickboxing import KickboxingPack
from karlos_libre.studio import STUDIO
from karlos_taekwondo import TaekwondoPack

EDICION = identidad.Edicion(
    nombre="Karlos",
    version="1.0.1",
    identificador="com.karlitos.karlos",
    ajustes=("Karlitos", "Karlos"),
    carpeta=Path.home() / ".karlos",
    deportes=(
        ("karate", KaratePack),
        ("taekwondo", TaekwondoPack),
        ("box", BoxingPack),
        ("kickboxing", KickboxingPack),
    ),
    descriptor="Strike Sports Annotation",
    ajustes_anteriores=("Karlitos", "KarlosKarate"),
    carpeta_anterior=Path.home() / ".karlos_karate",
    studio=STUDIO,
    programas_de_un_deporte=(("Karlos Karate", "karate"), ("Karlos Taekwondo", "taekwondo"),
                            ("Karlos Boxing", "box"), ("Karlos Kickboxing", "kickboxing")),
)


def poner_en_marcha() -> None:
    identidad.poner_en_marcha(EDICION)


def arrancar() -> None:
    poner_en_marcha()
    from karlos_core.main import main
    main()


if __name__ == "__main__":
    arrancar()
