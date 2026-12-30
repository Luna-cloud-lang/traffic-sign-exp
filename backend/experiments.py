"""只读本地训练曲线，不允许页面提交命令或打开任意路径。"""
import csv
import math
import yaml


def recent_runs(folder, limit=12):
    if not folder.exists():
        return []
    result = []
    allowed = {"base","e","p","w","ep","ew","pw","epw"}
    for path in sorted(folder.glob("*/*/results.csv"), key=lambda p:p.stat().st_mtime, reverse=True):
        if path.parent.name not in allowed or not path.resolve().is_relative_to(folder.resolve()):
            continue
        try:
            args = yaml.safe_load(path.with_name("args.yaml").read_text("utf-8"))
            with path.open(encoding="utf-8-sig", newline="") as file:
                records = list(csv.DictReader(file, skipinitialspace=True))
            curve = {}
            for row in records:
                # 训练中 CSV 最后一行可能尚未写完，仅展示完整轮次。
                if not row.get("metrics/mAP50-95(B)") or not row.get("lr/pg2"):
                    continue
                try:
                    epoch = int(row["epoch"])
                    metrics = [float(row[k]) for k in ("train/box_loss","metrics/precision(B)",
                               "metrics/recall(B)","metrics/mAP50(B)","metrics/mAP50-95(B)")]
                    float(row["lr/pg2"])
                except (KeyError, TypeError, ValueError):
                    continue
                if epoch > 0 and all(map(math.isfinite, metrics)):
                    curve[epoch] = metrics
            if curve and int(args["epochs"]) > 0:
                # 不根据文件修改时间猜测进程是否存活。复验报告写入后才标注已复验。
                result.append(dict(run=path.parent.parent.name, model=path.parent.name.upper(),
                                   done=max(curve), plan=int(args["epochs"]),
                                   size=int(args["imgsz"]), device=str(args["device"]),
                                   values=curve[max(curve)], curve=curve,
                                   evaluated=path.with_name("metrics.json").is_file()))
        except (ValueError, TypeError, KeyError, OSError, csv.Error, yaml.YAMLError):
            continue
        if len(result) >= limit:
            break
    return result
