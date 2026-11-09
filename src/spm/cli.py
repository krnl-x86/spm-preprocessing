"""The ``spm`` command line interface."""
import argparse

from . import __version__, pipeline


def _add_common(parser):
    parser.add_argument("-co", "--course", type=int, required=True, help="Course number (e.g. 2060)")
    parser.add_argument("-act", "--activity", type=int, required=True, help="Activity number")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="spm",
        description="Sequential pattern mining over Moodle logs: simplification, "
                    "mining (PrefixSpan) and per-scenario metrics.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_pipe = sub.add_parser("pipeline", help="Run simplify, mine and metrics in sequence")
    _add_common(p_pipe)
    p_pipe.add_argument("-id", "--assignment-id", type=int, default=None,
                        help="Moodle assignment ID (default: derived from course/activity)")
    p_pipe.add_argument("-ms", "--minsup", type=float, default=0.08, help="Minimum support fraction (default: 0.08)")
    p_pipe.add_argument("-ts", "--total-sequences", type=float, default=None,
                        help="Sequences counted as 100%% support (default: derived from course/activity)")
    p_pipe.add_argument("--use-split", action="store_true", help="Also process _high/_low grade groups")

    p_simp = sub.add_parser("simplify", help="Turn raw logs into simplified sequences (JSON)")
    _add_common(p_simp)
    p_simp.add_argument("-id", "--assignment-id", type=int, default=None,
                        help="Moodle assignment ID (default: derived from course/activity)")
    p_simp.add_argument("--logs", type=str, default=None, help="Logs CSV (default: from data/raw)")
    p_simp.add_argument("--grades", type=str, default=None, help="Grades CSV (default: from data/raw)")
    p_simp.add_argument("--quiz", type=str, default=None, help="Quiz list CSV (default: from data/raw)")
    p_simp.add_argument("--mapping", type=str, default=None, help="Event mapping CSV (default: from data/raw)")
    p_simp.add_argument("--out-dir", type=str, default="outputs/sceneries", help="Output root")
    p_simp.add_argument("--split-grade", action="store_true", help="Also write _high/_low grade groups")

    p_mine = sub.add_parser("mine", help="Mine frequent patterns (PrefixSpan)")
    _add_common(p_mine)
    p_mine.add_argument("-ms", "--minsup", type=float, default=0.08, help="Minimum support fraction (default: 0.08)")
    p_mine.add_argument("--use-split", action="store_true", help="Also process _high/_low grade groups")
    p_mine.add_argument("--sceneries-dir", type=str, default="outputs/sceneries", help="Input root")
    p_mine.add_argument("--out-dir", type=str, default="outputs/mining_results", help="Output root")

    p_met = sub.add_parser("metrics", help="Compute metrics and summary reports")
    _add_common(p_met)
    p_met.add_argument("-ms", "--minsup", type=float, default=0.08, help="Minimum support fraction (default: 0.08)")
    p_met.add_argument("-ts", "--total-sequences", type=float, default=None,
                       help="Sequences counted as 100%% support (default: derived from course/activity)")
    p_met.add_argument("--use-split", action="store_true", help="Also process _high/_low grade groups")
    p_met.add_argument("--sceneries-dir", type=str, default="outputs/sceneries", help="Sequences root")
    p_met.add_argument("--mining-dir", type=str, default="outputs/mining_results", help="Mining results root")
    p_met.add_argument("--out-dir", type=str, default="outputs/results", help="Output root")

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.command == "pipeline":
        pipeline.run_pipeline(
            args.course, args.activity, args.assignment_id,
            minsup=args.minsup, total_sequences=args.total_sequences, use_split=args.use_split,
        )
    elif args.command == "simplify":
        pipeline.run_simplification(
            args.course, args.activity, args.assignment_id,
            logs=args.logs, grades=args.grades, quiz=args.quiz, mapping=args.mapping,
            out_dir=args.out_dir, split_grade=args.split_grade,
        )
    elif args.command == "mine":
        pipeline.run_mining(
            args.course, args.activity,
            minsup=args.minsup, use_split=args.use_split,
            sceneries_dir=args.sceneries_dir, out_dir=args.out_dir,
        )
    elif args.command == "metrics":
        pipeline.run_metrics(
            args.course, args.activity,
            minsup=args.minsup, total_sequences=args.total_sequences, use_split=args.use_split,
            sceneries_dir=args.sceneries_dir, mining_dir=args.mining_dir, out_dir=args.out_dir,
        )


if __name__ == "__main__":
    main()
