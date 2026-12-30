"""Measure actual end-to-end model inference latency on your local machine."""
import argparse
import statistics
import time
from pathlib import Path
from wildlife.core import decode_image, Options, Engine
p=argparse.ArgumentParser()
p.add_argument("image",type=Path);p.add_argument("--device",choices=["auto","cpu","cuda:0"],default="auto")
p.add_argument("--iterations",type=int,default=10)
a=p.parse_args()
if a.iterations<1:p.error("Iterations must be positive")
image=decode_image(a.image.read_bytes());model=Engine();opts=Options(device=a.device)
model.infer(image,opts); times=[]
for _ in range(a.iterations):
    t=time.perf_counter();model.infer(image,opts);times.append((time.perf_counter()-t)*1000)
print({"device":model.device,"iterations":len(times),"median_latency_ms":statistics.median(times),"mean_latency_ms":statistics.mean(times),"serial_estimated_fps":1000/statistics.mean(times)})
