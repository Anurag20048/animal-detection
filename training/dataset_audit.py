"""Validate a local YOLO dataset without modifying any files."""
from __future__ import annotations
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from PIL import Image

EXT={".jpg",".jpeg",".png",".bmp",".webp"}

def audit(config:Path):
    import yaml
    config=config.resolve()
    data=yaml.safe_load(config.read_text(encoding="utf8"))
    root=Path(data.get("path",config.parent))
    if not root.is_absolute(): root=config.parent/root
    names=data.get("names",{})
    names={int(k):str(v) for k,v in names.items()} if isinstance(names,dict) else dict(enumerate(names))
    errors=[]; warnings=[]; splits={}; hashes=defaultdict(list)
    for split in ("train","val","test"):
        if not data.get(split):
            warnings.append(f"{split}: no split configured")
            continue
        paths=data[split] if isinstance(data[split],list) else [data[split]]
        images=set()
        for path in paths:
            p=Path(path)
            if not p.is_absolute(): p=root/p
            if p.is_dir(): images.update(f.resolve() for f in p.rglob("*") if f.suffix.lower() in EXT)
            elif p.is_file() and p.suffix==".txt":
                for line in p.read_text(encoding="utf8").splitlines():
                    if line.strip():
                        f=Path(line.strip()); f=f if f.is_absolute() else p.parent/f
                        images.add(f.resolve())
            elif p.is_file() and p.suffix.lower() in EXT: images.add(p.resolve())
            else: errors.append(f"{split}: missing or unsupported path {p}")
        counts=Counter(); missing=0; empty=0
        for image in sorted(images):
            try:
                with Image.open(image) as im: im.verify()
                hashes[hashlib.sha256(image.read_bytes()).hexdigest()].append((split,str(image)))
            except Exception as exc:
                errors.append(f"{split}: invalid image {image}: {type(exc).__name__}")
                continue
            parts=list(image.parts)
            if "images" not in parts:
                errors.append(f"{split}: cannot map image to labels directory: {image}"); continue
            parts[len(parts)-1-parts[::-1].index("images")]="labels"
            label=Path(*parts).with_suffix(".txt")
            if not label.is_file():
                missing+=1; errors.append(f"{split}: missing label {label}"); continue
            lines=label.read_text(encoding="utf8").splitlines()
            if not any(line.strip() for line in lines): empty+=1
            for line_no,line in enumerate(lines,1):
                if not line.strip(): continue
                try:
                    raw,x,y,w,h=line.split()
                    cid=int(raw); x,y,w,h=map(float,(x,y,w,h))
                    if cid not in names or not (0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1 and x-w/2>=-1e-6 and x+w/2<=1+1e-6 and y-h/2>=-1e-6 and y+h/2<=1+1e-6): raise ValueError()
                    counts[names[cid]]+=1
                except ValueError: errors.append(f"{label}:{line_no}: invalid detection label")
        splits[split]={"images":len(images),"missing_labels":missing,"empty_labels":empty,"instances":{name:counts[name] for name in names.values()}}
        if not images: errors.append(f"{split}: no images")
    duplicate_sets=[]
    for copies in hashes.values():
        if len(copies)>1:
            duplicate_sets.append(copies)
            if len(set(x[0] for x in copies))>1: errors.append(f"Exact duplicate across splits: {copies}")
    warnings.append("Exact SHA-256 duplicates checked. Near-duplicates and related video frames require source-group review before splitting.")
    return {"config":str(config),"classes":names,"splits":splits,"duplicate_sets":duplicate_sets,"errors":errors,"warnings":warnings}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("--output",type=Path,default=Path("reports/dataset_audit.json"));a=p.parse_args()
    result=audit(a.data);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(f"Report: {a.output}; errors={len(result['errors'])}; warnings={len(result['warnings'])}")
    raise SystemExit(bool(result["errors"]))
