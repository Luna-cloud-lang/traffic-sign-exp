"""批量图片任务。单进程后台串行处理，条件变量在图片之间暂停，不阻塞 Flask 线程。"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading
from uuid import uuid4
import zipfile
import logging
from backend.detector import decode, jpeg


def save_picture(db, engine, frame, name, opt, kind):
    vis, details, ms = engine.infer(frame, **opt)
    uid = uuid4().hex
    orig, out = uid + "_src.jpg", uid + ".jpg"
    (db.media / orig).write_bytes(jpeg(frame))
    (db.media / out).write_bytes(jpeg(vis))
    return db.add(kind, opt["model"], name, orig, out, ms, 1, details, opt["conf"], opt["iou"])


class Stopped(Exception):
    pass


class Job:
    def __init__(self, kind, db, engine, opt):
        self.db, self.engine, self.opt = db, engine, opt
        self.cv = threading.Condition()
        self.id = uuid4().hex
        self.state = dict(id=self.id, kind=kind, status="queued", done=0, total=0, error="",
                          preview="", result="", targets=0)
        self.inputs = []

    def read(self):
        with self.cv:
            return self.state.copy()

    def update(self, **values):
        with self.cv:
            self.state.update(values)

    def command(self, action):
        with self.cv:
            now = self.state["status"]
            if now in ("done", "failed", "stopped", "stopping", "saving"):
                return self.read()
            if action == "pause":
                self.state["status"] = "paused"
            elif action == "resume":
                self.state["status"] = "running"
            elif action == "stop":
                self.state["status"] = "stopping"
            else:
                raise ValueError("无效控制指令")
            self.cv.notify_all()
            return self.read()

    def checkpoint(self, final=False):
        with self.cv:
            self.cv.wait_for(lambda: self.state["status"] != "paused")
            if self.state["status"] == "stopping":
                raise Stopped()
            self.state["status"] = "saving" if final else "running"

    def run(self):
        try:
            self.checkpoint()
            self.batch()
            self.update(status="done")
        except Stopped:
            self.update(status="stopped")
        except Exception as e:
            logging.exception("媒体任务失败")
            self.update(status="failed", error=str(e) if isinstance(e, ValueError) else "处理失败，请检查图片与服务日志")
        finally:
            for _, path in self.inputs:
                path.unlink(missing_ok=True)
            if self.state["status"] != "done":
                (self.db.media / (self.id + ".zip")).unlink(missing_ok=True)

    def batch(self):
        out = self.id + ".zip"
        self.update(total=len(self.inputs))
        total = 0
        with zipfile.ZipFile(self.db.media / out, "w", zipfile.ZIP_STORED) as z:
            for i, (name, file) in enumerate(self.inputs, 1):
                self.checkpoint()
                if file.stat().st_size > 25 * 1024**2:
                    raise ValueError(f"{name} 超过 25 MB")
                row = save_picture(self.db, self.engine, decode(file.read_bytes()), name, self.opt, "batch")
                z.write(self.db.media / row["result"], f"{i:03}_{Path(name).stem}.jpg")
                total += row["total"]
                self.update(done=i, preview=row["result"], targets=total)
        self.checkpoint(True)
        self.update(result=out)

class Jobs:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="media")
        self.jobs = {}

    def submit(self, task, files):
        try:
            for i, f in enumerate(files):
                name = Path(f.filename.replace(chr(92), "/")).name
                ext = Path(name).suffix.lower()
                allowed = {
                    ".png", ".jpeg", ".jpg", ".bmp", ".webp"}
                if ext not in allowed:
                    raise ValueError("不支持该文件格式")
                path = task.db.home / f"{task.id}_{i}{ext}"
                task.inputs.append((name, path))
                f.save(path)
        except Exception:
            for _, path in task.inputs:
                path.unlink(missing_ok=True)
            raise
        self.jobs[task.id] = task
        self.pool.submit(task.run)
        return task.read()
