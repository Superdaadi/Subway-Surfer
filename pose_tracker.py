"""
Body Position & Motion Tracker

Erkennt per Webcam in Echtzeit:
  - Position: LINKS / MITTE / RECHTS
  - DUCKEN
  - SPRUNG

Ablauf:
  1. 3s Kalibrierung
  2. Live-Tracking mit Overlay
  3. 'r' zum Neu-Kalibrieren
"""

import cv2
import mediapipe as mp
import numpy as np
import time
from collections import deque

from phone_controll import AsyncPhoneController
from config_manager import load_config

config = load_config()

globals().update(config)



# MediaPipe Setup

mp_pose = mp.solutions.pose
mp_draw = mp.solutions.drawing_utils

pose = mp_pose.Pose(
    model_complexity=MODEL_COMPLEXITY,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6,
)

LEFT_SHOULDER = mp_pose.PoseLandmark.LEFT_SHOULDER
RIGHT_SHOULDER = mp_pose.PoseLandmark.RIGHT_SHOULDER
LEFT_HIP = mp_pose.PoseLandmark.LEFT_HIP
RIGHT_HIP = mp_pose.PoseLandmark.RIGHT_HIP
LEFT_WRIST = mp_pose.PoseLandmark.LEFT_WRIST
RIGHT_WRIST = mp_pose.PoseLandmark.RIGHT_WRIST
NOSE = mp_pose.PoseLandmark.NOSE


# True, wenn Arme T-Pose machen
def is_t_pose(landmarks, y_margin=0.08, x_margin=0.15):
    ls = landmarks[LEFT_SHOULDER]
    rs = landmarks[RIGHT_SHOULDER]
    lw = landmarks[LEFT_WRIST]
    rw = landmarks[RIGHT_WRIST]

    left_arm_out = abs(lw.y - ls.y) < y_margin and abs(lw.x - ls.x) > x_margin
    right_arm_out = abs(rw.y - rs.y) < y_margin and abs(rw.x - rs.x) > x_margin
    return left_arm_out and right_arm_out



def get_metrics(landmarks):
    ls = landmarks[LEFT_SHOULDER]
    rs = landmarks[RIGHT_SHOULDER]
    lh = landmarks[LEFT_HIP]
    rh = landmarks[RIGHT_HIP]

    hip_x = (lh.x + rh.x) / 2.0
    hip_y = (lh.y + rh.y) / 2.0
    shoulder_y = (ls.y + rs.y) / 2.0

    torso_len = abs(hip_y - shoulder_y)  # Schulter-Hüft-Abstand
    return hip_x, hip_y, torso_len


class Smoother:
    def __init__(self, size):
        self.buf = deque(maxlen=size)

    def update(self, val):
        self.buf.append(val)
        return sum(self.buf) / len(self.buf)


def main():
    phone = None
    if ENABLE_PHONE_CONTROL:
        phone = AsyncPhoneController()
        try:
            phone.connect()
        except Exception as e:
            print(f"Handy-Verbindung fehlgeschlagen ({e}). Fahre ohne Handy-Steuerung fort.")
            phone = None

    cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)

    if not cap.isOpened():
        print(f"Kamera mit Index {CAM_INDEX} konnte nicht geöffnet werden.")
        return

    print(f"Kamera {CAM_INDEX} geöffnet, warte auf erstes Bild...")
    ok_first, _ = cap.read()
    print(f"Erstes Bild gelesen: {ok_first}")
    if not ok_first:
        print("Kein Bild von der Kamera erhalten - falscher Index?")
        return
    actual_w = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    actual_h = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    print(f"Tatsächliche Kamera-Auflösung: {actual_w:.0f} x {actual_h:.0f} (angefordert: {FRAME_W}x{FRAME_H})")

    smoother_x = Smoother(SMOOTHING_WINDOW)
    smoother_torso = Smoother(SMOOTHING_WINDOW)
    smoother_hip_y = Smoother(SMOOTHING_WINDOW)

    baseline_torso = None
    baseline_hip_y = None

    calibrating = True
    calib_start = time.time()
    calib_samples_torso = []
    calib_samples_hipy = []

    current_position = "MITTE"
    is_ducked = False
    last_jump_time = 0.0
    last_duck_swipe_time = 0.0
    prev_hip_y_smooth = None
    jump_flash_until = 0.0
    height_above_baseline = 0.0
    last_start_time = 0.0
    start_flash_until = 0.0
    t_pose_hold_start = None
    t_pose_triggered_this_hold = False

    print("Kalibrierung läuft: bitte aufrecht und mittig hinstellen...")

    fps_smoother = Smoother(30)
    prev_frame_time = time.time()

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        now_frame = time.time()
        fps = fps_smoother.update(1.0 / max(now_frame - prev_frame_time, 1e-6))
        prev_frame_time = now_frame

        frame = cv2.flip(frame, 1)  # Spiegeln = intuitiver
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = pose.process(rgb)

        status_text = "Keine Person erkannt"
        jump_detected = False

        if results.pose_landmarks:
            landmarks = results.pose_landmarks.landmark
            hip_x, hip_y, torso_len = get_metrics(landmarks)

            hip_x_s = smoother_x.update(hip_x)
            torso_s = smoother_torso.update(torso_len)
            hip_y_s = smoother_hip_y.update(hip_y)

            if SHOW_SKELETON:
                mp_draw.draw_landmarks(
                    frame, results.pose_landmarks, mp_pose.POSE_CONNECTIONS
                )

            # T-Pose unabhängig von Kalibrierung nutzbar
            t_pose_now = is_t_pose(landmarks, T_POSE_Y_MARGIN, T_POSE_X_MARGIN)
            now_hand = time.time()
            if t_pose_now:
                if t_pose_hold_start is None:
                    t_pose_hold_start = now_hand
                elif (
                    not t_pose_triggered_this_hold
                    and (now_hand - t_pose_hold_start) > T_POSE_HOLD_SEC
                    and (now_hand - last_start_time) > START_COOLDOWN_SEC
                ):
                    last_start_time = now_hand
                    start_flash_until = now_hand + 0.4
                    t_pose_triggered_this_hold = True
                    if phone:
                        phone.trigger_start()
            else:
                t_pose_hold_start = None
                t_pose_triggered_this_hold = False

            # Kalibrierungsphase
            if calibrating:
                calib_samples_torso.append(torso_s)
                calib_samples_hipy.append(hip_y_s)
                remaining = CALIBRATION_SECONDS - (time.time() - calib_start)
                status_text = f"Kalibriere... {max(0, remaining):.1f}s"
                if remaining <= 0:
                    baseline_torso = float(np.mean(calib_samples_torso))
                    baseline_hip_y = float(np.mean(calib_samples_hipy))
                    calibrating = False
                    prev_hip_y_smooth = hip_y_s
                    print(f"Kalibrierung fertig. Baseline Torso={baseline_torso:.3f}, HipY={baseline_hip_y:.3f}")
            else:
                # Position (links/mitte/rechts)
                previous_position = current_position
                if current_position == "MITTE":
                    if hip_x_s < POS_LEFT_ENTER:
                        current_position = "LINKS"
                    elif hip_x_s > POS_RIGHT_ENTER:
                        current_position = "RECHTS"
                elif current_position == "LINKS":
                    if hip_x_s > POS_LEFT_ENTER + POS_HYSTERESIS:
                        current_position = "MITTE"
                elif current_position == "RECHTS":
                    if hip_x_s < POS_RIGHT_ENTER - POS_HYSTERESIS:
                        current_position = "MITTE"

                # Handy-Swipe bei Spurwechsel
                if phone and current_position != previous_position:
                    if previous_position == "MITTE" and current_position == "LINKS":
                        phone.swipe_left()
                    elif previous_position == "MITTE" and current_position == "RECHTS":
                        phone.swipe_right()
                    elif previous_position == "LINKS" and current_position == "MITTE":
                        phone.swipe_right()
                    elif previous_position == "RECHTS" and current_position == "MITTE":
                        phone.swipe_left()

                # Ducken (via Torso-Verhältnis)
                ratio = torso_s / baseline_torso if baseline_torso else 1.0
                was_ducked = is_ducked
                if not is_ducked and ratio < DUCK_RATIO_THRESHOLD:
                    is_ducked = True
                elif is_ducked and ratio > DUCK_RATIO_RELEASE:
                    is_ducked = False

                # Handy-Swipe ducken
                if phone and is_ducked and not was_ducked:
                    now_duck = time.time()
                    if now_duck - last_duck_swipe_time > DUCK_SWIPE_COOLDOWN_SEC:
                        phone.swipe_down()
                        last_duck_swipe_time = now_duck

                # Sprung: v nach oben + Mindesthöhe über Baseline
                velocity = hip_y_s - prev_hip_y_smooth if prev_hip_y_smooth is not None else 0.0
                height_above_baseline = baseline_hip_y - hip_y_s  # positiv, wenn höher als Baseline
                now = time.time()
                if (
                    velocity < JUMP_VELOCITY_THRESHOLD
                    and height_above_baseline > JUMP_HEIGHT_THRESHOLD
                    and (now - last_jump_time) > JUMP_COOLDOWN_SEC
                    and not is_ducked
                ):
                    jump_detected = True
                    last_jump_time = now
                    jump_flash_until = now + 0.4
                    if phone:
                        phone.swipe_up()

                prev_hip_y_smooth = hip_y_s

                status_text = f"Position: {current_position}"
                if is_ducked:
                    status_text += " | DUCKEN"
                if time.time() < jump_flash_until:
                    status_text += " | SPRUNG!"
            if time.time() < start_flash_until:
                status_text += " | START!"

        # Overlay
        overlay_color = (0, 255, 0)
        if not calibrating and results.pose_landmarks:
            if is_ducked:
                overlay_color = (0, 165, 255)
            if time.time() < jump_flash_until:
                overlay_color = (0, 0, 255)

        cv2.rectangle(frame, (0, 0), (frame.shape[1], 50), (30, 30, 30), -1)
        cv2.putText(frame, status_text, (10, 33), cv2.FONT_HERSHEY_SIMPLEX,
                    0.9, overlay_color, 2)

        if SHOW_FPS:
            cv2.putText(frame, f"{fps:.1f} FPS", (frame.shape[1] - 120, 33),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        # Debug-Overlay: zeigt rohe Messwerte zum Justieren der Schwellwerte
        if not calibrating and results.pose_landmarks and baseline_torso:
            debug_line = (
                f"ratio={torso_s / baseline_torso:.3f} "
                f"(Schwelle duck<{DUCK_RATIO_THRESHOLD} release>{DUCK_RATIO_RELEASE})  "
                f"hipY_diff={height_above_baseline:.3f} (Schwelle {JUMP_HEIGHT_THRESHOLD})"
            )
            cv2.putText(frame, debug_line, (10, frame.shape[0] - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        # Zonenlinien für Positions-Debugging
        h, w = frame.shape[:2]
        cv2.line(frame, (int(POS_LEFT_ENTER * w), 50), (int(POS_LEFT_ENTER * w), h), (100, 100, 100), 1)
        cv2.line(frame, (int(POS_RIGHT_ENTER * w), 50), (int(POS_RIGHT_ENTER * w), h), (100, 100, 100), 1)

        cv2.imshow("Pose Tracker", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == 27:  # ESC
            break
        elif key == ord('r'):
            calibrating = True
            calib_start = time.time()
            calib_samples_torso = []
            calib_samples_hipy = []
            print("Neu-Kalibrierung gestartet...")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()