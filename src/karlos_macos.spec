import sys
from pathlib import Path

block_cipher = None

PROJECT_ROOT = Path(SPECPATH)


import sys
sys.path.insert(0, str(PROJECT_ROOT))
from karlos_ediciones.karlos import EDICION

APP_NAME = EDICION.nombre
APP_VERSION = EDICION.version

a = Analysis(
    [str(PROJECT_ROOT / 'arrancar_karlos.py')],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=[
        (str(PROJECT_ROOT / 'karlos_core' / 'resources'), 'karlos_core/resources'),
        (str(PROJECT_ROOT / 'karlos_core' / 'assets'), 'karlos_core/assets'),
    ],
    hiddenimports=[
        'karlos_ediciones',
        'karlos_ediciones.karlos',
        'karlos_libre',
        'karlos_libre.protocolo',
        'karlos_libre.generador',
        'karlos_libre.arbol',
        'karlos_libre.pack',
        'karlos_libre.almacen',
        'karlos_libre.studio',
        'karlos_libre.vistas',
        'karlos_taekwondo',
        'karlos_taekwondo.pack',
        'karlos_taekwondo.textos',
        'karlos_taekwondo.taekwondo_config',
        'karlos_taekwondo.guided_tree',
        'karlos_boxing',
        'karlos_boxing.pack',
        'karlos_boxing.textos',
        'karlos_boxing.boxing_config',
        'karlos_boxing.guided_tree',
        'karlos_kickboxing',
        'karlos_kickboxing.pack',
        'karlos_kickboxing.textos',
        'karlos_kickboxing.kickboxing_config',
        'karlos_kickboxing.guided_tree',
        'karlos_karate',
        'karlos_karate.pack',
        'karlos_salidas',
        'karlos_salidas.salidas',
        'karlos_karate.textos',
        'karlos_karate.karate_config',
        'karlos_karate.guided_tree',
        'karlos_salidas.libro_combate',
        'karlos_salidas.esquema_libro',
        'karlos_salidas.calculos_libro',
        'karlos_salidas.tablas_tiempo',
        'karlos_karate.calculos_salida',
        'karlos_salidas.export_manager',
        'karlos_core',
        'karlos_core.config',
        'karlos_core.controllers',
        'karlos_core.models',
        'karlos_core.utils',
        'karlos_core.views',
        'karlos_core.views.wizard_steps',
        'karlos_core.utils.merge_utils',
        'karlos_core.utils.config_loader',
        'karlos_core.utils.i18n',
        'karlos_core.utils.resource_path',
        'karlos_core.utils._build_info',
        'karlos_core.models.regras',
        'PySide6.QtMultimedia',
        'PySide6.QtMultimediaWidgets',
        'cv2',
        'numpy',
        'openpyxl',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'scipy', 'pandas',
        'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickWidgets',
        'PySide6.QtPdf', 'PySide6.QtDataVisualization',
        'PySide6.QtWebChannel', 'PySide6.QtSql', 'PySide6.QtTest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

_QT_JUNK = (
    'QtQml', 'QtQuick', 'QtPdf', 'QtVirtualKeyboard',
    'QtDataVisualization', 'QtWebChannel', 'Qt3D', 'QtSensors',
    'QtPositioning', 'QtLocation', 'QtBluetooth', 'QtNfc',
    'QtSerialPort', 'QtSql', 'QtTest', 'QtDesigner', 'QtHelp',
    'QtRemoteObjects', 'QtScxml', 'QtStateMachine', 'QtWebSockets',
    'QtHttpServer', 'QtQuick3D', 'QtShaderTools', 'QtGraphs',
    'qtvirtualkeyboardplugin', 'qpdf',
)


def _keep(entry):
    return not any(pat in entry[0] for pat in _QT_JUNK)


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(PROJECT_ROOT / 'karlos_core' / 'assets' / 'karlitos.icns'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=APP_NAME,
)

app = BUNDLE(
    coll,
    name=f'{APP_NAME}.app',
    icon=str(PROJECT_ROOT / 'karlos_core' / 'assets' / 'karlitos.icns'),
    bundle_identifier=EDICION.identificador,
    info_plist={
        'NSPrincipalClass': 'NSApplication',
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '13.0',
        'CFBundleShortVersionString': APP_VERSION,
        'CFBundleVersion': APP_VERSION,
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'NSMicrophoneUsageDescription': f'{APP_NAME} does not use the microphone.',
    },
)
