import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import time


class VisionTracker:
    def __init__(self, camera_index=0):
        self.cap = cv2.VideoCapture(camera_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        if not self.cap.isOpened():
            raise Exception("Cannot open webcam")

        base_options = python.BaseOptions(model_asset_path='pose_landmarker.task')
        options = vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5)

        self.detector = vision.PoseLandmarker.create_from_options(options)

        self.baseline_y = None
        self.history_y = []
        self.history_size = 5
        self.in_air = False

        self.previous_shoulder_x = None
        self.movement_history = []
        self.run_triggered = False

        # Soft-follow crop center for PiP
        self.focus_cx = 0.5
        self.focus_cy = 0.5
        self.focus_smooth = 0.18

        self.start_time = time.time() * 1000

    def is_running(self):
        return self.cap.isOpened()

    def detect_run_movement(self, landmarks):
        return False

    def _center_crop(self, image, landmarks=None):
        """Crop around pose center so the camera view stays focused mid-body."""
        h, w = image.shape[:2]
        if landmarks is not None and len(landmarks) > 0:
            # Blend nose + shoulders + hips for a stable body center
            idxs = [0, 11, 12, 23, 24]
            xs = [landmarks[i].x for i in idxs if i < len(landmarks)]
            ys = [landmarks[i].y for i in idxs if i < len(landmarks)]
            if xs and ys:
                target_cx = sum(xs) / len(xs)
                target_cy = sum(ys) / len(ys)
                self.focus_cx += (target_cx - self.focus_cx) * self.focus_smooth
                self.focus_cy += (target_cy - self.focus_cy) * self.focus_smooth

        # Zoom slightly so subject fills the center of the feed
        crop_w = int(w * 0.72)
        crop_h = int(h * 0.72)
        cx = int(self.focus_cx * w)
        cy = int(self.focus_cy * h)
        x1 = max(0, min(w - crop_w, cx - crop_w // 2))
        y1 = max(0, min(h - crop_h, cy - crop_h // 2))
        return image[y1:y1 + crop_h, x1:x1 + crop_w]

    def process_frame(self):
        success, image = self.cap.read()
        if not success:
            return False, False, None

        image = cv2.flip(image, 1)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)
        timestamp_ms = int(time.time() * 1000 - self.start_time)
        results = self.detector.detect_for_video(mp_image, timestamp_ms)

        jump_triggered = False
        run_triggered = False
        landmarks = None

        if results.pose_landmarks and len(results.pose_landmarks) > 0:
            landmarks = results.pose_landmarks[0]
            nose = landmarks[0]
            left_shoulder = landmarks[11]
            right_shoulder = landmarks[12]

            current_y = (nose.y + left_shoulder.y + right_shoulder.y) / 3.0

            self.history_y.append(current_y)
            if len(self.history_y) > self.history_size:
                self.history_y.pop(0)

            avg_y = sum(self.history_y) / len(self.history_y)

            if self.baseline_y is None and len(self.history_y) == self.history_size:
                self.baseline_y = avg_y

            if self.baseline_y is not None:
                self.baseline_y = self.baseline_y * 0.95 + avg_y * 0.05

                threshold = 0.05
                if (self.baseline_y - avg_y) > threshold:
                    if not self.in_air:
                        self.in_air = True
                        jump_triggered = True
                elif (self.baseline_y - avg_y) < threshold * 0.5:
                    self.in_air = False

            run_triggered = self.detect_run_movement(landmarks)

            for lm in landmarks:
                x = int(lm.x * image_rgb.shape[1])
                y = int(lm.y * image_rgb.shape[0])
                cv2.circle(image_rgb, (x, y), 2, (255, 183, 178), -1)

        focused = self._center_crop(image_rgb, landmarks)
        return jump_triggered, run_triggered, focused

    def cleanup(self):
        self.cap.release()
