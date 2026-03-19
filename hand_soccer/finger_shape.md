# 指の形状描画 ＋ 黒背景化 解説

## 概要

`finger_tracking.py` に加えた2つの改良の解説です。

1. **指の形状描画** — 線ではなくカプセル形状（台形＋楕円）で指らしく色付け
2. **黒背景化** — カメラ映像を非表示にし、描画した指のみを真っ黒な背景に表示

---

## 変更点の全体サマリー

| 項目 | 変更前 | 変更後 |
|------|--------|--------|
| 指の描画方法 | 点（`cv2.circle`）＋線（`cv2.line`） | カプセル形状（台形ポリゴン＋楕円） |
| 背景 | カメラ映像そのまま | 真っ黒（`np.zeros`） |
| 半透明合成 | あり（`cv2.addWeighted`） | なし（不要になった） |
| 追加インポート | なし | `numpy`、`math` |

---

## 指の形状描画

### 考え方：指を「セグメント」に分割する

指は関節と関節の間を **セグメント（区間）** として捉えます。
各セグメントを太さのある筒状（カプセル）で描くことで指らしく見せます。

```
付け根(5) ──[セグメント0]── 第2関節(6) ──[セグメント1]── 第1関節(7) ──[セグメント2]── 指先(8)
  r=14                         r=12                         r=10                          r=9
```

根元は太く、指先に向かって細くなるよう `SEGMENT_RADIUS` で定義しています。

```python
SEGMENT_RADIUS = [14, 12, 10, 9]  # インデックス0=付け根側, 3=指先側
TIP_RADIUS = 9                     # 指先の丸の半径
```

---

### draw_capsule_segment 関数：1セグメントの描画

```python
def draw_capsule_segment(canvas, p1, p2, r1, r2, color):
```

1本のセグメント（p1→p2）を **台形ポリゴン＋楕円** で塗りつぶします。

#### ① 垂直方向のベクトルを計算

```python
dx = p2[0] - p1[0]
dy = p2[1] - p1[1]
length = math.hypot(dx, dy)   # 2点間の距離

# p1→p2 方向に対して垂直な単位ベクトル
nx = -dy / length
ny =  dx / length
```

指の向きに対して「横方向」を求め、太さ分だけ左右にずらした点を計算するために使います。

#### ② 台形の4頂点を作る

```python
pts = np.array([
    [p1[0] + nx * r1, p1[1] + ny * r1],  # p1の左
    [p2[0] + nx * r2, p2[1] + ny * r2],  # p2の左
    [p2[0] - nx * r2, p2[1] - ny * r2],  # p2の右
    [p1[0] - nx * r1, p1[1] - ny * r1],  # p1の右
], dtype=np.int32)

cv2.fillPoly(canvas, [pts], color)
```

図で表すと：

```
p1左 ──────── p2左
 |   （台形）   |
p1右 ──────── p2右
```

r1（p1側）と r2（p2側）の値が違うため、根元が太く指先が細い台形になります。

#### ③ 関節部分を楕円で丸める

台形だけだと角が出てしまうため、両端に楕円を重ねて自然なカプセル形状にします。

```python
cv2.ellipse(canvas, p1, (r1, r1), 0, 0, 360, color, -1)  # p1 側を丸める
cv2.ellipse(canvas, p2, (r2, r2), 0, 0, 360, color, -1)  # p2 側を丸める
```

`cv2.ellipse` の引数：

```python
cv2.ellipse(画像, 中心座標, (横半径, 縦半径), 回転角度, 開始角度, 終了角度, 色, 塗り方)
# -1 = 塗りつぶし
```

---

### draw_finger 関数：1本の指全体の描画

```python
def draw_finger(canvas, points, color):
```

#### 処理の流れ

```
①  各セグメントをカプセルで塗りつぶす（draw_capsule_segment を3回）
②  指先に丸を追加
③  輪郭線を上から重ねる（くっきり見せる）
④  各関節に白いハイライト点を打つ
```

#### ① セグメントの塗りつぶし

```python
for i in range(len(points) - 1):      # 0, 1, 2 の3回ループ
    r1 = SEGMENT_RADIUS[i]
    r2 = SEGMENT_RADIUS[i + 1]
    draw_capsule_segment(canvas, points[i], points[i + 1], r1, r2, color)
```

#### ② 指先の丸

```python
tip = points[-1]  # 最後の点 = 指先
cv2.ellipse(canvas, tip, (TIP_RADIUS, TIP_RADIUS), 0, 0, 360, color, -1)
```

#### ③ 輪郭線

輪郭色は元の色を1.4倍明るくして目立たせます。

```python
outline_color = tuple(min(int(c * 1.4), 255) for c in color)
```

台形ポリゴンと楕円に対して `cv2.polylines` / `cv2.ellipse`（塗りなし）で枠線を描きます。

#### ④ 関節のハイライト

```python
for pt in points[:-1]:   # 指先以外の関節すべて
    cv2.circle(canvas, pt, 3, (255, 255, 255), -1)  # 白い小さな点
```

---

### 描画の見た目

| 要素 | 人差し指 | 中指 |
|------|----------|------|
| カプセル塗り | 青 `(0, 180, 255)` | 紫 `(180, 60, 255)` |
| 輪郭線 | 明るい青 | 明るい紫 |
| 関節ハイライト | 白 | 白 |

---

## 変更点② 黒背景化

### 問題：なぜカメラ映像が映ってしまうのか

変更前は `frame`（カメラ映像）に直接描画していました。
そのため、顔や背景がそのまま写り込んでしまっていました。

```python
# 変更前：frame（カメラ映像）に描画 → 背景も写る
frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
draw_finger(frame, points, color)
cv2.imshow(..., frame)
```

### 解決策：真っ黒なキャンバスを別途作る

カメラ映像（`frame`）は MediaPipe の処理にだけ使い、**表示用には別の黒いキャンバスを用意**します。

```python
# 変更後：黒いキャンバスを作って描画 → 背景は真っ黒
h, w = frame.shape[:2]
canvas = np.zeros((h, w, 3), dtype=np.uint8)  # ← ここがポイント

draw_finger(canvas, points, color)
cv2.imshow(..., canvas)
```

#### np.zeros の意味

```python
np.zeros((h, w, 3), dtype=np.uint8)
#         │  │  │
#         │  │  └── 3チャンネル（B, G, R）
#         │  └───── 横幅（ピクセル数）
#         └──────── 縦幅（ピクセル数）
# dtype=np.uint8 → 各値は 0〜255 の整数
# np.zeros → 全ての値を 0 で埋める = 全ピクセルが (0, 0, 0) = 真っ黒
```

毎フレーム `np.zeros` で新しいキャンバスを作ることで、前のフレームの描画が残らずリセットされます。

### カメラ映像と描画の役割分担

```
カメラ映像（frame）
    │
    ├── cv2.cvtColor → frame_rgb（RGB変換）
    │       │
    │       └── hands.process(frame_rgb)  ← MediaPipe の検出に使う
    │               │
    │               └── ランドマーク座標を取得
    │                       │
    │                       ▼
    │               canvas（真っ黒）に指の形を描画
    │
    └── 表示には使わない（捨てる）

canvas（真っ黒 + 指の描画）
    │
    └── cv2.imshow で表示  ← 指だけが見える
```

### 半透明合成が不要になった理由

変更前は `cv2.addWeighted` でカメラ映像と描画を半透明合成していました。
黒背景に変えることで「カメラ映像と合成する必要」がなくなり、コードがシンプルになりました。

```python
# 変更前：合成が必要だった
cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

# 変更後：canvas に直接描くだけでOK（合成不要）
draw_capsule_segment(canvas, ...)
```

---

## 完成コード全文

```python
import cv2
import mediapipe as mp
import numpy as np
import math

mp_hands = mp.solutions.hands

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

FINGER_IDS = {
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 180, 255)},
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 60, 255)},
}

SEGMENT_RADIUS = [14, 12, 10, 9]
TIP_RADIUS = 9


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

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = hands.process(frame_rgb)
        frame_rgb.flags.writeable = True

        h, w = frame.shape[:2]
        canvas = np.zeros((h, w, 3), dtype=np.uint8)  # 毎フレーム黒でリセット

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

        cv2.imshow("Hand Tracking - Black BG  [Q: quit]", canvas)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

---

## カスタマイズのポイント

### 指を太くしたい

```python
SEGMENT_RADIUS = [20, 17, 14, 12]  # 全体的に大きくする
TIP_RADIUS = 12
```

### 色を変えたい（BGR形式）

```python
FINGER_IDS = {
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 255, 100)},  # 緑
    "middle": {"points": [9, 10, 11, 12],  "color": (0, 100, 255)},  # 赤
}
```

### 背景を完全な黒ではなく暗いグレーにしたい

```python
canvas = np.full((h, w, 3), 20, dtype=np.uint8)  # 全ピクセルを 20（暗いグレー）で埋める
```