import pygame
import math
import sys
import threading
from flask import Flask, Response
import cv2
import numpy as np

# ================== THIẾT LẬP SERVER (FLASK) ==================
app = Flask(__name__)

# Biến chia sẻ giữa Flask và Pygame
shared_frame = None
frame_lock = threading.Lock()
v_l_cmd = 0
v_r_cmd = 0
BASE_SPEED = 0.5
TURN_GAIN = 10.0

def gen_frames():
    global shared_frame
    while True:
        with frame_lock:
            if shared_frame is None:
                continue
            frame = shared_frame
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/forward')
def forward():
    global v_l_cmd, v_r_cmd
    v_l_cmd = BASE_SPEED
    v_r_cmd = BASE_SPEED
    return "OK"

@app.route('/back')
def back():
    global v_l_cmd, v_r_cmd
    v_l_cmd = -BASE_SPEED
    v_r_cmd = -BASE_SPEED
    return "OK"

@app.route('/left')
def left():
    global v_l_cmd, v_r_cmd
    v_l_cmd = -BASE_SPEED * TURN_GAIN
    v_r_cmd = BASE_SPEED * TURN_GAIN
    return "OK"

@app.route('/right')
def right():
    global v_l_cmd, v_r_cmd
    v_l_cmd = BASE_SPEED * TURN_GAIN
    v_r_cmd = -BASE_SPEED * TURN_GAIN
    return "OK"

@app.route('/stop')
@app.route('/')
def stop():
    global v_l_cmd, v_r_cmd
    v_l_cmd = 0
    v_r_cmd = 0
    return "OK"
    
@app.route('/reset')
def reset():
    reset_robot()
    return "OK"
    
    

def run_server():
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)

# Chạy Flask trong thread riêng
threading.Thread(target=run_server, daemon=True).start()

# ================== MÔ PHỎNG PYGAME ==================
pygame.init()
WIDTH, HEIGHT = 1000, 700
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.HWSURFACE | pygame.DOUBLEBUF)
pygame.display.set_caption("Robot Server - Optimized Stream")
clock = pygame.time.Clock()

# Cấu hình Camera View
CAMERA_VIEW_WIDTH, CAMERA_VIEW_HEIGHT = 220, 160
camera_view_rect = pygame.Rect(WIDTH - 240, 20, CAMERA_VIEW_WIDTH, CAMERA_VIEW_HEIGHT)
# Surface riêng để capture, tránh truy cập trực tiếp vào 'screen'
cam_surface = pygame.Surface((CAMERA_VIEW_WIDTH, CAMERA_VIEW_HEIGHT))

# Màu sắc
BG_TOP, BG_BOTTOM = (235, 245, 255), (210, 225, 245)
OBSTACLE_COLOR = (150, 75, 0)
TRACE_COLOR = (100, 200, 255)

# Robot State
x, y = WIDTH // 2, HEIGHT // 2
theta = -math.pi / 2
L = 80 
trace = []
CAMERA_FOV_ANGLE = math.radians(110) 
CAMERA_MAX_RANGE = 300

obstacles = [
    pygame.Rect(200, 150, 100, 100),
    pygame.Rect(700, 450, 120, 80),
    pygame.Rect(450, 100, 50, 50),
    pygame.Rect(100, 500, 80, 80)
]

def can_see_obstacle(rx, ry, rtheta):
    for obs in obstacles:
        dx = obs.centerx - rx
        dy = obs.centery - ry

        dist = math.sqrt(dx**2 + dy**2)
        if dist > CAMERA_MAX_RANGE:
            continue

        angle = math.atan2(dy, dx) - rtheta
        angle = (angle + math.pi) % (2 * math.pi) - math.pi

        if abs(angle) < CAMERA_FOV_ANGLE / 2:
            return True

    return False

def get_safe_spawn():
    margin = 80

    for _ in range(100):
        rx = np.random.randint(margin, WIDTH - margin)
        ry = np.random.randint(margin, HEIGHT - margin)

        safe = True
        for obs in obstacles:
            if obs.inflate(100, 100).collidepoint(rx, ry):
                safe = False
                break

        if safe:
            return rx, ry

    return WIDTH // 2, HEIGHT // 2


def reset_robot():
    global x, y, theta, v_l_cmd, v_r_cmd, trace

    for _ in range(200):
        rx, ry = get_safe_spawn()

        # hướng về center
        center_x = WIDTH / 2
        center_y = HEIGHT / 2
        rtheta = math.atan2(center_y - ry, center_x - rx)

        # ===== check có nhìn thấy obstacle không =====
        if can_see_obstacle(rx, ry, rtheta):
            x, y, theta = rx, ry, rtheta
            break
    else:
        # fallback nếu fail
        x, y = WIDTH // 2, HEIGHT // 2
        theta = -math.pi / 2

    v_l_cmd = 0
    v_r_cmd = 0
    trace.clear()


def draw_background():
    for i in range(HEIGHT):
        t = i / HEIGHT
        color = [int(BG_TOP[j]*(1-t) + BG_BOTTOM[j]*t) for j in range(3)]
        pygame.draw.line(screen, color, (0, i), (WIDTH, i))
    for obs in obstacles:
        pygame.draw.rect(screen, OBSTACLE_COLOR, obs, border_radius=8)

def create_robot_sprite():
    w, h = 120, 160
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, (240, 240, 240, 160), (10, 20, 100, 130), border_radius=15)
    pygame.draw.rect(surf, (30, 30, 30), (0, 80, 20, 50), border_radius=5) 
    pygame.draw.rect(surf, (30, 30, 30), (100, 80, 20, 50), border_radius=5) 
    pygame.draw.circle(surf, (250, 250, 250), (60, 35), 12)
    pygame.draw.rect(surf, (40, 40, 40), (40, 40, 40, 50), border_radius=5)
    pygame.draw.circle(surf, (255, 100, 0), (60, 55), 8) 
    pygame.draw.rect(surf, (20, 20, 20), (30, 100, 60, 30), border_radius=5)
    return surf

robot_sprite_raw = create_robot_sprite()

# ================== LOOP CHÍNH ==================
running = True
while running:
    # 1. Vẽ môi trường
    draw_background()
    
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False

    # 2. Cập nhật vận tốc (từ Server Flask)
    v_l, v_r = v_l_cmd, v_r_cmd

    # 3. Vật lý
    v = (v_r + v_l) / 2
    omega = (v_r - v_l) / L
    theta += omega * 0.1
    x += v * math.cos(theta)
    y += v * math.sin(theta)

    # Vệt bánh xe
    if abs(v) > 0.1: trace.append((int(x), int(y)))
    if len(trace) > 100: trace.pop(0)
    if len(trace) > 2: pygame.draw.lines(screen, TRACE_COLOR, False, trace, 2)

    # 4. Render Camera View vào cam_surface (không vẽ trực tiếp lên screen trước)
    cam_surface.fill((20, 20, 25))
    for obs in obstacles:
        dx, dy = (obs.centerx - x), (obs.centery - y)
        dist = max(1, math.sqrt(dx**2 + dy**2))
        angle = math.atan2(dy, dx) - theta
        angle = (angle + math.pi) % (2 * math.pi) - math.pi
        if abs(angle) < CAMERA_FOV_ANGLE/2 and dist < CAMERA_MAX_RANGE:
            cam_x = (angle / (CAMERA_FOV_ANGLE/2)) * (CAMERA_VIEW_WIDTH/2) + (CAMERA_VIEW_WIDTH/2)
            cam_y = (1 - dist/CAMERA_MAX_RANGE) * CAMERA_VIEW_HEIGHT
            size = (obs.width * 60) / dist
            pygame.draw.rect(cam_surface, OBSTACLE_COLOR, (cam_x - size/2, cam_y - size/2, size, size), border_radius=4)
    
    # 5. CHỤP FRAME CHO CLIENT
    try:
        # Chuyển Surface sang mảng OpenCV
        view_data = pygame.surfarray.array3d(cam_surface)
        view_data = view_data.transpose([1, 0, 2])
        img_bgr = cv2.cvtColor(view_data, cv2.COLOR_RGB2BGR)
        ret, buffer = cv2.imencode('.jpg', img_bgr)
        if ret:
            with frame_lock:
                shared_frame = buffer.tobytes()
    except:
        pass

    # 6. Hiển thị lên màn hình Server
    # Vẽ FOV mờ
    fov_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    p1 = (x, y)
    p2 = (x + CAMERA_MAX_RANGE * math.cos(theta - CAMERA_FOV_ANGLE/2), y + CAMERA_MAX_RANGE * math.sin(theta - CAMERA_FOV_ANGLE/2))
    p3 = (x + CAMERA_MAX_RANGE * math.cos(theta + CAMERA_FOV_ANGLE/2), y + CAMERA_MAX_RANGE * math.sin(theta + CAMERA_FOV_ANGLE/2))
    pygame.draw.polygon(fov_surf, (255, 255, 0, 60), [p1, p2, p3])
    screen.blit(fov_surf, (0, 0))

    # Vẽ khung camera lên screen
    pygame.draw.rect(screen, (255, 255, 255), camera_view_rect, 2)
    screen.blit(cam_surface, camera_view_rect.topleft)

    # Vẽ Robot
    rotated = pygame.transform.rotate(robot_sprite_raw, -math.degrees(theta) - 90)
    rect = rotated.get_rect(center=(int(x), int(y)))
    screen.blit(rotated, rect)

    # Status text
    font = pygame.font.SysFont("Arial", 18)
    status_txt = font.render(f"FPS: {int(clock.get_fps())}", True, (50, 50, 50))
    screen.blit(status_txt, (20, 20))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
