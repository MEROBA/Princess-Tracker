# v2/core.py
import os
import sys
import urllib.request

class FaceEngine:
    def __init__(self):
        """
        初始化 FaceEngine。
        使用 OpenCV 原生深度學習模型 (YuNet 偵測 + SFace 辨識)
        """
        self.models_dir = "./models"
        os.makedirs(self.models_dir, exist_ok=True)
        
        # 模型下載路徑 (OpenCV 官方 Zoo)
        self.yunet_url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
        self.sface_url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
        
        self.yunet_path = os.path.join(self.models_dir, "face_detection_yunet.onnx")
        self.sface_path = os.path.join(self.models_dir, "face_recognition_sface.onnx")
        
        # 確保模型存在
        self._download_models()
        
        import cv2
        # 初始化 AI 模型
        self.detector = cv2.FaceDetectorYN.create(self.yunet_path, "", (320, 320))
        self.recognizer = cv2.FaceRecognizerSF.create(self.sface_path, "")

    def _download_models(self):
        """下載輕量級 ONNX 模型 (<15MB)"""
        if not os.path.exists(self.yunet_path):
            print("Downloading YuNet Face Detection model (1.3MB)...")
            urllib.request.urlretrieve(self.yunet_url, self.yunet_path)
        if not os.path.exists(self.sface_path):
            print("Downloading SFace Face Recognition model (13MB)...")
            urllib.request.urlretrieve(self.sface_url, self.sface_path)

    def get_embedding(self, image_path: str) -> list[float]:
        """從圖片中萃取人臉特徵向量 (128維度)"""
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image file not found at {image_path}")

        import cv2
        img = cv2.imread(image_path)
        if img is None:
            raise FileNotFoundError(f"Failed to read image at {image_path}. Ensure it's a valid image.")
            
        height, width, _ = img.shape
        
        # 🚨 關鍵優化 1：高解析度圖片等比例縮小，避免模型「太大看不見」
        max_size = 800
        if max(width, height) > max_size:
            scale = max_size / max(width, height)
            detect_img = cv2.resize(img, (int(width * scale), int(height * scale)))
        else:
            detect_img = img.copy()

        d_height, d_width, _ = detect_img.shape
        
        # 動態設定偵測器的圖片尺寸
        self.detector.setInputSize((d_width, d_height))
        # 🚨 關鍵優化 2：調降偵測門檻值 (預設 0.9 太嚴格，改為 0.5 以適應生活照)
        self.detector.setScoreThreshold(0.5)
        
        # 1. 偵測人臉 (使用縮放後的圖片)
        _, faces = self.detector.detect(detect_img)
        if faces is None or len(faces) == 0:
            raise ValueError("No face detected in the image.")
            
        # 取第一張臉
        face = faces[0]
        
        # 2. 對齊人臉 (Alignment，一樣使用縮放後的圖片即可，800px 已足夠清晰)
        aligned_face = self.recognizer.alignCrop(detect_img, face)
        
        # 3. 萃取特徵 (Embedding)
        feature = self.recognizer.feature(aligned_face)
        
        # 轉為 Python list 以便存入 JSON
        return feature[0].tolist()

    def compute_similarity(self, emb1: list[float], emb2: list[float]) -> float:
        """計算兩個特徵向量的餘弦相似度 (Cosine Similarity)"""
        import cv2
        import numpy as np
        
        # OpenCV match 需要特定形狀的 numpy array
        vec1 = np.array(emb1, dtype=np.float32).reshape(1, -1)
        vec2 = np.array(emb2, dtype=np.float32).reshape(1, -1)
        
        # OpenCV 內建的特徵比對函式 (0 代表使用 Cosine Similarity)
        score = self.recognizer.match(vec1, vec2, cv2.FaceRecognizerSF_FR_COSINE)
        return float(score)

    def recognize(self, image_path: str, db_records: list[dict], threshold: float = 0.363) -> tuple[str, float]:
        """
        [v2.0 架構優化] 辨識照片中的人臉。
        為了讓 CLI 層能計算並印出 [Low Confidence]，
        即使未達門檻，也必須回傳 ("Unknown", 最高相似度)。
        """
        target_emb = self.get_embedding(image_path)
        
        best_match_name = "Unknown"
        highest_sim = 0.0 # 若資料庫為空，預設為 0.0

        for record in db_records:
            sim = self.compute_similarity(target_emb, record["embedding"])
            if sim > highest_sim:
                highest_sim = sim
                # 只有大於等於門檻，才賦予真實姓名；否則保留為 Unknown
                best_match_name = record["name"] if sim >= threshold else "Unknown"

        return best_match_name, highest_sim