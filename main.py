# v2/main.py
import argparse
import sys
import os
from core import FaceEngine
from storage import Storage

def get_confidence_label(similarity: float) -> str:
    """
    [v2.0 新增] 將相似度數值映射至文字信心標籤
    """
    if similarity >= 0.6:
        return "High Confidence"
    elif 0.363 <= similarity < 0.6:
        return "Medium Confidence"
    else:
        return "Low Confidence"

def handle_add(args, engine: FaceEngine, db: Storage):
    try:
        emb = engine.get_embedding(args.img)
        record = db.add_record(args.name, emb)
        print(f"Successfully added: [{record['id']}] {record['name']}")
    except FileNotFoundError:
        print(f"Error: Image file not found at {args.img}")
        sys.exit(1)
    except ValueError:
        print("Error: No face detected in the image.")
        sys.exit(2)

def handle_list(args, db: Storage):
    records = db.get_all_records()
    
    if not records:
        print("Database is empty.")
        sys.exit(0)
        
    # [v2.0 擴充] 名稱篩選邏輯
    if args.name:
        records = [r for r in records if r["name"] == args.name]
        if not records:
            print(f"No records found for name: {args.name}.")
            sys.exit(0)

    print(f"{'ID':<4} | {'Name':<20} | {'Created At'}")
    print("-" * 50)
    for r in records:
        # 只取日期部分顯示 YYYY-MM-DD
        date_str = r['created_at'][:10]
        print(f"[{r['id']:<3}] | {r['name']:<20} | {date_str}")

def handle_recognize(args, engine: FaceEngine, db: Storage):
    records = db.get_all_records()
    if not records:
        print("Error: Database is empty. Please add faces first.")
        sys.exit(3)
        
    try:
        name, sim = engine.recognize(args.img, records)
        # [v2.0 擴充] 附加信心標籤
        label = get_confidence_label(sim)
        print(f"Recognized: {name} (Similarity: {sim:.4f}) [{label}]")
    except FileNotFoundError:
        print(f"Error: Image file not found at {args.img}")
        sys.exit(1)
    except ValueError:
        print("Error: No face detected in the image.")
        sys.exit(2)

def handle_delete(args, db: Storage):
    """
    [v2.0 新增] 處理單筆與批次刪除
    """
    deleted_count = 0
    
    if args.id:
        try:
            # 將 "1,3,5" 轉為 [1, 3, 5]
            ids_to_delete = [int(i.strip()) for i in args.id.split(',')]
            deleted_count = db.delete_by_ids(ids_to_delete)
        except ValueError:
            print("Error: Invalid ID format. Must be integers separated by commas.")
            sys.exit(4)
            
    elif args.name:
        # 將 "Nini,Aru" 轉為 ['Nini', 'Aru']
        names_to_delete = [n.strip() for n in args.name.split(',')]
        deleted_count = db.delete_by_names(names_to_delete)
        
    if deleted_count > 0:
        print(f"Deleted {deleted_count} records.")
    else:
        print("Error: Record not found for deletion.")
        sys.exit(5)

def handle_scan(args, engine: FaceEngine, db: Storage):
    """
    [v2.0 新增] 處理資料夾批次掃描
    """
    if not os.path.isdir(args.dir):
        print(f"Error: Directory not found at {args.dir}")
        sys.exit(6)

    records = db.get_all_records()
    if not records:
        print("Error: Database is empty. Please add faces first.")
        sys.exit(3)

    # 濾出有效的圖片副檔名
    valid_exts = {'.jpg', '.jpeg', '.png'}
    files = [f for f in os.listdir(args.dir) if os.path.splitext(f)[1].lower() in valid_exts]
    
    if not files:
        print(f"No valid image files found in {args.dir}")
        sys.exit(0)

    total = len(files)
    success_count = 0
    unknown_count = 0
    failed_count = 0

    print(f"Scanning directory: {args.dir}")
    print("-" * 50)
    
    for f in files:
        img_path = os.path.join(args.dir, f)
        try:
            # 例外隔離：單張失敗不會中斷迴圈
            name, sim = engine.recognize(img_path, records)
            label = get_confidence_label(sim)
            
            print(f"[{f}] Recognized: {name} (Similarity: {sim:.4f}) [{label}]")
            
            if name != "Unknown":
                success_count += 1
            else:
                unknown_count += 1
                
        except Exception as e:
            # 捕捉無人臉或檔案毀損等錯誤
            print(f"[{f}] Skipped: {str(e)}")
            failed_count += 1

    print("-" * 50)
    print("Summary:")
    print(f"Total processed : {total}")
    print(f"Recognized      : {success_count}")
    print(f"Unknown         : {unknown_count}")
    print(f"Skipped/Failed  : {failed_count}")


def main():
    parser = argparse.ArgumentParser(description="Princess-Tracker CLI v2.0 - A lightweight face recognition tool.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # v1.0 既有指令 (維持相容)
    add_parser = subparsers.add_parser("add", help="Add a new face to the database")
    add_parser.add_argument("--name", required=True, help="Name of the person")
    add_parser.add_argument("--img", required=True, help="Path to the image file")

    list_parser = subparsers.add_parser("list", help="List all registered faces")
    list_parser.add_argument("--name", required=False, help="Filter by name (Optional)")

    recognize_parser = subparsers.add_parser("recognize", help="Recognize a face in an image")
    recognize_parser.add_argument("--img", required=True, help="Path to the image file")

    # v2.0 新增指令
    delete_parser = subparsers.add_parser("delete", help="Delete faces by ID or Name")
    delete_group = delete_parser.add_mutually_exclusive_group(required=True)
    delete_group.add_argument("--id", help="Comma-separated IDs to delete (e.g., 1,3,5)")
    delete_group.add_argument("--name", help="Comma-separated names to delete (e.g., Nini,Aru)")

    scan_parser = subparsers.add_parser("scan", help="Batch scan a directory of images")
    scan_parser.add_argument("--dir", required=True, help="Path to the directory")

    args = parser.parse_args()
    
    # 延遲初始化：避免單純打 --help 或 list 時去載入厚重的 AI 模型
    db = Storage()
    
    if args.command in ["list", "delete"]:
        if args.command == "list":
            handle_list(args, db)
        elif args.command == "delete":
            handle_delete(args, db)
    else:
        # 需要用到 AI 模型的指令
        engine = FaceEngine()
        if args.command == "add":
            handle_add(args, engine, db)
        elif args.command == "recognize":
            handle_recognize(args, engine, db)
        elif args.command == "scan":
            handle_scan(args, engine, db)

if __name__ == "__main__":
    main()