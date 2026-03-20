# サッカーボール 2D 物理シミュレーション ＋ 指インタラクション 解説

## 概要

`finger_shape。py` に以下を追加した機能の解説です。

1. **サッカーボールの描画** — 白い円＋黒い五角形パッチ＋光沢・影
2. **物理シミュレーション** — 重力・バウンス・摩擦・壁反射
3. **指との当たり判定** — 指が触れるとボールが押し出される

---

## 全体の処理フロー

```
毎フレーム
│
├── 1. カメラ映像を取得
├── 2. MediaPipe で手のランドマークを検出
├── 3. Ball.update() → 物理演算（重力・移動・壁反射）
├── 4. 当たり判定 → 指とボールが重なったら Ball.push()
├── 5. 黒背景キャンバスに描画
│       ├── 床ライン
│       ├── draw_soccer_ball() → ボール描画
│       └── draw_finger() → 指描画（ボールの上に重ねる）
└── 6. cv2.imshow で表示
```

---

## 追加①：物理パラメータ定数

```python
BALL_RADIUS   = 40       # ボールの半径（px）
GRAVITY       = 0.5      # 重力加速度（px/frame²）
FRICTION      = 0.985    # 転がり摩擦（速度に毎フレーム掛ける）
BOUNCE        = 0.55     # 床・壁バウンス係数
FINGER_PUSH   = 1.8      # 指が触れたときの押し出し倍率
MIN_SPEED     = 0.3      # これ以下の速度はゼロにする（停止判定）
```

これらをまとめて定数として定義することで、挙動の調整が1箇所でできます。

---

## 追加②：Ball クラス

ボールの状態（位置・速度・回転角）と、物理演算・衝突応答をまとめたクラスです。

```python
class Ball:
    def __init__(self, x, y):
        self.x  = float(x)   # X座標
        self.y  = float(y)   # Y座標
        self.vx = 0.0        # X方向の速度
        self.vy = 0.0        # Y方向の速度
        self.angle = 0.0     # 回転角度（ラジアン・描画用）
```

### update メソッド：毎フレームの物理演算

```python
def update(self, W, H):
```

#### ① 重力の適用

```python
self.vy += GRAVITY   # 毎フレーム下方向の速度を増やす
```

重力は Y 方向の加速度です。毎フレーム `vy` に加算することで、時間とともに落下速度が増えます。

#### ② 位置の更新

```python
self.x += self.vx
self.y += self.vy
```

速度（vx, vy）を座標に足すことで移動します。これはオイラー法と呼ばれる最もシンプルな数値積分です。

```
次の位置 = 今の位置 + 速度 × 1フレーム
```

#### ③ 回転角度の更新（転がり演出）

```python
self.angle += self.vx * 0.04
```

X 方向の速度に比例して回転角を増やします。右に動くと時計回り、左に動くと反時計回りに回転します。この角度はボールのパターン描画に使います。

#### ④ 床バウンス

```python
if self.y + BALL_RADIUS >= H:
    self.y  = H - BALL_RADIUS   # めり込み防止
    self.vy *= -BOUNCE           # Y速度を反転して減衰
    self.vx *= FRICTION          # X速度を摩擦で減衰
    if abs(self.vy) < MIN_SPEED:
        self.vy = 0.0            # 微小な跳ね返りは無視して停止
```

- `self.y = H - BALL_RADIUS` でボールが床にめり込まないよう位置を補正
- `vy *= -BOUNCE` で Y 速度を反転（跳ね返り）
- `BOUNCE = 0.55` なので、毎回 45% のエネルギーが失われる
- 同様のロジックで天井・左壁・右壁も処理

#### ⑤ 空気抵抗

```python
self.vx *= 0.998
self.vy *= 0.998
```

毎フレーム速度を 0.2% 減らすことで、空中でも徐々に減速します。

#### ⑥ 停止判定

```python
if abs(self.vx) < MIN_SPEED and self.y + BALL_RADIUS >= H - 1:
    self.vx = 0.0
```

床上かつ速度が非常に遅い場合は完全停止させます。これがないと永遠にわずかに動き続けます。

---

### push メソッド：指との衝突応答

```python
def push(self, fx, fy):
```

指の座標 `(fx, fy)` を受け取り、**ボールを指から遠ざける方向**に速度を加えます。

```python
dx = self.x - fx   # ボール中心 → 指 の X差分
dy = self.y - fy   # ボール中心 → 指 の Y差分
dist = math.hypot(dx, dy)   # 2点間の距離

# 方向ベクトルを正規化して FINGER_PUSH 倍の速度を加算
self.vx += (dx / dist) * FINGER_PUSH
self.vy += (dy / dist) * FINGER_PUSH
```

図で表すと：

```
   指(fx,fy)
      ↑
      │ dx, dy（差分ベクトル）
      │
   ボール中心
      │
      └─→ 押し出し方向（指から遠ざかる）
```

`dx / dist` と `dy / dist` で長さ1の方向ベクトルを作り（正規化）、`FINGER_PUSH` 倍して速度に加えます。

#### 速度上限の設定

```python
speed = math.hypot(self.vx, self.vy)
MAX_SPEED = 25.0
if speed > MAX_SPEED:
    self.vx = self.vx / speed * MAX_SPEED
    self.vy = self.vy / speed * MAX_SPEED
```

連打や複数の指が同時に当たったとき、速度が無限に増えないようにクランプします。

---

## 追加③：draw_soccer_ball 関数

### 描画の構成（重ね順）

```
① 白い円（ベース）
② 黒い五角形パッチ × 6枚（中心1 + 周囲5）
③ 灰色の外周輪郭線
④ 白い楕円（光沢ハイライト）
⑤ 暗い楕円（床への影）
```

### ① ベースの白い円

```python
cv2.circle(canvas, (cx, cy), r, (230, 230, 230), -1)
```

### ② 五角形パッチの配置

サッカーボールのパターンは「中心に1枚、周囲に5枚」の計6枚の黒い五角形で構成します。

```python
# 中心パッチ
pentagon_centers.append((0.0, 0.0))

# 周囲5枚（72度 = 360 / 5 ごとに配置）
patch_dist = r * 0.55
for i in range(5):
    a = angle + math.radians(i * 72)   # angle を足すことで回転する
    px = math.cos(a) * patch_dist
    py = math.sin(a) * patch_dist
    pentagon_centers.append((px, py))
```

`angle`（ボールの回転角）を足すことで、ボールが転がるとパターンも回転します。

各パッチの五角形の頂点：

```python
for j in range(5):
    pa = angle + math.radians(j * 72 - 18)   # 5頂点を72度ごとに配置
    vx = int(cx + px + math.cos(pa) * patch_r)
    vy = int(cy + py + math.sin(pa) * patch_r)
```

### ③ 光沢ハイライト

```python
hl_x = int(cx - r * 0.28)   # 左上にオフセット
hl_y = int(cy - r * 0.28)
cv2.ellipse(canvas, (hl_x, hl_y), (int(r * 0.22), int(r * 0.13)),
            -30, 0, 360, (255, 255, 255), -1)
```

白い小さな楕円を左上にずらして描くことで、光が当たっているように見せます。

### ④ 床への影

```python
shadow_alpha = min(1.0, (cy + r) / canvas.shape[0])   # 床に近いほど 1.0 に近づく
shadow_w = int(r * 1.3 * shadow_alpha)
shadow_h = int(r * 0.25 * shadow_alpha)
shadow_y = canvas.shape[0] - 4
cv2.ellipse(canvas, (cx, shadow_y), (shadow_w, shadow_h), 0, 0, 360, (40, 40, 40), -1)
```

ボールが床に近いほど影が大きく・濃く見えるよう `shadow_alpha` で大きさを調整します。

---

## 追加④：当たり判定

### 仕組み

2つの円が重なっているかどうかは「中心間の距離」と「半径の和」を比較するだけで判定できます。

```
重なっている条件：
  dist（中心間の距離）< BALL_RADIUS（ボール半径）+ 指の半径
```

```python
for idx in ids:
    lm = hand_landmarks.landmark[idx]
    fx = int(lm.x * w)
    fy = int(lm.y * h)
    dist = math.hypot(ball.x - fx, ball.y - fy)

    if dist < BALL_RADIUS + SEGMENT_RADIUS[ids.index(idx) if idx in ids else 0]:
        ball.push(fx, fy)
```

- 指先だけでなく**全関節点**（付け根・第2関節・第1関節・指先）でチェックします
- 関節ごとに `SEGMENT_RADIUS` から半径を取得し、当たり判定の精度を上げています

### 描画の順番（レイヤー）

```python
# 1. ボールを先に描く
draw_soccer_ball(canvas, ball)

# 2. 指を後から描く（ボールの上に重なる）
draw_finger(canvas, points, color)
```

指がボールの「上」に見えるよう、描画順序を意図的に設定しています。

---

## 物理パラメータのカスタマイズ

| パラメータ | 現在値 | 小さくすると | 大きくすると |
|-----------|--------|------------|------------|
| `GRAVITY` | `0.5` | ゆっくり落ちる（月面っぽい） | 素早く落ちる |
| `BOUNCE` | `0.55` | 跳ねない（砂のよう） | 高く跳ねる |
| `FRICTION` | `0.985` | すぐ止まる | なかなか止まらない |
| `FINGER_PUSH` | `1.8` | 弱くしか蹴れない | 強く蹴れる |
| `BALL_RADIUS` | `40` | 小さいボール | 大きいボール |

---

## 完成コードの構成まとめ

```
ball.py
│
├── 定数定義
│   ├── FINGER_IDS        指のランドマーク番号と色
│   ├── SEGMENT_RADIUS    指の太さ
│   └── BALL_* / GRAVITY / BOUNCE ... 物理パラメータ
│
├── class Ball
│   ├── __init__()        位置・速度・角度の初期化
│   ├── update()          重力・移動・バウンス・摩擦・停止
│   └── push()            指との衝突応答
│
├── draw_soccer_ball()    ボールの描画（白円・五角形・光沢・影）
├── draw_capsule_segment() カプセル形状の描画（指のセグメント）
├── draw_finger()         指全体の描画
│
└── メインループ
    ├── カメラ取得 → MediaPipe 検出
    ├── Ball.update()
    ├── 当たり判定 → Ball.push()
    └── 黒背景に描画 → imshow
```