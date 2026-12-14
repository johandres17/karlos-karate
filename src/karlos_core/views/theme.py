from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from karlos_core.models.technique import AppColors


@dataclass(frozen=True)
class Palette:
    bg_root: str = "#0C0D10"
    surface_1: str = "#121418"
    surface_2: str = "#181B20"
    surface_3: str = "#20242B"
    border_subtle: str = "#1D2026"
    border_default: str = "#2A2E36"
    border_hover: str = "#3A404A"
    text_primary: str = "#ECEEF1"
    text_secondary: str = "#ADB4BF"
    text_tertiary: str = "#9098A4"
    text_disabled: str = "#4A505A"
    accent: str = "#E0B45A"
    accent_hover: str = "#EAC375"
    accent_pressed: str = "#C99C45"
    accent_soft: str = surface_3
    text_on_accent: str = "#14110A"
    aka: str = "#E5484D"
    aka_dim: str = "#2B1517"
    ao: str = "#4C8EF7"
    ao_dim: str = "#13233D"
    positive: str = "#4CC38A"
    overlay: str = "rgba(12,13,16,210)"
    scroll_thumb: str = "rgba(255,255,255,0.13)"
    scroll_hover: str = "rgba(255,255,255,0.25)"
    tooltip_fill: str = "#1E222A"
    tooltip_border: str = "#343A46"
    inactive_selection: str = "#242933"
    zoom_window: str = "rgba(255,255,255,0.06)"
    pending_span: str = "rgba(224,180,90,0.18)"
    radius_video: int = 14
    overview_height: int = 34
    marking_flash: str = zoom_window
    dialog_border: str = "#2E3440"
    dialog_fill: str = "#15181E"
    transport_height: int = 48
    clip_radius: int = 6
    clip_label_min: int = 44
    scrollbar_width: int = 6

    bg_alt: str = bg_root
    bg_deeper: str = bg_root
    panel_dark: str = surface_1
    bg_table_alt: str = surface_1
    border_strong: str = border_default
    text_bright: str = text_primary
    border_checked_glow: str = border_default
    text_inverse: str = text_primary
    bg_selection: str = accent_soft
    grey_light: str = text_secondary
    grey_888: str = text_secondary
    accent_blue: str = accent
    accent_blue_light: str = accent_hover
    accent_blue_lighter: str = accent_hover
    aka_dark: str = aka
    aka_light: str = aka
    ao_dark: str = ao
    waza_fg: str = ao
    waza_glow: str = ao
    ippon_fg: str = accent
    ippon_bg: str = accent_soft
    ippon_glow: str = accent_hover
    yuko_bg: str = surface_1
    success: str = positive
    success_hover: str = positive
    success_glow: str = positive
    success_alt: str = positive
    warning: str = accent
    warning_amber: str = accent
    danger: str = aka
    timeline_aka: str = aka
    chart_green: str = positive
    chart_orange: str = accent
    misc_gold: str = accent_pressed
    misc_green_bright: str = positive
    misc_orange: str = accent
    misc_grey_bg: str = bg_root
    misc_offwhite: str = text_primary

    size_display: int = 22
    size_title: int = 15
    size_body: int = 13
    size_label: int = 12
    size_micro: int = 11
    size_numeric: int = 18
    size_meta: int = 11
    size_ruler: float = 11
    scale_height: int = 16
    detail_lane_height: int = 20
    overview_lane_height: int = 6
    playhead_radius: int = 6
    playhead_hover_radius: int = 7
    radius_control: int = 8
    radius_card: int = 12
    radius_dialog: int = 14
    radius_pill: int = 18
    control_height: int = 32
    compact_height: int = 28
    option_height: int = 36
    table_height: int = 44
    icon_size: int = 16
    space_4: int = 4
    space_8: int = 8
    space_12: int = 12
    space_16: int = 16
    space_24: int = 24
    space_32: int = 32

    medida_0: int = 0
    medida_1: int = 1
    medida_2: int = 2
    medida_3: int = 3
    medida_5: int = 5
    medida_6: int = 6
    medida_9: int = 9
    medida_10: int = 10
    medida_11: int = 11
    medida_13: int = 13
    medida_14: int = 14
    medida_17: int = 17
    medida_18: int = 18
    medida_20: int = 20
    medida_22: int = 22
    medida_26: int = 26
    medida_28: int = 28
    medida_30: int = 30
    medida_34: int = 34
    medida_36: int = 36
    medida_38: int = 38
    medida_40: int = 40
    medida_44: int = 44
    medida_52: int = 52
    medida_55: int = 55
    medida_60: int = 60
    medida_72: int = 72
    medida_80: int = 80
    medida_168: int = 168
    medida_170: int = 170
    medida_180: int = 180
    medida_200: int = 200
    medida_230: int = 230
    medida_240: int = 240
    medida_260: int = 260
    medida_270: int = 270
    medida_280: int = 280
    medida_380: int = 380
    medida_400: int = 400
    medida_480: int = 480
    medida_520: int = 520
    medida_560: int = 560
    medida_600: int = 600
    medida_620: int = 620
    medida_800: int = 800
    medida_920: int = 920
    medida_16777215: int = 16777215

    @classmethod
    def from_config(cls, colors: AppColors) -> "Palette":
        return cls()


class Spacing:
    XS: ClassVar[int] = 4
    SM: ClassVar[int] = 8
    MD: ClassVar[int] = 12
    LG: ClassVar[int] = 16
    XL: ClassVar[int] = 24
    XXL: ClassVar[int] = 24
    XXXL: ClassVar[int] = 32
    HUGE: ClassVar[int] = 48


FAMILIA_INTERFAZ = "Inter"
_familias_propias: set[str] = set()
_fuentes_cargadas = False


def cargar_fuentes() -> None:
    global _fuentes_cargadas
    from PySide6.QtGui import QFontDatabase, QGuiApplication
    if _fuentes_cargadas or QGuiApplication.instance() is None:
        return
    from karlos_core.utils.resource_path import resource_path
    carpeta = resource_path("karlos_core", "resources", "fonts")
    for ruta in sorted(carpeta.glob("*.ttf")):
        numero = QFontDatabase.addApplicationFont(str(ruta))
        if numero >= 0:
            _familias_propias.update(QFontDatabase.applicationFontFamilies(numero))
    _fuentes_cargadas = True


def _fuente(familia: str, del_sistema):
    from PySide6.QtGui import QFont, QFontDatabase
    cargar_fuentes()
    base = QFontDatabase.systemFont(del_sistema)
    if familia not in _familias_propias:
        return base
    fuente = QFont(familia)
    if base.pointSizeF() > 0:
        fuente.setPointSizeF(base.pointSizeF())
    return fuente


class Typography:
    @staticmethod
    def interfaz():
        from PySide6.QtGui import QFontDatabase
        return _fuente(FAMILIA_INTERFAZ, QFontDatabase.GeneralFont)

    @staticmethod
    def numerica():
        from PySide6.QtGui import QFont, QFontDatabase
        fuente = _fuente(FAMILIA_INTERFAZ, QFontDatabase.GeneralFont)
        if fuente.family() == FAMILIA_INTERFAZ:
            fuente.setFeature(QFont.Tag("tnum"), 1)
        return fuente

    SIZE_H1: ClassVar[int] = 22
    SIZE_H2: ClassVar[int] = 15
    SIZE_H3: ClassVar[int] = 13
    SIZE_BODY: ClassVar[int] = 13
    SIZE_SMALL: ClassVar[int] = 12
    SIZE_XS: ClassVar[int] = 11

    WEIGHT_BOLD: ClassVar[int] = 700
    WEIGHT_SEMIBOLD: ClassVar[int] = 600
    WEIGHT_MEDIUM: ClassVar[int] = 500
    WEIGHT_REGULAR: ClassVar[int] = 400

    TNUM: ClassVar[str] = "'tnum' on, 'lnum' on"


COLORES_REGISTRO = {"Red": "#D32F2F", "Blue": "#1976D2", "White": "#C6D0DC",
                    "Black": "#1A1A1A", "Green": "#2B9E66", "Yellow": "#D5A021"}


def build_global_qss(p: Palette) -> str:
    from karlos_core.views.componentes import material_qss, sistema_qss
    from karlos_core.views.estilos_vistas import estilos_vistas
    return f"""

    QMainWindow {{
        background: {p.bg_root};
    }}
    QWidget {{
        background: {p.bg_root};
        color: {p.text_primary};
        font-size: {Typography.SIZE_BODY}px;
    }}

    QMenuBar {{
        background: {p.surface_1};
        color: {p.text_secondary};
        border-bottom: 1px solid {p.border_subtle};
        padding: 2px {Spacing.SM}px;
        font-size: {Typography.SIZE_SMALL}px;
    }}
    QMenuBar::item:selected {{
        background: {p.surface_2};
        color: {p.text_primary};
        border-radius: 4px;
    }}
    QMenu {{
        background: {p.surface_2};
        color: {p.text_primary};
        border: 1px solid {p.border_default};
        border-radius: 10px;
        padding: {Spacing.XS}px;
    }}
    QMenu::item {{
        padding: 6px 24px 6px {Spacing.MD}px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background: {p.surface_2};
    }}
    QMenu::separator {{
        height: 1px;
        background: {p.border_subtle};
        margin: {Spacing.XS}px {Spacing.SM}px;
    }}

    QDockWidget {{
        color: {p.text_primary};
        titlebar-close-icon: url(none);
        titlebar-normal-icon: url(none);
    }}
    QDockWidget::title {{
        background: {p.surface_1};
        color: {p.text_secondary};
        padding: 6px {Spacing.MD}px;
        border-bottom: 1px solid {p.border_subtle};
        font-size: {Typography.SIZE_SMALL}px;
        font-weight: {Typography.WEIGHT_SEMIBOLD};
        letter-spacing: 0.5px;
        text-transform: uppercase;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border_default};
        border-radius: 4px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.text_disabled};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 0;
    }}
    QScrollBar::handle:horizontal {{
        background: {p.border_default};
        border-radius: 4px;
        min-width: 30px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {p.text_disabled};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QToolTip {{
        background: {p.surface_3};
        color: {p.text_primary};
        border: 1px solid {p.border_hover};
        border-radius: {p.radius_control}px;
        padding: {Spacing.XS}px {Spacing.SM}px;
        font-size: {Typography.SIZE_XS}px;
    }}

    QMessageBox QLabel {{
        background: transparent;
    }}

    QStatusBar {{
        background: {p.surface_1};
        color: {p.text_secondary};
        border: none;
        font-size: {Typography.SIZE_SMALL}px;
        padding: 2px {Spacing.SM}px;
    }}

    QGroupBox {{
        color: {p.text_secondary};
        font-weight: {Typography.WEIGHT_BOLD};
        font-size: {Typography.SIZE_XS}px;
        letter-spacing: 0.8px;
        border: none;
        text-transform: uppercase;
        margin-top: {Spacing.SM}px;
        padding-top: {Spacing.XS}px;
        background: transparent;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 2px;
        padding: 0 2px;
        background: transparent;
    }}

    QPushButton {{
        background: {p.surface_1};
        color: {p.text_primary};
        border: 1px solid {p.border_default};
        border-radius: {p.radius_control}px;
        padding: 6px {Spacing.LG}px;
        font-size: {Typography.SIZE_BODY}px;
        font-weight: {Typography.WEIGHT_MEDIUM};
    }}
    QPushButton:hover {{
        background: {p.surface_2};
        border: 1px solid {p.border_hover};
    }}
    QPushButton:pressed {{
        background: {p.bg_deeper};
        border: 1px solid {p.border_default};
    }}
    QPushButton:focus {{
        border: 1px solid {p.accent};
        outline: none;
    }}
    QPushButton:disabled {{
        background: transparent;
        color: {p.text_disabled};
        border: 1px solid {p.border_subtle};
    }}
    QPushButton[clase="primario"] {{
        background: {p.accent};
        color: {p.text_on_accent};
        border: 1px solid {p.accent};
        font-weight: {Typography.WEIGHT_SEMIBOLD};
    }}
    QPushButton[clase="primario"]:hover {{
        background: {p.ippon_glow};
        border: 1px solid {p.ippon_glow};
    }}
    QPushButton[clase="primario"]:pressed {{
        background: {p.misc_gold};
        border: 1px solid {p.misc_gold};
    }}
    QPushButton[clase="primario"]:disabled {{
        background: {p.surface_2};
        color: {p.text_disabled};
        border: 1px solid {p.border_subtle};
    }}

    QLineEdit, QTextEdit, QPlainTextEdit {{
        background: {p.surface_2};
        color: {p.text_primary};
        border: 1px solid {p.border_default};
        border-radius: {p.radius_control}px;
        padding: 6px {Spacing.SM}px;
        font-size: {Typography.SIZE_SMALL}px;
        selection-background-color: {p.bg_selection};
        selection-color: {p.text_primary};
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {p.accent};
        background: {p.surface_1};
    }}
    QLineEdit:hover, QTextEdit:hover {{
        border: 1px solid {p.border_hover};
    }}

    QComboBox {{
        background: {p.surface_1};
        color: {p.text_primary};
        border: 1px solid {p.border_default};
        border-radius: {p.radius_control}px;
        padding: 5px {Spacing.SM}px;
        font-size: {Typography.SIZE_SMALL}px;
    }}
    QComboBox:hover {{ border: 1px solid {p.border_hover}; }}
    QComboBox:focus {{ border: 1px solid {p.accent}; }}
    QComboBox::drop-down {{ border: none; width: 20px; }}
    QComboBox QAbstractItemView {{
        background: {p.surface_1};
        color: {p.text_primary};
        border: 1px solid {p.border_default};
        border-radius: 4px;
        selection-background-color: {p.surface_2};
    }}

    QSpinBox, QDoubleSpinBox {{
        background: {p.surface_1};
        color: {p.text_primary};
        border: 1px solid {p.border_default};
        border-radius: {p.radius_control}px;
        padding: 5px {Spacing.SM}px;
        font-size: {Typography.SIZE_SMALL}px;
    }}
    QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {p.accent}; }}

    QCheckBox, QRadioButton {{
        color: {p.text_primary};
        spacing: {Spacing.SM}px;
        font-size: {Typography.SIZE_SMALL}px;
    }}
    QCheckBox::indicator, QRadioButton::indicator {{
        width: 16px; height: 16px;
        border: 1px solid {p.border_default};
        border-radius: 4px;
        background: {p.surface_1};
    }}
    QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
        border: 1px solid {p.border_hover};
    }}
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
        background: {p.accent};
        border: 1px solid {p.accent};
    }}
    QRadioButton::indicator {{ border-radius: {p.radius_control}px; }}

    QSlider::groove:horizontal {{
        background: {p.border_subtle};
        height: 4px; border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {p.text_primary};
        width: 14px; height: 14px;
        margin: -5px 0; border-radius: 7px;
    }}
    QSlider::handle:horizontal:hover {{ background: {p.accent}; }}
    QSlider::sub-page:horizontal {{
        background: {p.accent};
        border-radius: 2px;
    }}

    QScrollArea {{ border: none; background: transparent; }}
    QSplitter::handle {{ background: {p.border_subtle}; }}

    QTabWidget::pane {{
        border: 1px solid {p.border_subtle};
        border-radius: {p.radius_control}px;
        background: {p.surface_1};
    }}
    QTabBar::tab {{
        background: transparent;
        color: {p.text_secondary};
        border: 1px solid transparent;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        padding: 6px {Spacing.LG}px;
        font-size: {Typography.SIZE_SMALL}px;
        font-weight: {Typography.WEIGHT_MEDIUM};
    }}
    QTabBar::tab:selected {{
        background: {p.surface_1};
        color: {p.text_primary};
        border-bottom: 2px solid {p.accent};
    }}
    QTabBar::tab:hover {{ color: {p.text_primary}; }}

    QProgressBar {{
        background: {p.border_subtle};
        border: none; border-radius: 4px; height: 8px;
        text-align: center;
        font-size: {Typography.SIZE_XS}px;
        color: {p.text_secondary};
    }}
    QProgressBar::chunk {{
        background: {p.accent};
        border-radius: 4px;
    }}

    QTableView, QTreeView, QListView {{
        background: {p.bg_root};
        color: {p.text_primary};
        border: 1px solid {p.border_subtle};
        border-radius: {p.radius_control}px;
        gridline-color: {p.border_subtle};
        selection-background-color: {p.surface_2};
        selection-color: {p.text_primary};
    }}
    QHeaderView::section {{
        background: {p.surface_1};
        color: {p.text_secondary};
        border: none;
        border-bottom: 1px solid {p.border_subtle};
        padding: 6px {Spacing.SM}px;
        font-size: {Typography.SIZE_SMALL}px;
        font-weight: {Typography.WEIGHT_SEMIBOLD};
    }}
    QHeaderView::section:hover {{ color: {p.text_primary}; }}


    QDialog {{
        background: {p.surface_1};
        border: 1px solid {p.border_default};
        border-radius: {p.radius_dialog}px;
    }}
    QMessageBox {{ background: {p.surface_1}; }}
    QMessageBox QPushButton {{ min-width: 84px; }}
    """ + material_qss(p) + estilos_vistas(p) + sistema_qss(p)


def __getattr__(nombre):
    if nombre.startswith('__'):
        raise AttributeError(nombre)
    if nombre == 'TintaTiempo':
        from karlos_core.views.tinta_tiempo import TintaTiempo
        return TintaTiempo
    from karlos_core.views import componentes
    if hasattr(componentes, nombre):
        return getattr(componentes, nombre)
    raise AttributeError(nombre)
