"""Evaluate a separately labeled test split; never infer metrics from training logs."""
import argparse
import hashlib
import json
from pathlib import Path
from training.dataset_audit import audit

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--weights",type=Path,default=Path("yolov8s.pt"))
    p.add_argument("--device",default="cpu")
    p.add_argument("--imgsz",type=int,default=640)
    p.add_argument("--batch",type=int,default=4)
    p.add_argument("--output",type=Path,default=Path("reports/metrics.json"))
    a=p.parse_args()
    if not a.weights.is_file(): p.error("Local trusted weights required.")
    report=audit(a.data)
    if report["errors"] or "test" not in report["splits"]: p.error("Independent test split is required and must pass audit.")
    from ultralytics import YOLO
    result=YOLO(str(a.weights)).val(data=str(a.data.resolve()),split="test",device=a.device,imgsz=a.imgsz,batch=a.batch,plots=True,workers=0,project="runs/evaluation")
    box=result.box
    scalars={"precision":float(box.mp),"recall":float(box.mr),"map50":float(box.map50),"map50_95":float(box.map)}
    scalars["f1"]=2*scalars["precision"]*scalars["recall"]/max(scalars["precision"]+scalars["recall"],1e-12)
    names=result.names
    per_class={}
    for i,class_id in enumerate(box.ap_class_index):
        name=names[int(class_id)]
        p_value,r_value,ap50,ap=map(float,box.class_result(i))
        per_class[str(name)]={"precision":p_value,"recall":r_value,"f1":2*p_value*r_value/max(p_value+r_value,1e-12),"map50":ap50,"map50_95":ap}
    output={"status":"evaluated","split":"test","checkpoint":a.weights.name,"sha256":hashlib.sha256(a.weights.read_bytes()).hexdigest(),
            "dataset":a.data.name,"test_images":report["splits"]["test"]["images"],"metrics":scalars,
            "per_class":per_class,
            "speed_ms_per_image":{k:float(v) for k,v in result.speed.items()},"plots":str(result.save_dir)}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(output,indent=2),encoding="utf8")
    print(json.dumps(output,indent=2))

if __name__=="__main__":main()
