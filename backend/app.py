"""运行 python -m backend.app。Vite 代理 /api，服务仅监听回环接口。"""
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from flask import Flask, request, jsonify, send_file, send_from_directory, abort
from werkzeug.exceptions import HTTPException
from openpyxl import Workbook
from algorithm import ROOT
from algorithm.catalog import catalog
from backend.storage import Store, DEFAULT
from backend.experiments import recent_runs
from backend.detector import Detector, decode
from backend.jobs import Jobs, Job, save_picture


def options(raw, saved):
    try:
        result = {k: float(raw.get(k, saved[k])) for k in ("conf", "iou")}
        result["imgsz"] = int(raw.get("imgsz", saved["imgsz"]))
        result["model"] = str(raw.get("model", saved["model"]))
    except (ValueError, TypeError):
        raise ValueError("参数格式错误")
    if not all(.01 <= result[k] <= 1 for k in ("conf", "iou")):
        raise ValueError("置信度和 IoU 需在 0.01 至 1 之间")
    if result["imgsz"] not in (320, 416, 512, 640, 800, 960, 1280):
        raise ValueError("不支持的输入尺寸")
    return result


def create_app(home=None, weights=None):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=512 * 1024**2, TRUSTED_HOSTS=["localhost", "127.0.0.1"])
    app.json.ensure_ascii = False
    engine = Detector(weights or ROOT / "weights")
    # 新工作区优先使用随包提供的 GTSDB 复验权重，已有用户选择保持不变。
    preferred = "gtsdb-epw-gpu.pt"
    store = Store(home or ROOT / "instance", preferred if preferred in engine.files() else None)
    jobs = Jobs()
    app.extensions.update(store=store, engine=engine, jobs=jobs)

    @app.teardown_request
    def close_uploads(_error):
        # WSGI 上传大图时可能产生落盘的临时文件。后台任务只持有已另存的副本。
        files = request.__dict__.get("files")
        if files:
            for _, upload in files.items(multi=True):
                upload.close()

    @app.before_request
    def local_only():
        origin = request.headers.get("Origin")
        if origin and urlsplit(origin).hostname not in ("127.0.0.1", "localhost"):
            abort(403)
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)

    @app.after_request
    def local_dev(response):
        # 仅允许同一主机的 Vite 开发端口访问；本地生产构建仍是同源请求。
        origin = request.headers.get("Origin")
        if origin in {f"http://{h}:{p}" for h in ("127.0.0.1", "localhost") for p in (5173,4173)}:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            response.vary.add("Origin")
        return response

    @app.errorhandler(Exception)
    def errors(err):
        if isinstance(err, HTTPException):
            return jsonify(error={413:"本次上传超过 512 MB", 404:"资源不存在", 403:"仅允许本地访问"}.get(
                err.code, "请求格式错误")), err.code
        if isinstance(err, (ValueError, FileNotFoundError, LookupError)):
            return jsonify(error=str(err)), 409 if isinstance(err, FileNotFoundError) else 400
        app.logger.exception("处理失败")
        return jsonify(error="处理失败，请查看后端日志"), 500

    @app.get("/")
    def ui():
        return send_from_directory(ROOT / "frontend/dist", "index.html")

    @app.get("/assets/<path:name>")
    def assets(name):
        return send_from_directory(ROOT / "frontend/dist/assets", name)

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", service="智路识标")

    @app.get("/api/experiments")
    def experiments():
        return jsonify(recent_runs(ROOT / "runs"))

    @app.get("/api/stats")
    def stats():
        return jsonify(store.stats())

    @app.get("/api/catalog")
    def signs():
        return jsonify(catalog())

    @app.route("/api/settings", methods=["GET", "PUT"])
    def settings():
        if request.method == "GET":
            return jsonify(store.settings())
        obj = request.get_json()
        if not isinstance(obj, dict) or obj.keys()-DEFAULT.keys():
            raise ValueError("设置字段错误")
        values = {**store.settings(), **obj}
        values.update(options(obj, values))
        if values["model"] not in engine.files() + [DEFAULT["model"], store.settings()["model"]]:
            raise ValueError("未知模型")
        if values["theme"] not in ("light", "dark") or any(
                not isinstance(values[k], str) or len(values[k]) > 64 for k in ("school", "name")):
            raise ValueError("设置值无效")
        return jsonify(store.settings(values))

    @app.get("/api/models")
    def models():
        return jsonify(engine.info())

    @app.post("/api/models/load")
    def load_model():
        name = request.get_json()["name"]
        engine.get(name, reload=True)
        return jsonify(engine.info())

    @app.post("/api/detect")
    def detect():
        opt = options(request.form, store.settings())
        engine.get(opt["model"])
        f = request.files["file"]
        frame = decode(f.read(25*1024**2+1))
        if request.form.get("kind", "image") != "image":
            raise ValueError("仅支持静态图片")
        return jsonify(save_picture(store, engine, frame, f.filename, opt, "image"))

    @app.post("/api/compare")
    def compare():
        opt = options(request.form, store.settings())
        names = [request.form["base"], request.form["epw"]]
        if names[0] == names[1]:
            raise ValueError("请分别选择原版和改进模型")
        f = request.files["file"]
        frame = decode(f.read(25*1024**2+1))
        with engine.lock:
            a, b = [engine.get(n) for n in names]
            if a[1]["variant"] != "base" or b[1]["variant"] != "EPW" or a[0].names != b[0].names:
                raise ValueError("须使用类别一致的基线和完整 EPW 权重")
            # 两边各预热一次，再对同一解码结果、同一组参数各计时一次。
            opts = [{**opt, "model":n} for n in names]
            for config in opts:
                engine.infer(frame, **config)
            return jsonify([save_picture(store, engine, frame, f.filename, cfg, "compare") for cfg in opts])

    @app.post("/api/jobs")
    def start():
        kind = request.form.get("kind")
        files = request.files.getlist("file")
        if kind != "batch" or not 1 <= len(files) <= 100:
            raise ValueError("请选择1 至 100 张图片")
        opt = options(request.form, store.settings())
        engine.get(opt["model"])
        return jsonify(jobs.submit(Job(kind, store, engine, opt), files)), 202

    @app.route("/api/jobs/<uid>", methods=["GET", "POST"])
    def job(uid):
        if uid not in jobs.jobs:
            abort(404)
        obj = jobs.jobs[uid]
        return jsonify(obj.read() if request.method == "GET" else obj.command(request.get_json()["action"]))

    @app.get("/api/media/<filename>")
    def media(filename):
        return send_from_directory(store.media, filename, conditional=True, max_age=0,
                                   as_attachment=request.args.get('download') == '1')

    def selected():
        return store.search(**{k: request.args.get(k, "") for k in ("q","category","start","end")})

    @app.get("/api/history")
    def history():
        page = max(1, request.args.get("page", 1, type=int))
        rows = selected()
        return jsonify(rows=rows[(page-1)*15:page*15], total=len(rows))

    @app.route("/api/history/<int:rid>", methods=["GET","DELETE"])
    def record(rid):
        if request.method == "GET":
            return jsonify(store.one(rid))
        store.delete(rid)
        return jsonify(deleted=rid)

    @app.get("/api/history.xlsx")
    def excel():
        book = Workbook()
        ws = book.active
        ws.title = "检测历史"
        ws.append(["编号","时间","文件","方式","模型","总目标","类别","图片数","毫秒/张","置信度阈值","IoU"])
        labels = dict(image="图片", compare="对比", batch="批量")
        for row in selected():
            ws.append([row["id"],row["created"],row["filename"],labels[row["kind"]],row["model"],
                       row["total"],"、".join(row["classes"]),row["frames"],row["ms"],row["conf"],row["iou"]])
            # 文件名和模型名等来自用户，将字符串写为纯文本单元格，防止公式注入。
            for cell in ws[ws.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
        ws.freeze_panes = "A2"
        for col in "BCDEG":
            ws.column_dimensions[col].width = 26
        buf = BytesIO()
        book.save(buf)
        buf.seek(0)
        return send_file(buf, as_attachment=True, download_name="zhilu-history.xlsx")
    return app


if __name__ == "__main__":
    import sys
    app = create_app()
    if "--init" in sys.argv:
        print("数据库已初始化")
    else:
        app.run(host="127.0.0.1", port=5050, threaded=True, debug=False)
