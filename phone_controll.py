"""
ADB-Steuerung für Handy
"""

import subprocess
import re
import sys
import os
import threading

from config_manager import load_config

config = load_config()

globals().update(config)


def _clean_env():
    env = os.environ.copy()
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and "PATH" in env:
        env["PATH"] = os.pathsep.join(
            p for p in env["PATH"].split(os.pathsep) if p != meipass
        )
    return env

# Hält adb shell offen & schreibt Befehle direkt in deren stdin
class PersistentAdbShell:
    def __init__(self, adb_path):
        self.proc = subprocess.Popen(
            [adb_path, "shell"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            env=_clean_env(),
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.lock = threading.Lock()

    def send(self, command):
        with self.lock:
            if self.proc.stdin.closed:
                return
            self.proc.stdin.write(command + "\n")
            self.proc.stdin.flush()

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        self.proc.terminate()

class SamsungController:

    def __init__(self):
        self.width = 0
        self.height = 0
        self.shell = None

    def adb(self, *args):
        cmd = [ADB] + list(args)
        print(f"[ADB] Befehl: {' '.join(cmd)}")
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            stdin=subprocess.DEVNULL,
            env=_clean_env(),
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        print(f"[ADB] Exit-Code: {result.returncode}")
        if result.stdout.strip():
            print(f"[ADB] stdout: {result.stdout.strip()}")
        if result.stderr.strip():
            print(f"[ADB] stderr: {result.stderr.strip()}")
        if result.returncode != 0:
            raise RuntimeError(f"ADB-Befehl fehlgeschlagen: {' '.join(cmd)}")

    def adb_output(self, *args):
        return subprocess.check_output(
            [ADB] + list(args), text=True,
            stdin=subprocess.DEVNULL,
            env=_clean_env(),
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    def connect(self):
        devices = self.adb_output("devices")
        print(f"[ADB] 'adb devices' Rohausgabe:\n{devices!r}")

        lines = [l for l in devices.splitlines() if l.strip()]
        # Erste Zeile ist immer "List of devices attached" => überspringen
        device_lines = lines[1:]
        connected = [l for l in device_lines if l.split()[-1] == "device"]

        if not connected:
            raise Exception(f"Kein Android-Gerät gefunden. Gefundene Zeilen: {device_lines}")

        print(f"Gerät verbunden: {connected[0]}")

        # Persistente Shell öffnen - vermeidet Prozessstart-Overhead pro Swipe
        self.shell = PersistentAdbShell(ADB)
        print("[ADB] Persistente Shell-Verbindung geöffnet.")

    def get_resolution(self):
        out = self.adb_output("shell", "wm", "size")
        print(f"[ADB] Rohausgabe 'wm size': {out.strip()!r}")
        m = re.search(r"(\d+)x(\d+)", out)
        if not m:
            raise RuntimeError(f"Konnte Auflösung nicht aus '{out.strip()}' auslesen.")
        self.width = int(m.group(1))
        self.height = int(m.group(2))
        print(f"Auflösung: {self.width} x {self.height}")

    def swipe_relative(self, x1, y1, x2, y2, duration=120):
        x1_abs, y1_abs = int(self.width * x1), int(self.height * y1)
        x2_abs, y2_abs = int(self.width * x2), int(self.height * y2)
        if DEBUG_LOGGING:
            print(f"[ADB] Swipe {x1_abs},{y1_abs} -> {x2_abs},{y2_abs} (Dauer {duration}ms)")
        self.shell.send(f"input swipe {x1_abs} {y1_abs} {x2_abs} {y2_abs} {duration}")

    def swipe_up(self):
        self.swipe_relative(0.5, 0.8, 0.5, 0.2)

    def swipe_down(self):
        self.swipe_relative(0.5, 0.2, 0.5, 0.8)

    def swipe_left(self):
        self.swipe_relative(0.85, 0.5, 0.15, 0.5)

    def swipe_right(self):
        self.swipe_relative(0.15, 0.5, 0.85, 0.5)

    def key_event(self, keycode):
        if DEBUG_LOGGING:
            print(f"[ADB] Keyevent {keycode}")
        self.shell.send(f"input keyevent {keycode}")

    def key_up(self):
        self.key_event("KEYCODE_DPAD_UP")

    def key_down(self):
        self.key_event("KEYCODE_DPAD_DOWN")

    def key_left(self):
        self.key_event("KEYCODE_DPAD_LEFT")

    def key_right(self):
        self.key_event("KEYCODE_DPAD_RIGHT")

    def key_enter(self):
        self.key_event("KEYCODE_ENTER")

    def tap(self, x_percent, y_percent):
        x_abs, y_abs = int(self.width * x_percent), int(self.height * y_percent)
        if DEBUG_LOGGING:
            print(f"[ADB] Tap {x_abs},{y_abs}")
        self.shell.send(f"input tap {x_abs} {y_abs}")

    def tap_center(self):
        self.key_event("KEYCODE_BACK")  # schließt Popups zuverlässiger als ESC
        threading.Timer(TAP_CENTER_DELAY_SEC, lambda: self.tap(0.5, 0.4)).start()


class AsyncPhoneController:

    def __init__(self):
        self.phone = SamsungController()

    def connect(self):
        self.phone.connect()
        self.phone.get_resolution()

    def _safe_call(self, fn):
        try:
            fn()
        except Exception as e:
            print(f"[Phone] Aktion fehlgeschlagen: {e}")

    def swipe_up(self):
        if DEBUG_LOGGING:
            print("-> Handy: HOCH (Sprung)")
        fn = self.phone.key_up if INPUT_MODE == "keyevent" else self.phone.swipe_up
        self._safe_call(fn)

    def swipe_down(self):
        if DEBUG_LOGGING:
            print("-> Handy: RUNTER (Ducken)")
        fn = self.phone.key_down if INPUT_MODE == "keyevent" else self.phone.swipe_down
        self._safe_call(fn)

    def swipe_left(self):
        if DEBUG_LOGGING:
            print("-> Handy: LINKS")
        fn = self.phone.key_left if INPUT_MODE == "keyevent" else self.phone.swipe_left
        self._safe_call(fn)

    def swipe_right(self):
        if DEBUG_LOGGING:
            print("-> Handy: RECHTS")
        fn = self.phone.key_right if INPUT_MODE == "keyevent" else self.phone.swipe_right
        self._safe_call(fn)

    def trigger_start(self):
        if DEBUG_LOGGING:
            print("-> Handy: START/ENTER (Hand hoch)")
        fn = self.phone.key_enter if START_ACTION_MODE == "keyevent" else self.phone.tap_center
        self._safe_call(fn)