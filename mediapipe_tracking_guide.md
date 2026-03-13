# MediaPipe リアルタイム トラッキング 試作ガイド

## 環境
- OS: macOS
- Python: 3.12（Homebrew）
- 仮想環境名: `venv`
- 作業ディレクトリ: `~/Desktop/python`

---

## 1. Python 3.12 のインストール（Homebrew）

ターミナルを開いて以下を実行します。

```bash
brew install python@3.12
```

インストール確認：

```bash
python3.12 --version
# Python 3.12.x と表示されれば OK
```

---

## 2. 作業フォルダの作成

```bash
mkdir -p ~/Desktop/python
cd ~/Desktop/python
```

---

## 3. 仮想環境の作成と有効化

```bash
# Python 3.12 で仮想環境を作成（仮想名: venv）
python3.12 -m venv venv

# 仮想環境を有効化
source venv/bin/activate
```

有効化されると、ターミナルのプロンプトが以下のように変わります：

```
(venv) $
```

---

## 4. 必要なライブラリのインストール

```bash
pip install --upgrade pip
pip install mediapipe==0.10.14 opencv-python
```

インストール確認：

```bash
pip list | grep -E "mediapipe|opencv"
# mediapipe と opencv-python が表示されれば OK
```

---

## 5. ハンドトラッキング（Hand Tracking）

手の21点のランドマークをリアルタイム検出します。両手同時対応。

### ファイル作成

```bash
touch hand_tracking.py
```

### コード（hand_tracking.py）

```python
import cv2
import mediapipe as mp

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

cap = cv2.VideoCapture(0)

with mp_hands.Hands(
    model_complexity=0,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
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
                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS,
                    mp_drawing_styles.get_default_hand_landmarks_style(),
                    mp_drawing_styles.get_default_hand_connections_style()
                )

        cv2.imshow("Hand Tracking", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

### 実行

```bash
python hand_tracking.py
```

---

## 6. フェイストラッキング（Face Mesh）

顔の468点のランドマークをリアルタイム検出。目・口・輪郭を描画します。

### ファイル作成

```bash
touch face_tracking.py
```

### コード（face_tracking.py）

```python
import cv2
import mediapipe as mp

mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

cap = cv2.VideoCapture(0)

with mp_face_mesh.FaceMesh(
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
) as face_mesh:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = face_mesh.process(frame_rgb)
        frame_rgb.flags.writeable = True
        frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=face_landmarks,
                    connections=mp_face_mesh.FACEMESH_TESSELATION,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_tesselation_style()
                )
                mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=face_landmarks,
                    connections=mp_face_mesh.FACEMESH_CONTOURS,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_contours_style()
                )
                mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=face_landmarks,
                    connections=mp_face_mesh.FACEMESH_IRISES,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_iris_connections_style()
                )

        cv2.imshow("Face Tracking", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

### 実行

```bash
python face_tracking.py
```

---

## 7. ポーズトラッキング（Pose Estimation）

全身33点のランドマークをリアルタイム検出。肩・肘・膝・腰などの関節位置を取得できます。

### ファイル作成

```bash
touch pose_tracking.py
```

### コード（pose_tracking.py）

```python
import cv2
import mediapipe as mp

mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

cap = cv2.VideoCapture(0)

with mp_pose.Pose(
    model_complexity=1,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    enable_segmentation=False
) as pose:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = pose.process(frame_rgb)
        frame_rgb.flags.writeable = True
        frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        if results.pose_landmarks:
            mp_drawing.draw_landmarks(
                frame,
                results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=mp_drawing_styles.get_default_pose_landmarks_style()
            )

        cv2.imshow("Pose Tracking", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

### 実行

```bash
python pose_tracking.py
```

---

## 8. 顔検出（Face Detection）

Face Mesh より軽量な顔検出。顔の位置とバウンディングボックスを取得します。複数人同時対応。

### ファイル作成

```bash
touch face_detection.py
```

### コード（face_detection.py）

```python
import cv2
import mediapipe as mp

mp_face_detection = mp.solutions.face_detection
mp_drawing = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

with mp_face_detection.FaceDetection(
    model_selection=0,           # 0: 近距離（2m以内）, 1: 遠距離
    min_detection_confidence=0.5
) as face_detection:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = face_detection.process(frame_rgb)
        frame_rgb.flags.writeable = True
        frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        if results.detections:
            for detection in results.detections:
                mp_drawing.draw_detection(frame, detection)

                # 検出スコアを表示
                score = detection.score[0]
                bbox = detection.location_data.relative_bounding_box
                h, w = frame.shape[:2]
                x = int(bbox.xmin * w)
                y = int(bbox.ymin * h)
                cv2.putText(frame, f"{score:.2f}", (x, y - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        cv2.imshow("Face Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

### 実行

```bash
python face_detection.py
```

---

## 9. セルフィーセグメンテーション（Selfie Segmentation）

人物と背景をリアルタイムで分離します。背景をグレーに置き換えるサンプルです。

### ファイル作成

```bash
touch selfie_segmentation.py
```

### コード（selfie_segmentation.py）

```python
import cv2
import mediapipe as mp
import numpy as np

mp_selfie_segmentation = mp.solutions.selfie_segmentation

cap = cv2.VideoCapture(0)

BG_COLOR = (192, 192, 192)  # グレー背景

with mp_selfie_segmentation.SelfieSegmentation(
    model_selection=1    # 0: 汎用, 1: 風景向け（精度高）
) as selfie_seg:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = selfie_seg.process(frame_rgb)
        frame_rgb.flags.writeable = True

        # マスク生成（閾値: 0.1）
        condition = np.stack((results.segmentation_mask,) * 3, axis=-1) > 0.1

        # 背景をグレーに置き換え
        bg_image = np.zeros(frame.shape, dtype=np.uint8)
        bg_image[:] = BG_COLOR
        output = np.where(condition, frame, bg_image)

        cv2.imshow("Selfie Segmentation", output)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

### 実行

```bash
python selfie_segmentation.py
```

---

## 10. オブジェクト検出（Objectron）

3Dバウンディングボックスで物体をリアルタイム検出します。対応物体は `Cup`、`Chair`、`Camera`、`Shoe` の4種類です。

### ファイル作成

```bash
touch objectron.py
```

### コード（objectron.py）

```python
import cv2
import mediapipe as mp

mp_objectron = mp.solutions.objectron
mp_drawing = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

with mp_objectron.Objectron(
    static_image_mode=False,
    max_num_objects=5,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    model_name='Cup'              # 'Cup', 'Chair', 'Camera', 'Shoe' から選択
) as objectron:

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("カメラが見つかりません")
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = objectron.process(frame_rgb)
        frame_rgb.flags.writeable = True
        frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        if results.detected_objects:
            for detected_object in results.detected_objects:
                mp_drawing.draw_landmarks(
                    frame,
                    detected_object.landmarks_2d,
                    mp_objectron.BOX_CONNECTIONS
                )
                mp_drawing.draw_axis(
                    frame,
                    detected_object.rotation,
                    detected_object.translation
                )

        cv2.imshow("Objectron", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
```

### 実行

```bash
python objectron.py
```

> **検出対象を変えるには** `model_name='Cup'` を `'Chair'`、`'Camera'`、`'Shoe'` に書き換えてください。

---

## 11. フォルダ構成（完成時）

```
~/Desktop/python/
├── venv/                      # 仮想環境（自動生成）
├── hand_tracking.py           # 5. ハンドトラッキング
├── face_tracking.py           # 6. フェイストラッキング
├── pose_tracking.py           # 7. ポーズトラッキング
├── face_detection.py          # 8. 顔検出
├── selfie_segmentation.py     # 9. セルフィーセグメンテーション
└── objectron.py               # 10. オブジェクト検出
```

---

## 12. 仮想環境の終了・再開

```bash
# 終了
deactivate

# 再開（Desktop/python フォルダ内で）
cd ~/Desktop/python
source venv/bin/activate
```

---

## 参考リンク

- [MediaPipe 公式ドキュメント](https://mediapipe.readthedocs.io/)
- [Hand Landmarks モデル](https://developers.google.com/mediapipe/solutions/vision/hand_landmarker)
- [Face Mesh モデル](https://developers.google.com/mediapipe/solutions/vision/face_landmarker)
- [Pose Estimation モデル](https://developers.google.com/mediapipe/solutions/vision/pose_landmarker)
- [Objectron モデル](https://developers.google.com/mediapipe/solutions/vision/objectron)
