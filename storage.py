# v2/storage.py
import json
import os
from datetime import datetime

class Storage:
    def __init__(self, db_file: str = "data.json"):
        """
        初始化資料儲存層，若 JSON 資料庫不存在則自動建立。
        符合 v1.0 巢狀結構 {"next_id": int, "records": list[dict]}
        """
        self.db_file = db_file
        self._ensure_db()

    def _ensure_db(self):
        if not os.path.exists(self.db_file):
            with open(self.db_file, 'w', encoding='utf-8') as f:
                # 建立預設的巢狀結構
                json.dump({"next_id": 1, "records": []}, f, indent=4)

    def _load_data(self) -> dict:
        """回傳整個巢狀字典"""
        try:
            with open(self.db_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # 基本防呆：確保讀出來的一定是含有 records 的字典
                if isinstance(data, dict) and "records" in data:
                    return data
                return {"next_id": 1, "records": []}
        except (json.JSONDecodeError, FileNotFoundError):
            return {"next_id": 1, "records": []}

    def _save_data(self, data: dict):
        """存入整個巢狀字典"""
        with open(self.db_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def get_all_records(self) -> list[dict]:
        """
        取得所有已註冊的人臉紀錄。
        僅回傳 "records" 對應的陣列，讓 main.py 的邏輯無需修改。
        """
        data = self._load_data()
        return data.get("records", [])

    def add_record(self, name: str, embedding: list[float]) -> dict:
        """
        新增一筆人臉紀錄。
        使用 next_id，並在新增後將 next_id 加 1。
        """
        data = self._load_data()
        records = data.get("records", [])
        
        # 使用資料庫紀錄的 next_id
        new_id = data.get("next_id", 1)
        
        new_record = {
            "id": new_id,
            "name": name,
            "embedding": embedding,
            "created_at": datetime.utcnow().isoformat() + "Z"
        }
        
        records.append(new_record)
        
        # 更新資料庫：將 next_id + 1，並把新的 records 塞回去
        data["records"] = records
        data["next_id"] = new_id + 1
        
        self._save_data(data)
        return new_record

    def delete_by_ids(self, ids_to_delete: list[int]) -> int:
        """根據 ID 陣列批次刪除紀錄"""
        data = self._load_data()
        records = data.get("records", [])
        original_count = len(records)
        
        records = [r for r in records if r.get("id") not in ids_to_delete]
        
        deleted_count = original_count - len(records)
        if deleted_count > 0:
            data["records"] = records
            self._save_data(data)
            
        return deleted_count

    def delete_by_names(self, names_to_delete: list[str]) -> int:
        """根據名稱陣列批次刪除紀錄"""
        data = self._load_data()
        records = data.get("records", [])
        original_count = len(records)
        
        records = [r for r in records if r.get("name") not in names_to_delete]
        
        deleted_count = original_count - len(records)
        if deleted_count > 0:
            data["records"] = records
            self._save_data(data)
            
        return deleted_count