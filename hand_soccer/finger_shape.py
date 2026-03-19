import cv2
import mediapipe as mp
import numpy as np
import math

# MediaPipe の初期化
mp_hands = mp.solutions.hands

# カメラ起動
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

# ランドマーク番号
# 人差し指: 5(付け根), 6(第2関節), 7(第1関節), 8(指先)
# 中指    : 9(付け根), 10(第2関節), 11(第1関節), 12(指先)
FINGER_IDS = {
    "thumb":  {"points": [1, 2, 3, 4],    "color": (0, 200, 200),  "tip_color": (0, 255, 255)},  # 追加例
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 128, 255),  "tip_color": (0, 255, 0)},
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 0, 255),  "tip_color": (255, 80, 0)},
    "ring":   {"points": [13, 14, 15, 16], "color": (0, 180, 100),  "tip_color": (0, 255, 150)},  # 追加例
    "pinky":  {"points": [17, 18, 19, 20], "color": (200, 100, 0),  "tip_color": (255, 200, 0)},  # 追加例
}

# 指の太さ（各セグメントの半幅 px）
SEGMENT_RADIUS = [14, 12, 10, 9]  # 付け根側ほど太く、指先に向かって細く
TIP_RADIUS = 9                     # 指先の丸


def draw_capsule_segment(canvas, p1, p2, r1, r2, color):
    """
    p1→p2 の間をカプセル形状（台形ポリゴン）で塗りつぶす。
    r1: p1側の半幅, r2: p2側の半幅
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length < 1:
        return

    # 垂直方向の単位ベクトル
    nx = -dy / length
    ny =  dx / length

    # 台形の4頂点
    pts = np.array([
        [p1[0] + nx * r1, p1[1] + ny * r1],
        [p2[0] + nx * r2, p2[1] + ny * r2],
        [p2[0] - nx * r2, p2[1] - ny * r2],
        [p1[0] - nx * r1, p1[1] - ny * r1],
    ], dtype=np.int32)

    cv2.fillPoly(canvas, [pts], color)

    # 関節部分を丸くするため両端に楕円を追加
    cv2.ellipse(canvas, p1, (r1, r1), 0, 0, 360, color, -1)
    cv2.ellipse(canvas, p2, (r2, r2), 0, 0, 360, color, -1)


def draw_finger(canvas, points, color):
    """
    指の形状を黒背景キャンバスに描画する。
    points: [付け根, 第2関節, 第1関節, 指先] の座標リスト
    """
    outline_color = tuple(min(int(c * 1.4), 255) for c in color)  # 少し明るい輪郭色

    # ── セグメントごとにカプセル塗りつぶし
    for i in range(len(points) - 1):
        r1 = SEGMENT_RADIUS[i]
        r2 = SEGMENT_RADIUS[i + 1]
        draw_capsule_segment(canvas, points[i], points[i + 1], r1, r2, color)

    # ── 指先に丸を追加
    tip = points[-1]
    cv2.ellipse(canvas, tip, (TIP_RADIUS, TIP_RADIUS), 0, 0, 360, color, -1)

    # ── 輪郭線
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

    # ── 指先の丸（輪郭）
    cv2.ellipse(canvas, tip, (TIP_RADIUS, TIP_RADIUS), 0, 0, 360, outline_color, 2)

    # ── 関節に白いハイライト点
    for pt in points[:-1]:
        cv2.circle(canvas, pt, 3, (255, 255, 255), -1)


# ============================================================
# メインループ
# ============================================================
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

        # MediaPipe 処理はカメラ映像を使う
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = hands.process(frame_rgb)
        frame_rgb.flags.writeable = True

        # 表示用キャンバスは真っ黒で毎フレーム作成
        h, w = frame.shape[:2]
        canvas = np.zeros((h, w, 3), dtype=np.uint8)

        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:

                for finger_info in FINGER_IDS.values():
                    ids   = finger_info["points"]
                    color = finger_info["color"]

                    # 座標取得
                    points = []
                    for idx in ids:
                        lm = hand_landmarks.landmark[idx]
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        points.append((cx, cy))

                    # 黒背景キャンバスに指を描画
                    draw_finger(canvas, points, color)

        cv2.imshow("Hand Tracking - Black BG  [Q: quit]", canvas)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()