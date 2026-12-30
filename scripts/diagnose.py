import sys
import traceback
from pathlib import Path

def main():
    print("Python",sys.version)
    from wildlife.core import Engine, Options, EXPECTED_CLASSES, decode_image
    from PIL import Image
    engine=Engine()
    print("Checking local checkpoint and loading YOLO...")
    engine.ensure()
    print("Animal labels",sorted(set(engine.names)&set(EXPECTED_CLASSES)))
    frame=decode_image(Path(sys.argv[1]).read_bytes()) if len(sys.argv)>1 else Image.new("RGB",(416,416))
    result=engine.infer(frame,Options(device="cpu",confidence=.2,image_size=416))
    print("CPU inference completed.",result if len(sys.argv)>1 else "Blank test frame only. Animal accuracy was not tested.")

if __name__=="__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
