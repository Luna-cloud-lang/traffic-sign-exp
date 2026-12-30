"""PyCharm 直接运行此文件，启动本地图片检测网页。"""
import argparse
from pathlib import Path
import socket


def default_port():
    """已有本地窗口运行时，给 PyCharm 的第二个进程选空闲端口。"""
    for port in range(5050, 5060):
        with socket.socket() as probe:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise SystemExit("5050 至 5059 都不可用，请用 --port 指定空闲端口。")


def main():
    parser = argparse.ArgumentParser(description="智路识标 · 图片检测")
    parser.add_argument("--port", type=int, help="本机端口，默认从 5050 起选择空闲端口")
    args = parser.parse_args()
    if args.port is None:
        args.port = default_port()
    if not 1 <= args.port <= 65535:
        parser.error("端口应在 1 到 65535 之间")
    root = Path(__file__).resolve().parent
    if not (root / "frontend/dist/index.html").is_file():
        raise SystemExit("缺少网页构建产物。首次使用源码包，请在项目根目录运行 install.bat。")
    try:
        from backend.app import create_app
        import torch
    except ModuleNotFoundError as exc:
        raise SystemExit(f"缺少依赖 {exc.name}，请先运行 install.bat 并选择项目虚拟环境。") from exc
    app = create_app()
    device = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    print("当前设备", device, flush=True)
    print(f"点击打开图片检测 http://127.0.0.1:{args.port}/#image", flush=True)
    print(f"点击查看训练记录 http://127.0.0.1:{args.port}/#models", flush=True)
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
