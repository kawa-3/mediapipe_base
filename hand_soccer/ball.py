import cv2
import mediapipe as mp
import numpy as np
import math

# ============================================================
# MediaPipe セットアップ
# ============================================================
mp_hands = mp.solutions.hands

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

# ランドマーク番号
# 人差し指: 5(付け根), 6(第2関節), 7(第1関節), 8(指先)
# 中指    : 9(付け根), 10(第2関節), 11(第1関節), 12(指先)
FINGER_IDS = {
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 180, 255)},
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 60, 255)},
}

SEGMENT_RADIUS = [14, 12, 10, 9]
TIP_RADIUS = 9

# ============================================================
# ボール物理パラメータ
# ============================================================
BALL_RADIUS   = 40       # ボールの半径（px）
GRAVITY       = 0.5      # 重力加速度（px/frame²）
FRICTION      = 0.985    # 転がり摩擦（速度に毎フレーム掛ける）
BOUNCE        = 0.55     # 床・壁バウンス係数
FINGER_PUSH   = 1.8      # 指が触れたときの押し出し倍率
MIN_SPEED     = 0.3      # これ以下の速度はゼロにする（停止判定）

# ============================================================
# ボール状態
# ============================================================
class Ball:
    def __init__(self, x, y):
        self.x  = float(x)
        self.y  = float(y)
        self.vx = 0.0      # X速度
        self.vy = 0.0      # Y速度
        self.angle = 0.0   # 回転角度（描画用）

    def update(self, W, H):
        """物理演算：重力・摩擦・壁反射を毎フレーム適用"""
        # 重力
        self.vy += GRAVITY

        # 移動
        self.x += self.vx
        self.y += self.vy

        # 回転角度を速度から更新（転がり演出）
        self.angle += self.vx * 0.04

        # 床バウンス
        if self.y + BALL_RADIUS >= H:
            self.y  = H - BALL_RADIUS
            self.vy *= -BOUNCE
            self.vx *= FRICTION
            if abs(self.vy) < MIN_SPEED:
                self.vy = 0.0

        # 天井バウンス
        if self.y - BALL_RADIUS <= 0:
            self.y  = BALL_RADIUS
            self.vy *= -BOUNCE

        # 左壁バウンス
        if self.x - BALL_RADIUS <= 0:
            self.x  = BALL_RADIUS
            self.vx *= -BOUNCE

        # 右壁バウンス
        if self.x + BALL_RADIUS >= W:
            self.x  = W - BALL_RADIUS
            self.vx *= -BOUNCE

        # 空気抵抗（微小）
        self.vx *= 0.998
        self.vy *= 0.998

        # 停止判定
        if abs(self.vx) < MIN_SPEED and self.y + BALL_RADIUS >= H - 1:
            self.vx = 0.0

    def push(self, fx, fy):
        """指との衝突：ボール中心から指先への方向へ押し出す"""
        dx = self.x - fx
        dy = self.y - fy
        dist = math.hypot(dx, dy)
        if dist < 1:
            dist = 1
        # 正規化して押し出し
        self.vx += (dx / dist) * FINGER_PUSH
        self.vy += (dy / dist) * FINGER_PUSH

        # 速度上限
        speed = math.hypot(self.vx, self.vy)
        MAX_SPEED = 25.0
        if speed > MAX_SPEED:
            self.vx = self.vx / speed * MAX_SPEED
            self.vy = self.vy / speed * MAX_SPEED

# ============================================================
# サッカーボール描画
# ============================================================
def draw_soccer_ball(canvas, ball):
    cx = int(ball.x)
    cy = int(ball.y)
    r  = BALL_RADIUS
    angle = ball.angle  # ラジアン

    # ── ベースの白い円
    cv2.circle(canvas, (cx, cy), r, (230, 230, 230), -1)

    # ── サッカーボールの黒い五角形パターン（6枚）
    # 中心の1枚 + 周囲5枚のパターン
    pentagon_centers = []

    # 中心パッチ
    pentagon_centers.append((0.0, 0.0))

    # 周囲5枚（72度ごと）
    patch_dist = r * 0.55
    for i in range(5):
        a = angle + math.radians(i * 72)
        px = math.cos(a) * patch_dist
        py = math.sin(a) * patch_dist
        pentagon_centers.append((px, py))

    # 各パッチを五角形で描画
    patch_r = r * 0.28
    for (px, py) in pentagon_centers:
        verts = []
        for j in range(5):
            pa = angle + math.radians(j * 72 - 18)
            vx = int(cx + px + math.cos(pa) * patch_r)
            vy = int(cy + py + math.sin(pa) * patch_r)
            verts.append([vx, vy])
        pts = np.array(verts, dtype=np.int32)
        cv2.fillPoly(canvas, [pts], (30, 30, 30))

    # ── 外周の円（輪郭）
    cv2.circle(canvas, (cx, cy), r, (180, 180, 180), 2)

    # ── ハイライト（光沢感）
    hl_x = int(cx - r * 0.28)
    hl_y = int(cy - r * 0.28)
    cv2.ellipse(canvas, (hl_x, hl_y), (int(r * 0.22), int(r * 0.13)),
                -30, 0, 360, (255, 255, 255), -1)

    # ── 影（床に近いほど濃く）
    shadow_alpha = min(1.0, (cy + r) / canvas.shape[0])
    shadow_w = int(r * 1.3 * shadow_alpha)
    shadow_h = int(r * 0.25 * shadow_alpha)
    if shadow_w > 0 and shadow_h > 0:
        shadow_y = canvas.shape[0] - 4
        cv2.ellipse(canvas, (cx, shadow_y), (shadow_w, shadow_h),
                    0, 0, 360, (40, 40, 40), -1)


# ============================================================
# 指の描画（既存）
# ============================================================
def draw_capsule_segment(canvas, p1, p2, r1, r2, color):
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length < 1:
        return
    nx = -dy / length
    ny =  dx / length
    pts = np.array([
        [p1[0] + nx * r1, p1[1] + ny * r1],
        [p2[0] + nx * r2, p2[1] + ny * r2],
        [p2[0] - nx * r2, p2[1] - ny * r2],
        [p1[0] - nx * r1, p1[1] - ny * r1],
    ], dtype=np.int32)
    cv2.fillPoly(canvas, [pts], color)
    cv2.ellipse(canvas, p1, (r1, r1), 0, 0, 360, color, -1)
    cv2.ellipse(canvas, p2, (r2, r2), 0, 0, 360, color, -1)


def draw_finger(canvas, points, color):
    outline_color = tuple(min(int(c * 1.4), 255) for c in color)

    for i in range(len(points) - 1):
        r1 = SEGMENT_RADIUS[i]
        r2 = SEGMENT_RADIUS[i + 1]
        draw_capsule_segment(canvas, points[i], points[i + 1], r1, r2, color)

    tip = points[-1]
    cv2.ellipse(canvas, tip, (TIP_RADIUS, TIP_RADIUS), 0, 0, 360, color, -1)

    for i in range(len(points) - 1):
        r1 = SEGMENT_RADIUS[i]
        r2 = SEGMENT_RADIUS[i + 1]
        dx = points[i + 1][0] - points[i][0]
        dy = points[i + 1][1] - points[i][1]
        length = math.hypot(dx, dy)
        if length < 1:
            continue
        nx = -dy / length
        ny =  dx / length
        pts = np.array([
            [points[i][0]     + nx * r1, points[i][1]     + ny * r1],
            [points[i + 1][0] + nx * r2, points[i + 1][1] + ny * r2],
            [points[i + 1][0] - nx * r2, points[i + 1][1] - ny * r2],
            [points[i][0]     - nx * r1, points[i][1]     - ny * r1],
        ], dtype=np.int32)
        cv2.polylines(canvas, [pts], isClosed=True, color=outline_color, thickness=2)
        cv2.ellipse(canvas, points[i],     (r1, r1), 0, 0, 360, outline_color, 2)
        cv2.ellipse(canvas, points[i + 1], (r2, r2), 0, 0, 360, outline_color, 2)

    cv2.ellipse(canvas, tip, (TIP_RADIUS, TIP_RADIUS), 0, 0, 360, outline_color, 2)

    for pt in points[:-1]:
        cv2.circle(canvas, pt, 3, (255, 255, 255), -1)


# ============================================================
# メインループ
# ============================================================
# ボールを画面中央に初期配置
ball = Ball(640, 200)

with mp_hands.Hands(
    model_complexity=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7,
    max_num_hands=2
) as hands:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        # MediaPipe で手を検出
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = hands.process(frame_rgb)
        frame_rgb.flags.writeable = True

        h, w = frame.shape[:2]

        # ── ボールの物理更新
        ball.update(w, h)

        # ── 指先とボールの当たり判定
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                for finger_info in FINGER_IDS.values():
                    ids = finger_info["points"]

                    # 指の全関節点をチェック
                    for idx in ids:
                        lm = hand_landmarks.landmark[idx]
                        fx = int(lm.x * w)
                        fy = int(lm.y * h)
                        dist = math.hypot(ball.x - fx, ball.y - fy)

                        # 指とボールが重なったら押し出す
                        if dist < BALL_RADIUS + SEGMENT_RADIUS[ids.index(idx) if idx in ids else 0]:
                            ball.push(fx, fy)

        # ── 黒背景キャンバスに描画
        canvas = np.zeros((h, w, 3), dtype=np.uint8)

        # 床のライン（薄いグレー）
        cv2.line(canvas, (0, h - 2), (w, h - 2), (50, 50, 50), 2)

        # ボールを描画
        draw_soccer_ball(canvas, ball)

        # 指を描画（ボールの上に重ねる）
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                for finger_info in FINGER_IDS.values():
                    ids   = finger_info["points"]
                    color = finger_info["color"]
                    points = []
                    for idx in ids:
                        lm = hand_landmarks.landmark[idx]
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        points.append((cx, cy))
                    draw_finger(canvas, points, color)

        # 速度インジケーター（デバッグ用）
        speed = math.hypot(ball.vx, ball.vy)
        cv2.putText(canvas, f"speed: {speed:.1f}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 80, 80), 2)

        cv2.imshow("Soccer Ball - Finger Control  [Q: quit]", canvas)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()