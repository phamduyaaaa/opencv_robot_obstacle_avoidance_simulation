import customtkinter as ctk
import cv2
import numpy as np
import requests
import threading
import time
from PIL import Image

SERVER_URL = "http://127.0.0.1:5000"

class AutonomousClient(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AI Robot Controller - Stable Version")
        self.geometry("1000x750")

        # ===== STATE =====
        self.auto_mode = False
        self.running = True

        self.current_frame = None
        self.latest_ctk_img = None

        self.last_cmd_sent = ""
        self.last_time = time.time()

        self.lower_color = None
        self.upper_color = None
        self.is_calibrated = False

        self.setup_ui()

        threading.Thread(target=self.fetch_camera, daemon=True).start()
        threading.Thread(target=self.process_ai, daemon=True).start()

        self.update_video_ui()

    # ================= UI =================
    def setup_ui(self):
        self.grid_columnconfigure(0, weight=1)

        self.label = ctk.CTkLabel(self, text="CLICK vào vật cản để chọn màu", font=("Arial", 14, "bold"))
        self.label.grid(row=0, column=0, pady=10)

        self.video_label = ctk.CTkLabel(self, text="Loading...")
        self.video_label.grid(row=1, column=0, padx=20, pady=10)
        self.video_label.bind("<Button-1>", self.get_color_from_click)

        self.btn_auto = ctk.CTkButton(self, text="BẬT AUTO", command=self.toggle_auto, state="disabled")
        self.btn_auto.grid(row=2, column=0, pady=10)

        self.btn_reset = ctk.CTkButton(self, text="RESET ROBOT", command=self.reset_all, fg_color="#e67e22")
        self.btn_reset.grid(row=3, column=0, pady=10)

        self.status = ctk.CTkLabel(self, text="Chưa chọn màu")
        self.status.grid(row=4, column=0)

    def update_video_ui(self):
        if self.latest_ctk_img is not None:
            self.video_label.configure(image=self.latest_ctk_img, text="")
        self.after(30, self.update_video_ui)

    # ================= RESET =================
    def reset_all(self):
        try:
            requests.get(f"{SERVER_URL}/reset", timeout=0.3)
        except:
            pass

        self.auto_mode = False
        self.is_calibrated = False
        self.last_cmd_sent = ""

        self.btn_auto.configure(text="BẬT AUTO", fg_color="#3b8ed0", state="disabled")
        self.status.configure(text="Đã reset", text_color="#f1c40f")

    # ================= COLOR PICK =================
    def get_color_from_click(self, event):
        if self.current_frame is None:
            return

        h_img, w_img = self.current_frame.shape[:2]

        label_w = self.video_label.winfo_width()
        label_h = self.video_label.winfo_height()

        x = int(event.x * (w_img / label_w))
        y = int(event.y * (h_img / label_h))

        x = np.clip(x, 0, w_img - 1)
        y = np.clip(y, 0, h_img - 1)

        hsv = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2HSV)
        region = hsv[max(0, y - 2):y + 3, max(0, x - 2):x + 3]
        avg = np.mean(region.reshape(-1, 3), axis=0)

        h, s, v = map(int, avg)

        # Giảm tolerance để tránh nhiễu
        tol_h, tol_s, tol_v = 10, 50, 50

        self.lower_color = np.array([max(0, h - tol_h), max(0, s - tol_s), max(0, v - tol_v)], dtype=np.uint8)
        self.upper_color = np.array([min(179, h + tol_h), min(255, s + tol_s), min(255, v + tol_v)], dtype=np.uint8)

        self.is_calibrated = True
        self.btn_auto.configure(state="normal")
        self.status.configure(text=f"HSV: {h},{s},{v}", text_color="#2ecc71")

    # ================= CONTROL =================
    def toggle_auto(self):
        self.auto_mode = not self.auto_mode

        if self.auto_mode:
            self.btn_auto.configure(text="AUTO ON", fg_color="#2ecc71")
        else:
            self.btn_auto.configure(text="BẬT AUTO", fg_color="#3b8ed0")
            self.send_command("stop")

    def send_command(self, cmd):
        now = time.time()
        if cmd == self.last_cmd_sent and (now - self.last_time < 0.3):
            return

        self.last_cmd_sent = cmd
        self.last_time = now

        def send():
            try:
                requests.get(f"{SERVER_URL}/{cmd}", timeout=0.2)
            except:
                pass

        threading.Thread(target=send, daemon=True).start()

    # ================= CAMERA =================
    def fetch_camera(self):
        cap = cv2.VideoCapture(f"{SERVER_URL}/video_feed")
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        while self.running:
            ret, frame = cap.read()
            if ret:
                self.current_frame = frame
            else:
                time.sleep(0.5)
                cap.open(f"{SERVER_URL}/video_feed")

        cap.release()

    # ================= AI =================
    def process_ai(self):
        while self.running:
            if self.current_frame is None:
                time.sleep(0.1)
                continue

            frame = self.current_frame.copy()

            if self.is_calibrated:
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                mask = cv2.inRange(hsv, self.lower_color, self.upper_color)

                # ===== LỌC NHIỄU MẠNH =====
                kernel = np.ones((5, 5), np.uint8)
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
                mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

                h, w = mask.shape

                # chỉ lấy vùng gần robot
                roi = mask[int(h * 0.6):, :]

                w3 = w // 3
                left = cv2.countNonZero(roi[:, :w3])
                center = cv2.countNonZero(roi[:, w3:2*w3])
                right = cv2.countNonZero(roi[:, 2*w3:])

                total = left + center + right + 1

                l_ratio = left / total
                c_ratio = center / total
                r_ratio = right / total

                # ===== LOẠI NHIỄU =====
                MIN_RATIO = 0.05
                if l_ratio < MIN_RATIO: l_ratio = 0
                if c_ratio < MIN_RATIO: c_ratio = 0
                if r_ratio < MIN_RATIO: r_ratio = 0

                print(f"C:{c_ratio:.2f} L:{l_ratio:.2f} R:{r_ratio:.2f}")

                # ===== LOGIC THÔNG MINH =====
                if self.auto_mode:
                    if c_ratio > 0.2 or l_ratio > 0.1 or r_ratio > 0.1:
                        self.send_command("left")
                    elif l_ratio < r_ratio:
                        self.send_command("right")
                    else:
                        self.send_command("forward")

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb)

            self.latest_ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(600, 450))

            time.sleep(0.03)

    # ================= CLOSE =================
    def on_close(self):
        self.running = False
        cv2.destroyAllWindows()
        self.destroy()


if __name__ == "__main__":
    app = AutonomousClient()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()