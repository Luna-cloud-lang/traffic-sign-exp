from algorithm.experiments import VARIANTS, new_run, options, train_one

if __name__ == "__main__":
    parser = options()
    parser.add_argument("--variant", choices=VARIANTS, default="epw")
    args = parser.parse_args()
    print(train_one(args.variant, args, new_run("train")))
