from __future__ import annotations

import re
from karlos_core.views.theme import Palette


def estilos_vistas(p):
    reglas = [
        ('animaciones_1', 'background:transparent;border:none;'),
        ('animaciones_2', f'background:{Palette().zoom_window};border:none;border-radius:{Palette().radius_control}px;'),
        ('annotation_panel_3', 'QScrollArea{border:none;background:transparent;}'),
        ('annotation_panel_4', f'background:{p.bg_root};'),
        ('annotation_panel_5', f'QPushButton{{background-color:{p.surface_2};color:{p.text_bright};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;padding:{Palette().medida_2}px {Palette().space_4}px;font-size:{Palette().size_micro}px;text-align:left;font-weight:500;}}QPushButton:hover{{background-color:{p.surface_3};border:{Palette().medida_1}px solid {p.border_hover};}}QPushButton:pressed{{background-color:{Palette().accent_soft};border:{Palette().medida_1}px solid {p.accent_blue};color:{p.text_inverse};}}'),
        ('annotation_panel_6', f'QGroupBox{{color:{p.text_disabled};font-weight:bold;font-size:{Palette().size_micro}px;letter-spacing:0.8px;border:none;text-transform:uppercase;margin-top:{Palette().space_4}px;padding-top:{Palette().space_4}px;background:transparent;}}QGroupBox::title{{subcontrol-origin:margin;left:{Palette().medida_2}px;padding:0 {Palette().medida_2}px;background:transparent;}}'),
        ('annotation_panel_7', f'QGroupBox{{color:{p.warning};font-weight:bold;font-size:{Palette().size_micro}px;letter-spacing:0.8px;border:none;text-transform:uppercase;margin-top:{Palette().space_4}px;padding-top:{Palette().space_4}px;background:transparent;}}QGroupBox::title{{subcontrol-origin:margin;left:{Palette().medida_2}px;padding:0 {Palette().medida_2}px;background:transparent;}}'),
        ('annotation_panel_8', f'QPushButton{{background-color:{p.surface_2};color:{p.text_bright};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;padding:{Palette().medida_2}px {Palette().space_4}px;font-size:{Palette().size_micro}px;text-align:left;font-weight:500;}}QPushButton:hover{{background-color:{p.surface_3};border:{Palette().medida_1}px solid {p.border_hover};}}QPushButton:pressed{{background-color:{Palette().accent_soft};border:{Palette().medida_1}px solid {p.accent_blue};color:{p.text_inverse};}}'),
        ('annotations_table_9', f'color:{p.text_disabled};font-size:{Palette().size_meta}px;font-weight:700;letter-spacing:{Palette().medida_1}px;text-transform:uppercase;background:transparent;border:none;'),
        ('annotations_table_10', f'color:{p.text_secondary};font-size:{Palette().size_label}px;font-weight:400;background:transparent;border:none;'),
        ('annotations_table_11', f'QTableWidget{{background:{p.bg_alt};color:{p.text_bright};gridline-color:transparent;border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;outline:none;selection-background-color:{Palette().accent_soft};selection-color:{p.text_bright};alternate-background-color:{p.bg_table_alt};}}QTableWidget::item{{padding:{Palette().space_4}px {Palette().space_8}px;border:none;border-bottom:{Palette().medida_1}px solid {p.surface_2};}}QHeaderView::section{{background:{p.surface_2};color:{p.text_disabled};font-weight:600;padding:{Palette().space_8}px {Palette().medida_6}px;font-size:{Palette().size_meta}px;border:none;border-bottom:{Palette().medida_1}px solid {p.border_default};border-right:none;text-transform:uppercase;letter-spacing:0.5px;}}QTableWidget::item:selected{{background:{Palette().accent_soft};color:{p.text_bright};outline:none;border:none;}}QTableCornerButton::section{{background:{p.surface_2};border:none;}}'),
        ('annotations_table_12', f'QPushButton{{background:transparent;color:{p.accent_blue};border:{Palette().medida_1}px solid {p.accent_blue};border-radius:{Palette().radius_control}px;padding:{Palette().medida_5}px {Palette().space_12}px;font-size:{Palette().size_label}px;font-weight:500;}}QPushButton:hover{{background:{Palette().surface_3};}}'),
        ('annotations_table_13', f'QPushButton{{background:transparent;color:{p.aka};border:{Palette().medida_1}px solid {p.aka};border-radius:{Palette().radius_control}px;padding:{Palette().medida_5}px {Palette().space_12}px;font-size:{Palette().size_label}px;font-weight:500;}}QPushButton:hover{{background:{Palette().accent_soft};}}'),
        ('bout_info_popup_14', f'background:{p.border_subtle};min-height:{Palette().medida_1}px;max-height:{Palette().medida_1}px;border:none;'),
        ('bout_info_popup_15', 'background:transparent;'),
        ('bout_info_popup_16', 'background:transparent;'),
        ('bout_info_popup_17', 'background:transparent;border:none;'),
        ('componentes_18', f'QFrame#cabeceraHoja{{background:transparent;border:none;border-bottom:1px solid {p.dialog_border};}}'),
        ('componentes_19', 'background:transparent;'),
        ('componentes_20', f'QFrame#pieHoja{{background:transparent;border:none;border-top:1px solid {p.dialog_border};}}'),
        ('componentes_21', f'background:transparent;border:none;color:{p.text_primary};font-size:{p.size_title}px;font-weight:600;'),
        ('componentes_22', f'background:transparent;border:1px solid {Palette().accent};border-radius:{Palette().radius_control}px;'),
        ('detail_popup_23', ''),
        ('edit_annotation_popup_24', f'color:{p.text_primary};font-size:{Palette().size_display}px;font-weight:600;background:transparent;border:none;'),
        ('edit_annotation_popup_25', f'background:{Palette().surface_2};color:{p.text_primary};border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;padding:{Palette().space_4}px {Palette().medida_6}px;'),
        ('edit_annotation_popup_26', f'QPushButton{{background:{p.surface_1};color:{p.text_secondary};border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_control}px;padding:{Palette().space_8}px {Palette().medida_20}px;font-size:{Palette().size_body}px;font-weight:600;}}QPushButton:hover{{background:{Palette().surface_2};}}'),
        ('edit_annotation_popup_27', f'QComboBox{{background:{Palette().surface_2};color:{Palette().text_primary};border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_control}px;padding:{Palette().medida_6}px {Palette().medida_10}px;font-size:{Palette().size_label}px;min-height:{Palette().medida_20}px;}}QComboBox:hover{{border:{Palette().medida_1}px solid {Palette().border_default};}}QComboBox::drop-down{{border:none;width:{Palette().space_24}px;}}QComboBox QAbstractItemView{{background:{Palette().surface_2};color:{Palette().text_primary};border:{Palette().medida_1}px solid {Palette().border_default};selection-background-color:{Palette().text_disabled};}}'),
        ('edit_annotation_popup_28', f'color:{p.text_secondary};font-size:{Palette().size_label}px;background:transparent;border:none;'),
        ('fight_end_popup_29', f'QDialog{{background:{p.dialog_fill};}}'),
        ('fight_end_popup_30', f'color:{p.text_primary};font-size:{Palette().size_numeric}px;font-weight:600;letter-spacing:0.3px;background:transparent;border:none;'),
        ('fight_end_popup_31', f'color:{p.text_secondary};font-size:{Palette().size_body}px;font-weight:400;background:transparent;border:none;'),
        ('fight_end_popup_32', f'background:{p.border_subtle};'),
        ('fight_end_popup_33', f'background:{p.border_subtle};'),
        ('fight_end_popup_34', 'background:transparent;'),
        ('fight_end_popup_35', f'color:{p.text_secondary};font-size:{Palette().size_body}px;font-weight:400;background:transparent;border:none;'),
        ('fight_end_popup_36', 'background:transparent;'),
        ('guided_panel_37', f'color:{p.text_secondary};font-size:{Palette().size_meta}px;background:transparent;border:none;'),
        ('guided_panel_38', f'color:{p.accent};font-size:{Palette().size_meta}px;font-weight:600;background:transparent;border:none;'),
        ('guided_panel_39', f'color:{p.text_primary};font-size:{Palette().size_title}px;font-weight:700;background:transparent;border:none;'),
        ('guided_panel_40', f'color:{p.accent};font-size:{Palette().size_label}px;font-weight:600;background:transparent;border:none;'),
        ('guided_panel_42', f'background:{p.surface_1};border:none;'),
        ('guided_panel_43', f'color:{p.text_secondary};font-size:{Palette().size_micro}px;font-weight:700;letter-spacing:1.2px;padding:{Palette().space_4}px {Palette().medida_2}px 0 {Palette().medida_2}px;background:transparent;border:none;'),
        ('log_compacto_44', f'background:{p.surface_1};'),
        ('log_compacto_45', f'color:{p.text_primary};font-size:{Palette().size_micro}px;font-weight:700;letter-spacing:1.2px;background:transparent;border:none;'),
        ('log_compacto_46', f'color:{p.text_secondary};font-size:{Palette().size_micro}px;background:transparent;border:none;'),
        ('log_compacto_47', f'QListWidget{{background:{Palette().bg_root};border:none;outline:none;}}QListWidget::item{{border:none;}}QScrollBar:vertical{{width:6px;background:transparent;margin:0;}}QScrollBar::handle:vertical{{background:{Palette().scroll_thumb};border-radius:3px;min-height:26px;}}QScrollBar::handle:vertical:hover{{background:{Palette().scroll_hover};}}QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}'),
        ('log_compacto_48', f'QMenu{{background:{p.surface_1};color:{p.text_primary};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;padding:{Palette().space_4}px;font-size:{Palette().size_label}px;}}QMenu::item{{padding:{Palette().medida_5}px {Palette().medida_18}px;border-radius:{Palette().radius_control}px;}}QMenu::item:selected{{background:{p.border_default};}}'),
        ('log_compacto_49', f'QPushButton{{background:transparent;border:none;padding:0;}}QPushButton:hover{{background:{Palette().surface_3};border-radius:{Palette().radius_control}px;}}'),
        ('main_window_50', f'color:{p.border_subtle};'),
        ('main_window_51', f'QSplitter::handle{{background:{p.border_subtle};}}QSplitter::handle:hover{{background:{p.border_hover};}}'),
        ('main_window_52', f'QSplitter::handle{{background:{p.border_subtle};}}QSplitter::handle:hover{{background:{p.border_hover};}}'),
        ('main_window_53', f'color:{p.text_tertiary};font-size:{Palette().size_meta}px;'),
        ('main_window_54', f'color:{p.accent};font-weight:bold;font-size:{Palette().size_label}px;'),
        ('main_window_55', f'QPushButton{{background:transparent;color:{p.text_secondary};border:none;border-radius:{Palette().radius_control}px;padding:{Palette().space_4}px {Palette().space_8}px;font-size:{Palette().size_label}px;font-weight:500;}}QPushButton:hover{{background:{p.surface_2};color:{p.text_primary};}}QPushButton:disabled{{color:{p.text_disabled};}}'),
        ('main_window_56', f'QToolButton{{background:transparent;border:none;border-radius:{p.radius_control}px;}}QToolButton:hover{{background:{p.surface_2};}}QToolButton::menu-indicator{{image:none;}}'),
        ('main_window_57', f'QPushButton{{background:transparent;color:{p.success};border:{Palette().medida_1}px solid {p.success};border-radius:{Palette().radius_control}px;padding:{Palette().medida_6}px {Palette().medida_14}px;font-size:{Palette().size_label}px;font-weight:600;}}QPushButton:hover{{background:{Palette().accent_soft};}}'),
        ('main_window_58', f'QPushButton{{background:{p.surface_2};color:{p.text_primary};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;padding:{Palette().medida_6}px {Palette().medida_14}px;font-size:{Palette().size_label}px;font-weight:600;}}QPushButton:hover{{background:{p.surface_3};}}'),
        ('main_window_59', f'QPushButton{{background:transparent;color:{p.danger};border:{Palette().medida_1}px solid {p.danger};border-radius:{Palette().radius_control}px;padding:{Palette().medida_6}px {Palette().medida_14}px;font-size:{Palette().size_label}px;font-weight:600;}}QPushButton:hover{{background:{Palette().accent_soft};}}'),
        ('main_window_60', f'QPushButton{{background:{p.bg_root};color:{p.text_disabled};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;padding:{Palette().medida_6}px {Palette().medida_14}px;font-size:{Palette().size_label}px;font-weight:600;}}'),
        ('panel_fases_63', f'color:{p.text_secondary};font-size:{Palette().size_meta}px;background:transparent;border:none;'),
        ('panel_fases_64', f'color:{p.text_secondary};font-size:{Palette().size_label}px;font-weight:500;background:transparent;border:none;'),
        ('panel_fases_65', f'color:{Palette().text_primary};font-size:{Palette().size_display}px;font-weight:600;letter-spacing:{Palette().medida_1}px;background:transparent;border:none;'),
        ('panel_fases_66', f'color:{Palette().text_primary};font-size:{Palette().size_numeric}px;font-weight:300;background:transparent;border:none;'),
        ('panel_fases_68', f'QFrame#tarjetaFase{{background:transparent;border:none;}}'),
        ('panel_fases_69', f'color:{p.text_secondary};font-size:{Palette().size_micro}px;background:transparent;border:none;'),
        ('panel_fases_71', f'QPushButton{{background:transparent;color:{p.text_secondary};border:{Palette().medida_1}px dashed {p.border_default};border-radius:{Palette().radius_control}px;font-size:{Palette().size_meta}px;padding:{Palette().medida_2}px {Palette().space_8}px;}}'),
        ('project_hub_74', f'#ProjectHub{{background:{p.bg_root};}}'),
        ('project_hub_75', 'background:transparent;border:none;'),
        ('project_hub_76', f'color:{p.text_primary};font-size:{Palette().size_body}px;font-weight:700;letter-spacing:{Palette().medida_2}px;background:transparent;border:none;'),
        ('project_hub_77', f'color:{p.text_secondary};font-size:{Palette().size_meta}px;font-weight:500;background:transparent;border:none;'),
        ('project_hub_78', f'QComboBox{{background:transparent;color:{p.text_secondary};border:none;padding:{Palette().space_4}px {Palette().medida_6}px;font-size:{Palette().size_label}px;}}QComboBox:hover{{color:{p.text_primary};}}QComboBox::drop-down{{border:none;width:{Palette().medida_20}px;}}QComboBox QAbstractItemView{{background:{p.surface_2};color:{p.text_bright};border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_control}px;padding:{Palette().space_4}px;selection-background-color:{Palette().text_disabled};}}'),
        ('project_hub_79', f'QLineEdit{{background:transparent;color:{p.text_primary};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_control}px;padding:{Palette().medida_5}px {Palette().medida_10}px {Palette().medida_5}px {Palette().space_8}px;font-size:{Palette().size_body}px;}}QLineEdit:focus{{border:{Palette().medida_1}px solid {p.text_secondary};}}QLineEdit::placeholder{{color:{p.text_secondary};}}'),
        ('project_hub_80', f'QTableWidget{{background:{p.bg_root};alternate-background-color:{p.bg_root};color:{p.text_primary};border:none;gridline-color:transparent;font-size:{Palette().size_label}px;}}QTableWidget::item{{padding:0 16px;border:none;}}QTableWidget::item:focus{{border:none;}}QHeaderView::section{{background:{p.bg_root};color:{p.text_secondary};font-size:{Palette().size_micro}px;font-weight:600;letter-spacing:{Palette().medida_1}px;text-transform:uppercase;padding:8px 16px;border:none;border-bottom:{Palette().medida_1}px solid {p.border_default};}}'),
        ('project_hub_81', f'background:{p.bg_root};border:none;'),
        ('project_hub_82', f'color:{p.text_primary};font-size:{Palette().size_title}px;font-weight:600;background:transparent;border:none;'),
        ('project_hub_83', f'color:{p.text_secondary};font-size:{Palette().size_body}px;background:transparent;border:none;'),
        ('project_hub_84', f'color:{p.text_secondary};font-size:{Palette().size_meta}px;background:transparent;border:none;padding-top:{Palette().space_8}px;'),
        ('project_hub_85', f'QPushButton{{background:transparent;color:{Palette().text_secondary};border:none;border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;font-weight:500;letter-spacing:0.3px;padding:{Palette().space_4}px {Palette().medida_14}px;}}QPushButton:hover{{background:{Palette().surface_2};color:{Palette().text_secondary};}}'),
        ('project_hub_86', f'QMenu{{background:{p.surface_2};color:{p.text_bright};border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_card}px;padding:{Palette().medida_6}px;}}QMenu::item{{padding:{Palette().space_8}px {Palette().space_32}px {Palette().space_8}px {Palette().medida_14}px;border-radius:{Palette().radius_control}px;font-size:{Palette().size_body}px;}}QMenu::item:selected{{background:{Palette().surface_2};}}'),
        ('project_hub_87', f'QPushButton{{background:{Palette().surface_2};color:{p.text_primary};border:none;border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;font-weight:600;padding:{Palette().space_4}px {Palette().medida_14}px;}}'),
        ('project_hub_88', f'QPushButton{{background:transparent;color:{p.text_secondary};border:none;border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;font-weight:500;padding:{Palette().space_4}px {Palette().medida_14}px;}}QPushButton:hover{{color:{p.text_primary};}}'),
        ('session_wizard_89', f'background:{p.bg_root};'),
        ('session_wizard_90', f'background:{p.bg_root};'),
        ('session_wizard_91', f'background:{p.surface_1};border-bottom:{Palette().medida_1}px solid {p.border_default};'),
        ('session_wizard_92', f'QPushButton{{background:transparent;color:{p.text_primary};border:none;padding:{Palette().space_8}px {Palette().space_16}px;font-size:{Palette().size_body}px;font-weight:400;}}QPushButton:hover{{color:{p.accent};}}'),
        ('session_wizard_93', f'color:{p.text_secondary};font-size:{Palette().size_meta}px;font-weight:600;letter-spacing:0.8px;background:transparent;border:none;'),
        ('session_wizard_94', f'background:{p.surface_1};border-top:{Palette().medida_1}px solid {p.border_default};'),
        ('session_wizard_95', f'QPushButton{{background:transparent;color:{p.text_secondary};border:none;padding:{Palette().space_8}px {Palette().space_16}px;font-size:{Palette().size_body}px;font-weight:400;}}QPushButton:hover{{color:{p.text_primary};}}'),
        ('session_wizard_96', f'QPushButton{{background:transparent;color:{p.text_secondary};border:none;padding:{Palette().space_8}px {Palette().space_16}px;font-size:{Palette().size_body}px;font-weight:400;}}QPushButton:hover{{color:{p.text_primary};}}'),
        ('session_wizard_97', f'QPushButton{{background:{p.accent};color:{p.text_on_accent};border:none;border-radius:{Palette().radius_control}px;padding:{Palette().medida_10}px {Palette().space_24}px;font-size:{Palette().size_body}px;font-weight:600;}}QPushButton:hover{{background:{p.accent_hover};}}QPushButton:disabled{{background:{p.border_default};color:{p.text_secondary};}}'),
        ('timeline_overlay_98', f'background:transparent;border:none;color:{Palette().text_tertiary};font-size:{Palette().size_meta}px;'),
        ('video_panel_99', f'color:{p.accent};font-size:{p.size_micro}px;background:transparent;border:none;'),
        ('welcome_screen_100', f'background:{p.bg_root};'),
        ('welcome_screen_101', f'color:{p.text_primary};font-size:{Palette().size_body}px;font-weight:600;letter-spacing:{Palette().medida_1}px;background:transparent;border:none;'),
        ('welcome_screen_102', f'color:{p.text_secondary};font-size:{Palette().size_body}px;font-weight:400;letter-spacing:0.3px;background:transparent;border:none;'),
        ('welcome_screen_103', f'color:{p.text_secondary};font-size:{Palette().size_label}px;font-weight:400;background:transparent;border:none;'),
        ('welcome_screen_104', f'background:{p.border_default};'),
        ('welcome_screen_105', f'QWidget{{background:{p.surface_1};border:{Palette().medida_1}px solid {p.border_default};border-radius:{Palette().radius_dialog}px;}}QWidget:hover{{border:{Palette().medida_1}px solid {p.border_hover};background:{Palette().surface_2};}}'),
        ('welcome_screen_106', f'color:{p.text_primary};font-size:{Palette().size_title}px;font-weight:600;letter-spacing:0.5px;background:transparent;border:none;'),
        ('welcome_screen_107', f'color:{p.text_secondary};font-size:{Palette().size_body}px;font-weight:400;line-height:1.4;background:transparent;border:none;'),
        ('welcome_screen_108', f'QPushButton{{background:transparent;color:{p.text_primary};border:none;text-align:left;padding-left:{Palette().space_12}px;font-size:{Palette().size_body}px;font-weight:400;}}QPushButton:hover{{background:{Palette().surface_2};color:{p.accent};}}'),
        ('welcome_screen_109', f'color:{p.text_secondary};font-size:{Palette().size_meta}px;font-weight:600;letter-spacing:0.8px;background:transparent;border:none;'),
    ]
    salida = []
    for nombre, css in reglas:
        atributo = f'[apariencia="{nombre}"]'
        if '{' not in css:
            salida.append(f'QWidget{atributo} {{{css}}}')
            continue
        for selectores, cuerpo in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
            nuevos = []
            for selector in selectores.split(','):
                selector = selector.strip()
                nuevo = re.sub(r'^([\w]+(?:#[\w]+)?)', lambda m: m[1] + atributo, selector)
                if nuevo == selector:
                    nuevo = 'QWidget' + atributo + selector
                nuevos.append(nuevo)
                nuevos.append('QWidget' + atributo + ' ' + selector)
            salida.append(', '.join(nuevos) + '{' + cuerpo + '}')
    return '\n'.join(salida)
