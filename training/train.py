"""Train with a local licensed YOLO dataset and trusted local checkpoint."""
import argparse
from pathlib import Path
from training.dataset_audit import audit

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--weights",type=Path,default=Path("yolov8s.pt"))
    p.add_argument("--epochs",type=int,default=50)
    p.add_argument("--batch",type=int,default=4)
    p.add_argument("--imgsz",type=int,default=640)
    p.add_argument("--device",default="cpu")
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--patience",type=int,default=15)
    p.add_argument("--lr0",type=float,default=.001)
    p.add_argument("--amp",action="store_true")
    p.add_argument("--resume",action="store_true")
    a=p.parse_args()
    if not a.weights.is_file(): p.error("Provide a trusted local checkpoint.")
    report=audit(a.data)
    if report["errors"] or not {"train","val"}<=report["splits"].keys(): p.error("Dataset audit failed or train/val split missing. Run dataset_audit first.")
    from ultralytics import YOLO
    try:
        YOLO(str(a.weights)).train(data=str(a.data.resolve()),epochs=a.epochs,batch=a.batch,imgsz=a.imgsz,device=a.device,
             seed=a.seed,patience=a.patience,lr0=a.lr0,amp=a.amp,resume=a.resume,workers=0,project="runs/training")
    except RuntimeError as exc:
        if "out of memory" in str(exc).lower(): p.error("GPU out of memory: reduce batch/image size or use --device cpu.")
        raise

if __name__=="__main__": main()
