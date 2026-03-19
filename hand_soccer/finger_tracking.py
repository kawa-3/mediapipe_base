import cv2
import mediapipe as mp

# MediaPipe の初期化
mp_hands = mp.solutions.hands

# カメラ起動
cap = cv2.VideoCapture(0)

# カメラ解像度を上げる（精度向上）
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

# ランドマーク番号
# 人差し指: 5(付け根), 6(第2関節), 7(第1関節), 8(指先)
# 中指    : 9(付け根), 10(第2関節), 11(第1関節), 12(指先)
FINGER_IDS = {
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 128, 255),  "tip_color": (0, 255, 0)},   # 青 / 緑
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 0, 255),  "tip_color": (255, 80, 0)},  # 紫 / オレンジ
}

with mp_hands.Hands(
    model_complexity=1,           # 1: 高精度モデル（0より重いが精度UP）
    min_detection_confidence=0.7, # 0.5 → 0.7 に引き上げ（誤検出を減らす）
    min_tracking_confidence=0.7,  # 0.5 → 0.7 に引き上げ（ちらつき抑制）
    max_num_hands=2
) as hands:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        # BGR -> RGB に変換（MediaPipe は RGB を使用）
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # 書き込み禁止にしてパフォーマンス向上
        frame_rgb.flags.writeable = False
        results = hands.process(frame_rgb)
        frame_rgb.flags.writeable = True

        # RGB -> BGR に戻す
        frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        # 人差し指・中指を描画
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                h, w, _ = frame.shape

                for finger_name, finger_info in FINGER_IDS.items():
                    ids       = finger_info["points"]
                    color     = finger_info["color"]
                    tip_color = finger_info["tip_color"]

                    # 各関節の座標を取得
                    points = []
                    for idx in ids:
                        lm = hand_landmarks.landmark[idx]
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        points.append((cx, cy))

                    # 接続線（付け根 → 指先）
                    for i in range(len(points) - 1):
                        cv2.line(frame, points[i], points[i + 1], color, 3)

                    # 各ランドマーク点
                    for i, (cx, cy) in enumerate(points):
                        if i == len(points) - 1:
                            # 指先: 大きく・色を変えて強調
                            cv2.circle(frame, (cx, cy), 13, tip_color, -1)
                            cv2.circle(frame, (cx, cy), 13, (255, 255, 255), 2)
                        else:
                            # 関節: 小さめ
                            cv2.circle(frame, (cx, cy), 7, color, -1)
                            cv2.circle(frame, (cx, cy), 7, (255, 255, 255), 2)

        # ウィンドウに表示
        cv2.imshow("Hand Tracking - Index & Middle Finger  [Q: quit]", frame)

        # 'q' キーで終了
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()