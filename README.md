# Subway Surfers Body Motion Controller

Steuere Subway Surfers (oder ähnliche Endless-Runner-Spiele) auf deinem Android-Handy per Körperbewegung vor der Webcam — kein Touchscreen nötig.

Das Programm erkennt via [MediaPipe Pose](https://developers.google.com/mediapipe) in Echtzeit:

- **Position**: LINKS / MITTE / RECHTS (Spurwechsel)
- **DUCKEN** (Hocke)
- **SPRUNG**
- **START**: Arme in T-Pose halten, um z. B. das Spiel zu starten oder ein Popup zu bestätigen

Die erkannten Bewegungen werden per ADB als Swipe-Gesten oder Keyevents an ein verbundenes Android-Gerät gesendet.

## Funktionsweise

1. Webcam-Bild wird von MediaPipe Pose ausgewertet (Schultern, Hüfte, Handgelenke).
2. Nach einer kurzen Kalibrierungsphase (Baseline für aufrechte Haltung) werden Abweichungen erkannt:
   - Seitliche Verschiebung der Hüfte → Spurwechsel
   - Stauchung des Oberkörpers (Schulter-Hüft-Abstand) → Ducken
   - Schnelle Aufwärtsbewegung der Hüfte → Sprung
   - T-Pose (Arme ausgestreckt) über X Sekunden gehalten → Start-Aktion
3. Jede erkannte Aktion wird als `adb shell input swipe/tap/keyevent` an das Handy geschickt.

## Voraussetzungen

### Software

- **Python 3.10+**
- **Android SDK Platform-Tools (ADB)** — wird benötigt, um Befehle an das Handy zu senden
- Eine Webcam
- Ein Android-Gerät mit **USB-Debugging aktiviert**

### ADB installieren & einrichten

ADB (Android Debug Bridge) ist zwingend erforderlich, außer du deaktivierst die Handysteuerung komplett (`ENABLE_PHONE_CONTROL: false` in der Konfiguration, dann läuft nur das reine Pose-Tracking ohne Handy-Anbindung).

1. **Platform-Tools herunterladen**: [https://developer.android.com/tools/releases/platform-tools](https://developer.android.com/tools/releases/platform-tools) und entpacken (z. B. nach `C:\Android\platform-tools`).
2. **USB-Debugging am Handy aktivieren**:
   - Einstellungen → Über das Telefon → 7× auf "Build-Nummer" tippen (aktiviert Entwickleroptionen)
   - Einstellungen → Entwickleroptionen → USB-Debugging aktivieren
3. **Handy per USB-Kabel** mit dem PC verbinden. Auf dem Handy erscheint eine Sicherheitsabfrage ("USB-Debugging zulassen?") → bestätigen und ggf. "Immer für diesen Computer zulassen" ankreuzen.
4. **Verbindung testen**:
   ```bash
   adb devices
   ```
   Das Gerät sollte mit Status `device` aufgelistet werden. Falls `unauthorized` erscheint, die Sicherheitsabfrage am Handy erneut bestätigen.
5. **ADB-Pfad in der Konfiguration eintragen** (siehe unten, Feld `ADB`).

> **Hinweis:** In vielen Spielen blockiert Android aus Sicherheitsgründen synthetische Touch-Events (`input swipe`/`input tap`) während des Spiels, wenn USB-Debugging über Google Play Protect als "unsicher" eingestuft wird, oder das Gerät reagiert nur auf echte Touch-Hardware-Events. Falls Swipes nicht ankommen, `INPUT_MODE: "keyevent"` (D-Pad-Steuerung) probieren — das funktioniert in vielen Spielen zuverlässiger, setzt aber voraus, dass die App Tastatur-/D-Pad-Eingaben unterstützt.

## Installation

### 1. Repository klonen

```bash
git clone https://github.com/Superdaadi/Subway-Surfer.git
cd <repo-ordner>
```

### 2. Virtuelle Umgebung (venv) erstellen und aktivieren

**Windows (PowerShell):**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**Windows (cmd):**
```cmd
python -m venv venv
venv\Scripts\activate.bat
```

**Linux/macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

Nach dem Aktivieren sollte der Prompt mit `(venv)` beginnen.

### 3. Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

Falls noch keine `requirements.txt` vorhanden ist, genügt:

```bash
pip install opencv-python mediapipe numpy pyyaml
```

### 4. Konfiguration anpassen

Beim ersten Start wird automatisch eine `config.yaml` erzeugt unter:

- **Windows**: `Dokumente\SubwaySurfersController\config.yaml`
- **Linux/macOS**: `~/.subwaysurferscontroller/config.yaml`

Wichtige Einstellungen, die meist angepasst werden müssen:

| Einstellung | Bedeutung |
|---|---|
| `ADB` | Vollständiger Pfad zur `adb.exe` (bzw. `adb` unter Linux/macOS) |
| `CAM_INDEX` | Index der zu verwendenden Webcam (0 = meist die Standardkamera) |
| `ENABLE_PHONE_CONTROL` | `false` = nur Pose-Tracking ohne Handy-Steuerung (zum Testen ohne ADB) |
| `INPUT_MODE` | `"swipe"` oder `"keyevent"` — je nachdem, was die Ziel-App unterstützt |
| `START_ACTION_MODE` | `"tap"` oder `"keyevent"` für die T-Pose-Start-Aktion |

Alle weiteren Schwellwerte (Ducken, Sprung, Positionszonen etc.) lassen sich dort ebenfalls feintunen.

### 5. Programm starten

Handy per USB anschließen (USB-Debugging bestätigen), dann:

```bash
python body_tracker.py
```

## Bedienung

| Aktion | Steuerung |
|---|---|
| Neu kalibrieren | Taste `r` |
| Beenden | Taste `ESC` |
| Spurwechsel | Nach links/rechts zur Seite bewegen |
| Ducken | In die Hocke gehen |
| Springen | Schnell nach oben hüpfen |
| Start/Bestätigen | Arme kurz in T-Pose halten (~0,5 s) |

Während der ersten 3 Sekunden (Kalibrierung) bitte aufrecht und mittig vor der Kamera stehen.

## Troubleshooting

- **"Kein Android-Gerät gefunden"**: `adb devices` prüfen, USB-Debugging-Bestätigung am Handy nicht übersehen, ggf. anderes USB-Kabel/Port probieren.
- **Kamera öffnet nicht**: `CAM_INDEX` in der Konfiguration durchprobieren (0, 1, 2, ...).
- **Swipes kommen im Spiel nicht an**: `INPUT_MODE` auf `"keyevent"` umstellen.
- **Erkennung reagiert zu träge/zu empfindlich**: `SMOOTHING_WINDOW`, `DUCK_RATIO_THRESHOLD`, `JUMP_VELOCITY_THRESHOLD` etc. in der Konfiguration anpassen. Mit `SHOW_SKELETON: true` und `DEBUG_LOGGING: true` lassen sich die Rohwerte zur Justierung einblenden.

## Lizenz

Dieses Projekt dient zu Lern-/Demonstrationszwecken. Die Nutzung erfolgt auf eigene Verantwortung.
