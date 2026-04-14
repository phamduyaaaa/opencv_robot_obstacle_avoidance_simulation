# 🚗 Robot Simulation + AI Client (Color-based Obstacle Avoidance)

---

## 1. Tổng quan

Hệ thống gồm **2 phần tách biệt**:

### 🔹 Server (Pygame + Flask)
- Mô phỏng robot + môi trường + camera giả lập  
- Cung cấp API điều khiển robot  
- Stream video realtime  

### 🔹 Client (CustomTkinter + OpenCV)
- Nhận video từ server  
- Xử lý ảnh (color segmentation - HSV)  
- Tự động gửi lệnh điều khiển robot  

---

## 2. Kiến trúc hệ thống

```
[Pygame Simulation]
        ↓ render
[Fake Camera View]
        ↓ stream (/video_feed)
[Client - OpenCV]
        ↓ xử lý ảnh (HSV mask)
[Decision Logic]
        ↓ HTTP request
[Flask API]
        ↓
[Robot Motion]
```

---

## 3. Chức năng chính

### 🔹 Server (`server.py`)
- Mô phỏng robot **differential drive**
- Render môi trường + obstacles
- Camera giả lập:
  - Field of View (FOV)
  - Range
- Stream video qua endpoint:
  ```
  /video_feed
  ```

#### API điều khiển:
```
/forward
/back
/left
/right
/stop
/reset
```

---

### 🔹 Client (`client.py`)
- Hiển thị camera từ server
- Click để chọn màu vật cản (HSV)
- Tạo mask để detect obstacle
- Chia ảnh thành 3 vùng:
  - Left
  - Center
  - Right

#### Điều khiển robot:
- Né vật cản
- Đi thẳng nếu an toàn

#### UI:
- `AUTO ON/OFF`
- `RESET ROBOT`

---

## 4. Cài đặt

### Yêu cầu:
```bash
pip install pygame flask opencv-python numpy pillow customtkinter requests
```

---

## 5. Cách chạy

### Bước 1: chạy server
```bash
python3 server.py
```

### Bước 2: chạy client
```bash
python3 client.py
```

---

## 6. Cách sử dụng

1. Click vào vật cản trên video → chọn màu  
2. Nhấn **AUTO**  
3. Robot sẽ:
   - Detect vật cản
   - Tự động né  

### 👉 Nếu lỗi:
- Nhấn `RESET`
- Chọn lại màu
