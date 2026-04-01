# 📝 Princess-Tracker CLI v2.0

## 1. 專案簡介 (Project Overview)

Princess-Tracker CLI 是一款基於終端機的輕量級人臉辨識與特徵管理工具。本專案核心實踐了**規格驅動開發 (Spec-Driven Development, SDD)** 的精神，完成了從 v1.0 概念驗證到 v2.0 批次處理與架構擴充的完整演化。

**v1.0 到 v2.0 的演化摘要**：
在 v1.0 階段，系統建立了基於 OpenCV 深度學習模型 (YuNet + SFace) 的基礎特徵萃取與比對能力；v2.0 則基於使用者痛點，導入了具備例外隔離機制的批次資料夾掃描 (`scan`)、多重條件刪除 (`delete`)、資料篩選 (`list --name`)，並引入了基於餘弦相似度計算的文字信心標籤 (Confidence Labels)。

---

## 2. v1.0 設計決策 (Design Decisions)

為了確保系統具備向 v2.0 甚至 v3.0 演化的前瞻性 (Forward-Looking Design)，v1.0 在架構設計時做出了以下關鍵決策：

* **嚴格的模組化解耦 (Separation of Concerns)**：
    將系統強制拆分為 `main.py` (CLI 路由)、`core.py` (AI 運算核心) 與 `storage.py` (資料持久層)。此決策使得 v2.0 在擴增資料庫刪除邏輯時，完全不需干涉 AI 模型的內部實作。
* **繞過 CI 限制的輕量化 AI 引擎**：
    考量到 GitHub Actions 的環境限制，若引入依賴 C++ 編譯的 InsightFace 將導致自動化測試崩潰。因此選擇採用 OpenCV 官方 Zoo 中的 YuNet (1.3MB) 與 SFace (13MB) ONNX 模型，確保專案具備極高的可攜性與 CI/CD 部署相容性。
* **指令介面的延遲初始化 (Lazy Initialization)**：
    在 `main.py` 的路由設計中，AI 模型物件 (`FaceEngine`) 僅在使用者呼叫 `add` 或 `recognize` 時才實例化。這預留了未來擴充純資料庫操作 (如 v2.0 的 `list` 與 `delete`) 時，能保持毫秒級的終端機回應速度。

---

## 3. v2.0 實作說明 (Implementation Details)

在接收到 Agent 產生的 v2.0 需求後，本專案將其轉化為嚴謹的數學與工程規格並完成實作：

* **批次掃描 (`scan`) 與例外隔離 (Exception Isolation)**：
    實作資料夾遍歷演算法。針對單張圖片可能拋出的 `ValueError` (未偵測到人臉) 或檔案毀損，於迴圈內實作 `try-except` 隔離層。這確保了 $N$ 張圖片的批次處理中，單一失敗不會導致主執行緒中斷 (Crash)，並在結束時輸出精確的統計摘要。
* **餘弦相似度與信心標籤的分段映射 (Piecewise Mapping)**：
    將 SFace 計算出的餘弦相似度 $S \in [-1, 1]$，透過分段函數 $L(S)$ 映射為高可讀性的離散標籤，基礎門檻值設定為 $T_{base} = 0.363$：
    $$L(S) = \begin{cases} \text{High Confidence}, & \text{if } S \ge 0.6 \\ \text{Medium Confidence}, & \text{if } 0.363 \le S < 0.6 \\ \text{Low Confidence}, & \text{if } S < 0.363 \end{cases}$$
* **$O(N)$ 線性複雜度的批次刪除**：
    在 `delete` 指令中，支援以逗號分隔的字串輸入。透過 Python 的字串解析轉為 `list` 後，在 `storage.py` 中利用 List Comprehension (串列生成式) 進行單次遍歷過濾，將時間複雜度控制在 $O(N)$。

---

## 4. 向下相容性實作細節 (Backward Compatibility)

本專案在升級至 v2.0 時，達成了 **100% 的向下相容**，無任何破壞性變更 (Breaking Changes)：

* **保留的 v1.0 CLI 介面**：
    `add`, `list`, `recognize` 的基礎用法與預期輸出格式完全保留，可無縫通過 v1.0 定義的測試案例。`list` 指令透過將 `--name` 設為可選參數 (`nargs='?'`) 來維持相容。
* **資料結構轉接器 (Data Schema Adapter)**：
    v1.0 的 JSON 採用了巢狀結構 `{"next_id": X, "records": [...]}`。為了不強制使用者刪除舊資料或執行遷移腳本 (Migration Script)，在 v2.0 的 `storage.py` 中實作了防禦性讀取邏輯。`_load_data()` 會自動判斷並向下相容舊版結構，使得新舊版本的資料庫 I/O 得以統一。

---

## 5. 架構演化比較 (Architecture Evolution)

| 面向 | v1.0 版本 | v2.0 版本 |
| :--- | :--- | :--- |
| **CLI 核心指令** | 3 個 (`add`, `list`, `recognize`) | 5 個 (新增 `delete`, `scan`) |
| **資料庫讀寫機制** | 單筆迭代操作 | 支援陣列條件過濾與批次操作 |
| **例外處理設計** | 遇到無人臉圖片直接 `sys.exit(2)` | 迴圈內例外隔離，單張失效不中斷整體進程 |
| **AI 模型載入時機** | 全域初始化 (啟動即載入) | **延遲初始化** (依照路由需求動態載入) |
| **相似度結果呈現** | 僅輸出浮點數值 | 數值與信心文字標籤 (High/Medium/Low) 並存 |

---

## 6. 環境需求與執行方式

### 系統需求
* Python 3.10+
* 安裝依賴套件：`pip install -r requirements.txt` (包含 `opencv-python-headless`, `numpy`)

### 執行範例
```bash
# [v1.0 相容] 註冊人臉
python main.py add --name "Aru" --img ./Register_img/Aru_001.JPEG

# [v1.0 相容 / v2.0 擴充] 查詢資料庫 (支援名稱篩選)
python main.py list
python main.py list --name "Aru"

# [v1.0 相容 / v2.0 擴充] 單張圖片辨識 (包含信心標籤)
python main.py recognize --img ./Test_img/Aru_test_001.JPEG

# [v2.0 新增] 批次刪除 (支援多重 ID 或名稱)
python main.py delete --name "Nini,Aru"
python main.py delete --id "1,3,5"

# [v2.0 新增] 批次掃描資料夾
python main.py scan --dir ./Test_img/
```

---

## 7. 已知限制與未來改進方向

* **目前已知限制 (Limitations)**：
    受限於 OpenCV SFace 模型的極輕量化特性，對於極端側臉、嚴重遮擋或低光源環境的特徵萃取穩定度，仍無法與大型工業級模型 (如 InsightFace ArcFace) 相比。
* **v3.0 架構演進方向 (Future Work)**：
    1.  **資料庫升級**：當註冊人數超過萬人時，現行的 JSON 線性搜尋效能將成為瓶頸。v3.0 預計引入 SQLite，並結合向量資料庫擴充 (如 FAISS 索引或 SQLite-VSS)，將比對複雜度從 $O(N)$ 降至 $O(\log N)$。
    2.  **進階互動介面**：利用 `rich` 或 `textual` 套件，將純文字輸出演化為 TUI (Terminal User Interface)，提供更直覺的操作面板與進度條 (Progress Bar) 顯示。