# 人差し指・中指のみ検知 ＋ 精度強化 解説

## 概要

元の `hand_tracking.py`（全指トラッキング）から以下の2点を改良したファイルです。

1. **人差し指・中指のみ**を描画する
2. **検知精度を強化**する

---

## 変更点の全体サマリー

| 項目 | 変更前 | 変更後 |
|------|--------|--------|
| 描画する指 | 全指（21点） | 人差し指・中指のみ（各4点） |
| `model_complexity` | `0` | `1` |
| `min_detection_confidence` | `0.5` | `0.7` |
| `min_tracking_confidence` | `0.5` | `0.7` |
| カメラ解像度 | デフォルト（通常640×480） | `1280×720` |
| 描画方法 | `mp_drawing.draw_landmarks()` | 手動で `cv2.circle` / `cv2.line` |

---

## 変更点① 人差し指・中指のみ描画

### MediaPipe のランドマーク番号とは

MediaPipe のハンドトラッキングは、手全体の **21点** を検出します。
各点には 0〜20 の番号（インデックス）が割り振られています。

```
          8   12  16  20
          |   |   |   |
          7   11  15  19
          |   |   |   |
          6   10  14  18
          |   |   |   |
     4    5    9  13  17
     |    |         |
     3    |         |
     |    |         |
     2    0 --------+
     |    |
     1    |（手首）
```

今回使うのは以下の8点だけです。

| 指 | 付け根 | 第2関節 | 第1関節 | 指先 |
|----|--------|---------|---------|------|
| 人差し指 | 5 | 6 | 7 | 8 |
| 中指 | 9 | 10 | 11 | 12 |

### コードの変更：FINGER_IDS 辞書

元のコードは `mp_drawing.draw_landmarks()` で全21点を一括描画していました。
今回は必要な点だけを手動で描画するため、指ごとの情報を辞書で定義しました。

**変更前：**

```python
# mp_drawing と mp_drawing_styles をインポートして全指を描画
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

mp_drawing.draw_landmarks(
    frame,
    hand_landmarks,
    mp_hands.HAND_CONNECTIONS,
    mp_drawing_styles.get_default_hand_landmarks_style(),
    mp_drawing_styles.get_default_hand_connections_style()
)
```

**変更後：**

```python
# 人差し指・中指の番号と色を辞書で定義
FINGER_IDS = {
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 128, 255),  "tip_color": (0, 255, 0)},
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 0, 255),  "tip_color": (255, 80, 0)},
}
```

辞書にまとめることで、指を増やしたいときは `FINGER_IDS` に1行追加するだけで対応できます。

### コードの変更：描画処理

```python
for finger_name, finger_info in FINGER_IDS.items():
    ids       = finger_info["points"]   # ランドマーク番号のリスト
    color     = finger_info["color"]    # 関節の色（BGR）
    tip_color = finger_info["tip_color"] # 指先の色（BGR）

    # ① 座標を取得
    points = []
    for idx in ids:
        lm = hand_landmarks.landmark[idx]   # 正規化座標（0.0〜1.0）
        cx, cy = int(lm.x * w), int(lm.y * h)  # ピクセル座標に変換
        points.append((cx, cy))

    # ② 接続線を描画（付け根 → 指先）
    for i in range(len(points) - 1):
        cv2.line(frame, points[i], points[i + 1], color, 3)

    # ③ 各点を描画
    for i, (cx, cy) in enumerate(points):
        if i == len(points) - 1:
            # 指先は大きく・別の色で強調
            cv2.circle(frame, (cx, cy), 13, tip_color, -1)
            cv2.circle(frame, (cx, cy), 13, (255, 255, 255), 2)
        else:
            # 関節は小さめ
            cv2.circle(frame, (cx, cy), 7, color, -1)
            cv2.circle(frame, (cx, cy), 7, (255, 255, 255), 2)
```

#### ① 座標の取得について

`hand_landmarks.landmark[idx]` で取得できる座標は **正規化座標（0.0〜1.0）** です。
ピクセル座標に変換するには、フレームの幅 `w` と高さ `h` を掛けます。

```python
cx = int(lm.x * w)  # 画面上のX座標（ピクセル）
cy = int(lm.y * h)  # 画面上のY座標（ピクセル）
```

#### ② 接続線について

`cv2.line()` で隣り合う点をつないでいます。

```python
cv2.line(frame, 始点, 終点, 色(BGR), 線の太さ)
```

#### ③ 点の描画について

`cv2.circle()` で丸を描画しています。2回呼んでいるのは **内側（塗り）＋外側（白い縁取り）** を重ねるためです。

```python
cv2.circle(frame, 中心座標, 半径, 色(BGR), -1)  # -1 = 塗りつぶし
```

### 描画の見た目

| 部位 | 人差し指 | 中指 |
|------|----------|------|
| 関節（付け根〜第1関節） | 青 | 紫 |
| 指先 | 緑（大） | オレンジ（大） |
| 接続線 | 青 | 紫 |

---

## 変更点② 精度の強化

### 1. model_complexity を 0 → 1 に変更

```python
# 変更前
model_complexity=0

# 変更後
model_complexity=1
```

`model_complexity` は使用するモデルの種類を指定します。

| 値 | モデル | 特徴 |
|----|--------|------|
| `0` | 軽量モデル | 処理が速い・精度はやや低め |
| `1` | 高精度モデル | 処理がやや重い・精度が高い |

リアルタイム処理を優先する場合は `0`、精度を優先する場合は `1` を選びます。

### 2. min_detection_confidence を 0.5 → 0.7 に変更

```python
# 変更前
min_detection_confidence=0.5

# 変更後
min_detection_confidence=0.7
```

これは **「何%以上の確信度で手を検出したとみなすか」** のしきい値です。

- 値が低い（例：`0.3`）→ 手でないものを手と誤検出しやすくなる
- 値が高い（例：`0.9`）→ 確実に手と判断できる場合のみ検出する（手を見失いやすい）
- **`0.7` は精度と安定性のバランスが良い値**

### 3. min_tracking_confidence を 0.5 → 0.7 に変更

```python
# 変更前
min_tracking_confidence=0.5

# 変更後
min_tracking_confidence=0.7
```

これは **「フレーム間で手を追跡し続けるときの確信度のしきい値」** です。

- 値が低い → 追跡が途切れにくいが、ちらつきや位置ズレが起きやすい
- 値が高い → 追跡が安定するが、手が素早く動いたときに見失うことがある
- **`0.7` でランドマークのちらつきを抑制できる**

`min_detection_confidence` との違いは以下の通りです。

| パラメータ | タイミング | 役割 |
|-----------|-----------|------|
| `min_detection_confidence` | 最初に手を検出するとき | 手かどうかの判断 |
| `min_tracking_confidence` | 検出後、毎フレームの追跡時 | 追跡を継続するかの判断 |

### 4. カメラ解像度を 1280×720 に変更

```python
# 変更前（デフォルト: 通常 640×480）
# （解像度指定なし）

# 変更後
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
```

解像度が高いほど入力画像が細かくなり、MediaPipe が指の形をより正確に認識できます。
特に **指同士が重なったとき** や **小さく映っているとき** の精度向上に効果があります。

> **注意：** カメラが 1280×720 に対応していない場合、設定は無視されてデフォルト解像度になります。
> また、解像度が高いほど処理負荷が増えるため、動作が重い場合は `640×480` に戻してください。

---

## 精度チューニングの目安

動作環境に合わせて以下を参考に調整してください。

| 状況 | 推奨設定 |
|------|---------|
| 処理が重くて映像がカクつく | `model_complexity=0`、解像度を `640×480` に下げる |
| ランドマークがちらつく | `min_tracking_confidence` を `0.7` 〜 `0.8` に上げる |
| 手を検出しにくい | `min_detection_confidence` を `0.5` に下げる |
| 誤検出が多い | `min_detection_confidence` を `0.8` 以上に上げる |

---

## 完成コード全文

```python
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
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 128, 255),  "tip_color": (0, 255, 0)},
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 0, 255),  "tip_color": (255, 80, 0)},
}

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
        frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                h, w, _ = frame.shape

                for finger_name, finger_info in FINGER_IDS.items():
                    ids       = finger_info["points"]
                    color     = finger_info["color"]
                    tip_color = finger_info["tip_color"]

                    points = []
                    for idx in ids:
                        lm = hand_landmarks.landmark[idx]
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        points.append((cx, cy))

                    for i in range(len(points) - 1):
                        cv2.line(frame, points[i], points[i + 1], color, 3)

                    for i, (cx, cy) in enumerate(points):
                        if i == len(points) - 1:
                            cv2.circle(frame, (cx, cy), 13, tip_color, -1)
                            cv2.circle(frame, (cx, cy), 13, (255, 255, 255), 2)
                        else:
                            cv2.circle(frame, (cx, cy), 7, color, -1)
                            cv2.circle(frame, (cx, cy), 7, (255, 255, 255), 2)

        cv2.imshow("Hand Tracking - Index & Middle Finger  [Q: quit]", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

---

## 他の指を追加したい場合

`FINGER_IDS` に追記するだけで対応できます。

```python
# MediaPipe の全指ランドマーク番号
# 親指  : 1, 2, 3, 4
# 人差し指: 5, 6, 7, 8
# 中指  : 9, 10, 11, 12
# 薬指  : 13, 14, 15, 16
# 小指  : 17, 18, 19, 20

FINGER_IDS = {
    "thumb":  {"points": [1, 2, 3, 4],    "color": (0, 200, 200),  "tip_color": (0, 255, 255)},  # 追加例
    "index":  {"points": [5, 6, 7, 8],    "color": (0, 128, 255),  "tip_color": (0, 255, 0)},
    "middle": {"points": [9, 10, 11, 12],  "color": (180, 0, 255),  "tip_color": (255, 80, 0)},
    "ring":   {"points": [13, 14, 15, 16], "color": (0, 180, 100),  "tip_color": (0, 255, 150)},  # 追加例
    "pinky":  {"points": [17, 18, 19, 20], "color": (200, 100, 0),  "tip_color": (255, 200, 0)},  # 追加例
}
```