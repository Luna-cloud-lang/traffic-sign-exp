"""本地权重受信目录与推理锁。严禁将任意网络上传的 pickle 交给 torch.load。"""
import threading
import time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from algorithm.catalog import cn, CODES


def decode(data):
    if not data or len(data) > 25 * 1024**2:
        raise ValueError("单张图片须在 25 MB 以内")
    a = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if a is None or a.shape[0]*a.shape[1] > 32000000:
        raise ValueError("无法读取图片或超过 3200 万像素")
    return a


def jpeg(frame):
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise ValueError("图片编码失败")
    return buf.tobytes()


def paint(frame, details):
    if not details:
        return frame.copy()
    im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    pen = ImageDraw.Draw(im)
    size = max(14, min(32, im.width // 55))
    font = None
    for path in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
                 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if Path(path).exists():
            font = ImageFont.truetype(path, size)
            break
    for d in details:
        x, y, x2, y2 = d["box"]
        label = f"{d['name'] if font else d['code']} {d['score']:.1%}"
        color = "#00685b"
        pen.rectangle([x, y, x2, y2], outline="#23e8bd", width=max(2, size // 6))
        w = int(pen.textlength(label, font=font)) + 10
        sy = max(0, y - size - 10)
        sx = max(0, min(x, im.width-w))
        pen.rectangle((sx, sy, sx+w, sy+size+10), fill=color)
        pen.text((sx+5, sy+2), label, font=font, fill="white")
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


class Detector:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.models = {}

    def files(self):
        return sorted(p.name for p in self.folder.glob("*.pt")
                      if p.is_file() and p.resolve().parent == self.folder)

    def info(self):
        import torch
        with self.lock:
            files = [{"name":n, "mb":round((self.folder/n).stat().st_size/1048576, 2),
                      "loaded":n in self.models, **(self.models[n][1] if n in self.models else {})}
                     for n in self.files()]
        return dict(files=files, device=torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")

    def get(self, name, reload=False):
        with self.lock:
            if name not in self.files():
                raise FileNotFoundError("未找到权重。请按 README.txt 训练，将可信 .pt 放入 weights 后加载。")
            path = self.folder / name
            if name not in self.models or reload or path.stat().st_mtime_ns != self.models[name][2]:
                from algorithm.integration import local_pt
                from ultralytics import YOLO
                try:
                    y = YOLO(str(local_pt(path)), task="detect")
                    if y.task != "detect":
                        raise ValueError("仅支持目标检测模型")
                    if list(y.names.values()) != CODES:
                        raise ValueError("类别顺序与 GTSDB 不一致，请使用本项目的训练权重")
                    config = y.model.yaml
                    flags = ("E" if any(m.__class__.__name__ == "C2f_EMA" for m in y.model.modules()) else "")
                    flags += "P" if len(y.model.stride) == 4 else ""
                    flags += "W" if config.get("wiou") else ""
                    info = dict(epochs=y.ckpt.get('train_args', {}).get('epochs'), params=sum(p.numel() for p in y.model.parameters()),
                                classes=len(y.names), variant=flags or "base",
                                stride=[int(s) for s in y.model.stride])
                    # 至多保留两个模型，避免切换多组实验时显存持续增长。
                    if len(self.models) >= 2 and name not in self.models:
                        self.models.pop(next(iter(self.models)))
                    self.models[name] = (y, info, path.stat().st_mtime_ns)
                except ValueError:
                    self.models.pop(name, None)
                    raise
                except Exception as e:
                    self.models.pop(name, None)
                    raise ValueError("权重加载失败，请检查文件、任务和 Ultralytics 版本") from e
            return self.models[name]

    def infer(self, frame, model, conf, iou, imgsz):
        from algorithm.integration import device
        with self.lock:
            y, _, _ = self.get(model)
            start = time.perf_counter()
            r = y.predict(frame, conf=conf, iou=iou, imgsz=imgsz, device=device(),
                          verbose=False, save=False)[0]
            data = r.boxes.data.detach().cpu().tolist()
            ms = (time.perf_counter() - start)*1000
        details = []
        for *coords, score, cls in data:
            code = str(r.names[int(cls)])
            details.append(dict(code=code, name=cn(code), score=score, box=list(map(round, coords))))
        return paint(frame, details), details, ms
