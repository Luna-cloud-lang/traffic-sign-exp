import argparse
from algorithm.experiments import DATA, evaluate, new_run

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default=DATA)
    p.add_argument("--weights", default="weights/yolov8-epw.pt")
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--split", choices=["val", "test"], default="val")
    a = p.parse_args()
    print(evaluate(a.weights, a.data, a.imgsz, a.split, new_run("val"), "local"))
