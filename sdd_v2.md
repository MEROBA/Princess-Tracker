# 📝 Princess-Tracker CLI v2.0 規格文件

## 1. 專案概覽（Project Overview）

- 程式名稱：Princess-Tracker CLI
- 版本：v2.0
- 一句話描述：一個輕量級的終端機人臉辨識工具，透過抽取並儲存臉部特徵，快速在本地端照片中辨識出特定人物。
- 目標使用者：需要快速整理大量家庭照片或特定人物影像的使用者。
- 核心價值：將複雜的 AI 臉部特徵萃取與比對技術，簡化為極易操作的指令列工具，並將資料持久化儲存。

### *v2.0 變更項目*
- 新增「人物刪除」功能，支援單筆與批次。
- 新增「人物查詢」功能（條件篩選）。
- 新增「資料夾掃描」以及「批次處理」功能。
- 新增基於餘弦相似度的「信心標籤」評級。

## 2. CLI 介面規格（Interface Specification）

本程式的進入點（Entry Point）為 `main.py`，請使用 `python main.py` 作為主指令來呼叫。

| 指令 | 參數 / 旗標 | 說明 | 範例 |
|---|---|---|---|
| `add` | `--name TEXT`<br>`--img PATH` | 從指定圖片中擷取人臉特徵，並以指定名稱註冊至資料庫 | `python main.py add --name "Nini" --img ./Register_img/Nini_001.JPEG` |
| `list` | `--name TEXT` (選填) | 列出目前資料庫中所有已註冊的人物名單與 ID。若提供參數則執行精確匹配過濾。 | `python main.py list --name "Aru"` |
| `recognize` | `--img PATH` | 分析指定圖片，比對資料庫，輸出辨識出的人物名稱、相似度與信心標籤 | `python main.py recognize --img ./Test_img/Nini_test_001.JPEG` |
| `delete` | `--id TEXT` (互斥)<br>`--name TEXT` (互斥) | 依據 ID 或名稱刪除資料庫中的紀錄。支援同時輸入多個 ID 或名稱，需以 `,` 隔開（中間無空格）。 | `python main.py delete --name "Nini,Aru"`<br>`python main.py delete --id "1,3,5"` |
| `scan` | `--dir PATH` | 批次掃描資料夾內所有圖片檔案，輸出單張結果與彙整統計報告。 | `python main.py scan --dir ./Test_img/` |

## 3. 資料模型（Data Model）

系統將臉部特徵與 Metadata 儲存為 JSON 格式，核心特徵儲存結構維持與 OpenCV SFace 引擎相容之維度定義。核心資料結構如下：

### FaceRecord
| 欄位 | 型別 | 說明 | 必填 |
|---|---|---|---|
| id | int | 唯一識別碼，自動遞增 | ✅ |
| name | str | 人物名稱 | ✅ |
| embedding | list[float] | 臉部特徵向量（128維度） | ✅ |
| created_at | str | 建立時間 (ISO 8601 格式) | ✅ |

## 4. 模組架構與執行流程（Module Design & Flow）

本系統採用分層架構設計（Layered Architecture），確保未來資料庫或辨識引擎升級時，不影響 CLI 介面。

### 4.1 系統架構圖 (Architecture Diagram)
```mermaid
graph TD
    CLI[CLI Entry / main.py] --> Router[Command Router]
    
    Router --> V1Compat[v1.0 Compatible Commands<br>add, list, recognize]
    Router --> V2Commands[v2.0 New Commands<br>delete, scan]
    
    V1Compat --> Core[Face Engine / core.py]
    V2Commands --> Core
    
    V1Compat --> Storage[Data Access Layer / storage.py]
    V2Commands --> Storage
    
    Core -.->|依賴| OpenCV[OpenCV YuNet + SFace]
    Storage --> DB[(JSON Database<br>data.json)]
```

### 4.2 核心功能流程圖：批次掃描 (Sequence Diagram)
```mermaid
sequenceDiagram
    participant User
    participant CLI as main.py (CLI Router)
    participant Core as core.py (Face Engine)
    participant Storage as storage.py (Data Access)

    User->>CLI: program scan --dir ./photos/
    CLI->>Storage: 讀取所有已註冊人臉 (get_all_records)
    Storage-->>CLI: 回傳 db_records
    
    loop 走訪資料夾內每張圖片
        CLI->>Core: 呼叫 recognize(image_path, db_records)
        alt 辨識成功
            Core-->>CLI: 回傳 (Best_Match_Name, Similarity)
            CLI->>CLI: 映射相似度至「信心標籤」(High/Medium/Low)
            CLI->>CLI: 成功計數 +1，記錄單張結果
        else 找不到人臉 (觸發 ValueError)
            Core-->>CLI: 拋出 ValueError 例外
            CLI->>CLI: 捕捉例外不中斷，跳過計數 +1
        else 未知人物 (低於相似度門檻)
            Core-->>CLI: 回傳 None
            CLI->>CLI: 未知計數 +1，記錄 Unknown
        end
    end
    
    CLI-->>User: 印出每張圖辨識結果與最終統計報告 (Summary)
```

## 5. 信心標籤演算法（Confidence Label Algorithm）

定義特徵向量比對之餘弦相似度為 $S$，其中 $S \in [-1, 1]$。
基於 OpenCV SFace 引擎之特性，設定基礎門檻值 $T_{base} = 0.363$。系統將相似度 $S$ 映射至信心標籤 $L(S)$ 的分段函數定義如下：

$$L(S) = \begin{cases} \text{High Confidence}, & \text{if } S \ge 0.6 \\ \text{Medium Confidence}, & \text{if } 0.363 \le S < 0.6 \\ \text{Low Confidence}, & \text{if } S < 0.363 \end{cases}$$

## 6. 錯誤處理規格（Error Handling）

| 情境 | 預期行為 | 退出碼 |
|---|---|---|
| 圖片檔案路徑不存在 | 輸出 `Error: Image file not found at <PATH>` | 1 |
| 圖片中偵測不到人臉 | 輸出 `Error: No face detected in the image.` | 2 |
| 辨識時資料庫為空 | 輸出 `Error: Database is empty. Please add faces first.` | 3 |
| 必填參數缺失 | 輸出 CLI 用法提示 (Usage hint) | 4 |
| `delete` 找不到指定目標 | 輸出 `Error: Record not found for deletion.` | 5 |
| `scan` 資料夾路徑不存在 | 輸出 `Error: Directory not found at <PATH>` | 6 |

## 7. 測試案例（Test Cases）

| # | 輸入指令 | 預期輸出 | 通過條件 |
|---|---|---|---|
| 1 | `python main.py delete --name "Aru"`<br>`python main.py list` | `Deleted X records.`<br>表格不包含 Aru | 退出碼 0 |
| 2 | `python main.py delete --id "999"` | `Error: Record not found for deletion.` | 退出碼 5 |
| 3 | `python main.py scan --dir ./Test_img/` | 顯示單張辨識結果及 Summary (包含跳過數量) | 不得中斷，退出碼 0 |
| 4 | `python main.py scan --dir ./fake_dir/` | `Error: Directory not found at ./fake_dir/` | 退出碼 6 |
| 5 | `python main.py recognize --img ./Test_img/Aru_test_001.JPEG` | `Recognized: Aru (Similarity: ...)[High Confidence]` | 包含信心標籤 |
| 6 | `python main.py list --name "Nini"` | 僅列出 Nini 的資料表 | 退出碼 0 |
| 7 | `python main.py list --name "Unknown"` | `No records found for name: Unknown.` | 退出碼 0 |
| 8 | `python main.py list` | 顯示所有資料表，行為同 v1.0 | 退出碼 0 |

## 8. 向下相容性設計（Backward Compatibility）

### 8.1 保留的 v1.0 介面
| v1.0 指令 | v2.0 行為 | 是否相容 |
|---|---|---|
| `python main.py add --name TEXT --img PATH` | 行為不變 | ✅ 完全相容 |
| `python main.py list` | 輸出格式不變，額外支援 `--name` 選填參數 | ✅ 完全相容 |
| `python main.py recognize --img PATH` | 輸出格式增加信心標籤，主體結構不變 | ✅ 完全相容 |

### 8.2 破壞性變更（Breaking Changes）
> 本版本無 Breaking Changes。所有 v1.0 指令的呼叫方式與預期行為皆獲得完整保留。