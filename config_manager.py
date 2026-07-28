from pathlib import Path
import platform
import yaml

APP_NAME = "SubwaySurfersController"

if platform.system() == "Windows":
    CONFIG_DIR = Path.home() / "Documents" / APP_NAME
else:
    CONFIG_DIR = Path.home() / f".{APP_NAME.lower()}"

CONFIG_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_FILE = CONFIG_DIR / "config.yaml"

DEFAULT_CONFIG = {
    "CAM_INDEX": 0, 
    "FRAME_W": 640,
    "FRAME_H": 360,         # kleiner = schneller

    "MODEL_COMPLEXITY": 0,  # 0 = am schnellsten, 2 = am langsamsten/genauer
    "SHOW_SKELETON": False, # Skelett-Overlay (Debugging)
    "SHOW_FPS": True,

    "ENABLE_PHONE_CONTROL": True,   # False = kein ADB
    "DUCK_SWIPE_COOLDOWN_SEC": 0.6, # Mindestabstand zwischen zwei "Ducken"-Swipes

    "CALIBRATION_SECONDS": 3.0,

    # Abstabd der Linie von links
    "POS_LEFT_ENTER": 0.40,     
    "POS_RIGHT_ENTER": 0.60,    
    "POS_HYSTERESIS": 0.04,     # Puffer beim Zurückwechseln in "mitte"

    # Ducken: Verhältnis Schulter Hüfte
    "DUCK_RATIO_THRESHOLD": 0.70,   # unter XX% der normalen Körperhöhe => geduckt
    "DUCK_RATIO_RELEASE": 0.80,     # Verlassen von "geduckt"

    "JUMP_VELOCITY_THRESHOLD": -0.028,  # Einheiten pro Frame (nach oben = negativ)
    "JUMP_HEIGHT_THRESHOLD": 0.035,     # Mindest-Ausschlag über Baseline hinaus
    "JUMP_COOLDOWN_SEC": 0.5,           # Sperrzeit nach erkanntem Sprung

    "T_POSE_Y_MARGIN": 0.08,        # max. Höhenunterschied Handgelenk<->Schulter (waagrecht genug)
    "T_POSE_X_MARGIN": 0.15,        # min. horizontaler Abstand Handgelenk<->Schulter (weit genug raus)
    "T_POSE_HOLD_SEC": 0.5,         # so lange muss Pose gehalten werden
    "START_COOLDOWN_SEC": 1.5,      # zusätzliche Sperrzeit nach ausgelöstem Start

    "SMOOTHING_WINDOW": 5,          # Mittelwert über N Frames


    "DEBUG_LOGGING": False,         # True nur zum Diagnostizieren
    "TAP_CENTER_DELAY_SEC": 0.5,    # Wartezeit zwischen "Popup schließen" und Tap

    "ADB": r"C:\Users\dadim\AppData\Local\Android\Sdk\platform-tools\adb.exe",      # ADB Path: je nach Installation unterschiedlich

    "INPUT_MODE": "keyevent",           # "swipe" oder "keyevent"
    "START_ACTION_MODE": "tap",         # "tap" oder "keyevent" 
}


def load_config():
    # Erstellt Konfiguration beim ersten Start

    if not CONFIG_FILE.exists():
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            yaml.safe_dump(
                DEFAULT_CONFIG,
                f,
                sort_keys=False,
                allow_unicode=True,
            )
        return DEFAULT_CONFIG.copy()

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    # Neue Einstellungen nach Updates automatisch ergänzen
    changed = False
    for key, value in DEFAULT_CONFIG.items():
        if key not in cfg:
            cfg[key] = value
            changed = True

    if changed:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            yaml.safe_dump(
                cfg,
                f,
                sort_keys=False,
                allow_unicode=True,
            )

    return cfg

