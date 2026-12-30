import argparse
from pathlib import Path
from algorithm.integration import device, local_pt
from ultralytics import YOLO

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--weights", default="weights/yolov8-epw.pt")
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--conf", type=float, default=.25)
    p.add_argument("--iou", type=float, default=.45)
    p.add_argument("--imgsz", type=int, default=640)
    a = p.parse_args()
    valid = {".jpg", ".png", ".jpeg", ".webp", ".bmp"}
    files = sorted(a.source.iterdir()) if a.source.is_dir() else [a.source]
    images = [str(p.resolve()) for p in files if p.is_file() and p.suffix.lower() in valid]
    if not images:
        p.error("请选择本地静态图片或图片目录")
    yolo = YOLO(str(local_pt(a.weights)))
    for image in images:
        for r in yolo.predict(image, conf=a.conf, iou=a.iou, imgsz=a.imgsz,
                              device=device(), save=True, save_txt=True, save_conf=True, stream=True):
            print(r.path, len(r.boxes), r.save_dir)
