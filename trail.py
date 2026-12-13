from collections import deque
import math
import random
import sys
import time
import numpy as np
from pynput import keyboard, mouse
from PySide6.QtCore import QObject, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget


class InputBridge(QObject):
  clicked = Signal()
  quit_app = Signal()


class LongBezierOpticalTrail(QWidget):

  def __init__(self):
    super().__init__()
    self.setWindowFlags(
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.WindowStaysOnTopHint
        | Qt.WindowType.Tool
        | Qt.WindowType.WindowTransparentForInput
    )
    self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    self.setGeometry(QApplication.primaryScreen().virtualGeometry())

    # 存放 (QPoint, timestamp)，最大容量 180 个点，保证长距离高速甩动不断裂
    self.trail_points = deque(maxlen=180)
    self.trail_lifetime = 0.45  # 拖尾存活时间（秒），想要更长可直接改大，如 0.65

    self.particles = []
    self.shockwaves = []
    self.prev_dirty_rect = QRect()

    self.bridge = InputBridge()
    self.bridge.clicked.connect(self.spawn_effects)
    self.bridge.quit_app.connect(self.clean_quit)

    self.mouse_listener = mouse.Listener(
        on_move=self.on_global_move, on_click=self.on_global_click
    )
    self.mouse_listener.start()

    self.kb_listener = keyboard.Listener(on_press=self.on_global_key)
    self.kb_listener.start()

    self.timer = QTimer(self)
    self.timer.timeout.connect(self.update_frame)
    self.timer.start(16)

  def on_global_move(self, x, y):
    pos = QCursor.pos()
    now = time.perf_counter()
    if not self.trail_points or self.trail_points[-1][0] != pos:
      self.trail_points.append((pos, now))

  def on_global_click(self, x, y, button, pressed):
    if pressed:
      self.bridge.clicked.emit()

  def on_global_key(self, key):
    if key == keyboard.Key.esc:
      self.bridge.quit_app.emit()

  def clean_quit(self):
    self.mouse_listener.stop()
    self.kb_listener.stop()
    QApplication.quit()

  def spawn_effects(self):
    global_pos = QCursor.pos()
    local_pos = self.mapFromGlobal(global_pos)
    cx, cy = float(local_pos.x()), float(local_pos.y())

    for _ in range(22):
      self.particles.append([
          cx,
          cy,
          random.uniform(-7.0, 7.0),
          random.uniform(-8.0, 4.0),
          255.0,
          random.uniform(3.0, 5.5),
      ])

    if len(self.shockwaves) >= 2:
      self.shockwaves.pop(0)

    logic_r = 140
    logic_size = logic_r * 2
    screen = QApplication.screenAt(global_pos) or QApplication.primaryScreen()
    screen_geo = screen.geometry()
    grab_x = int(global_pos.x() - screen_geo.x() - logic_r)
    grab_y = int(global_pos.y() - screen_geo.y() - logic_r)

    pixmap = screen.grabWindow(0, grab_x, grab_y, logic_size, logic_size)
    qimg = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)

    phys_w = qimg.width()
    phys_h = qimg.height()
    dpr = phys_w / logic_size
    phys_r = phys_w / 2.0

    ptr = qimg.constBits()
    bg_arr = (
        np.frombuffer(ptr, dtype=np.uint8)
        .reshape((phys_h, phys_w, 4))
        .copy()
    )

    y_idx, x_idx = np.ogrid[:phys_h, :phys_w]
    dx = x_idx - phys_r
    dy = y_idx - phys_r
    dist = np.sqrt(dx * dx + dy * dy).astype(np.float32)
    safe_dist = np.where(dist == 0, 1.0, dist)

    self.shockwaves.append({
        "cx": cx,
        "cy": cy,
        "logic_r": logic_r,
        "phys_w": phys_w,
        "phys_h": phys_h,
        "dpr": dpr,
        "radius": 5.0,
        "alpha": 1.0,
        "bg": bg_arr,
        "canvas": bg_arr.copy(),
        "dist": dist,
        "ux": (dx / safe_dist).astype(np.float32),
        "uy": (dy / safe_dist).astype(np.float32),
    })

  def update_frame(self):
    now = time.perf_counter()
    # 按真实物理时间淘汰过期轨迹点，保证长拖尾丝滑自然消散
    while (
        self.trail_points
        and (now - self.trail_points[0][1]) > self.trail_lifetime
    ):
      self.trail_points.popleft()

    for p in self.particles[:]:
      p[0] += p[2]
      p[1] += p[3]
      p[3] += 0.35
      p[2] *= 0.97
      p[4] -= 8.0
      if p[4] <= 0:
        self.particles.remove(p)

    for sw in self.shockwaves[:]:
      sw["radius"] += 8.5
      sw["alpha"] -= 0.05
      if sw["alpha"] <= 0 or sw["radius"] >= sw["logic_r"]:
        self.shockwaves.remove(sw)

    if not self.trail_points and not self.particles and not self.shockwaves:
      if not self.prev_dirty_rect.isEmpty():
        self.update(self.prev_dirty_rect)
        self.prev_dirty_rect = QRect()
      return

    dirty = QRect()
    for pt, _ in list(self.trail_points):
      lp = self.mapFromGlobal(pt)
      dirty = dirty.united(QRect(lp.x() - 18, lp.y() - 18, 36, 36))
    for p in self.particles:
      dirty = dirty.united(QRect(int(p[0]) - 10, int(p[1]) - 10, 20, 20))
    for sw in self.shockwaves:
      r = int(sw["radius"] + 40)
      dirty = dirty.united(
          QRect(int(sw["cx"]) - r, int(sw["cy"]) - r, r * 2, r * 2)
      )

    update_region = dirty.united(self.prev_dirty_rect).intersected(self.rect())
    self.prev_dirty_rect = dirty
    self.update(update_region)

  def paintEvent(self, event):
    painter = QPainter(self)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 1. 绘制稀疏优化版光学冲击波
    for sw in self.shockwaves:
      r = sw["radius"]
      logic_r = sw["logic_r"]
      dpr = sw["dpr"]
      phys_w = sw["phys_w"]
      phys_h = sw["phys_h"]
      alpha = sw["alpha"]

      phys_wave_r = r * dpr
      phys_band = 30.0 * dpr

      diff = sw["dist"] - phys_wave_r
      ys, xs = np.where(np.abs(diff) < phys_band)

      if len(xs) > 0:
        np.copyto(sw["canvas"], sw["bg"])
        local_diff = diff[ys, xs]
        disp = (16.0 * dpr * alpha) * np.sin((local_diff / phys_band) * math.pi)

        src_x = np.clip(
            np.round(xs + sw["ux"][ys, xs] * disp), 0, phys_w - 1
        ).astype(np.int32)
        src_y = np.clip(
            np.round(ys + sw["uy"][ys, xs] * disp), 0, phys_h - 1
        ).astype(np.int32)

        sw["canvas"][ys, xs] = sw["bg"][src_y, src_x]

      distorted_qimg = QImage(
          sw["canvas"].data,
          phys_w,
          phys_h,
          phys_w * 4,
          QImage.Format.Format_RGBA8888,
      )

      painter.save()
      clip_path = QPainterPath()
      outer_r = min(float(logic_r), r + 30.0)
      clip_path.addEllipse(QPointF(sw["cx"], sw["cy"]), outer_r, outer_r)
      painter.setClipPath(clip_path)

      painter.setOpacity(min(1.0, alpha * 1.4))
      target_rect = QRectF(
          sw["cx"] - logic_r,
          sw["cy"] - logic_r,
          logic_r * 2,
          logic_r * 2,
      )
      painter.drawImage(target_rect, distorted_qimg)

      rim_pen = QPen(QColor(180, 245, 255, int(110 * alpha)), 2.0)
      painter.setPen(rim_pen)
      painter.setBrush(Qt.BrushStyle.NoBrush)
      painter.drawEllipse(QPointF(sw["cx"], sw["cy"]), r, r)
      painter.restore()

    # 2. 基于存活时间比例绘制加长版二次贝塞尔曲线拖尾
    now = time.perf_counter()
    snapshot = list(self.trail_points)
    n = len(snapshot)
    if n >= 3:
      pts = [QPointF(self.mapFromGlobal(pt)) for pt, _ in snapshot]
      for i in range(1, n - 1):
        age = now - snapshot[i][1]
        ratio = max(0.0, 1.0 - (age / self.trail_lifetime))
        if ratio <= 0.01:
          continue

        # 使用平方缓动让尾部收尖更优雅，头部更饱满
        smooth_ratio = ratio**1.2
        color = QColor(0, 225, 255, int(240 * smooth_ratio))
        pen = QPen(color, 9.5 * smooth_ratio)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)

        mid1 = (pts[i - 1] + pts[i]) * 0.5
        mid2 = (pts[i] + pts[i + 1]) * 0.5
        path = QPainterPath(mid1)
        path.quadTo(pts[i], mid2)
        painter.drawPath(path)

    # 3. 绘制点击爆炸发光粒子
    painter.setPen(Qt.PenStyle.NoPen)
    for p in self.particles:
      p_alpha = max(0, int(p[4]))
      painter.setBrush(QColor(120, 245, 255, p_alpha))
      radius = p[5] * (p_alpha / 255.0)
      painter.drawEllipse(QPointF(p[0], p[1]), radius, radius)


if __name__ == "__main__":
  app = QApplication(sys.argv)
  w = LongBezierOpticalTrail()
  w.show()
  sys.exit(app.exec())
