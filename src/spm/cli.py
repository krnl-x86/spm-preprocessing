"""The ``spm`` command line interface."""
import argparse

from . import __version__, pipeline
from .sceneries import VARIANTS, variant_scenarios


def _add_common(parser):
    parser.add_argument("-co", "--course", type=int, required=True, help="Course number (e.g. 2060)")
    parser.add_argument("-act", "--activity", type=int, required=True, help="Activity number")
    parser.add_argument("--variant", choices=sorted(VARIANTS), default="F0",
                        help="F0: current pipeline, 24 scenarios in outputs/; "
                             "F1: transit-event filter at P10, 12 base scenarios in outputs/F1/; "
                             "F1-P5/F1-P15: the filter at P5/P15, in outputs/F1_P5/ and outputs/F1_P15/; "
                             "F2: F1 plus the :long suffix at P90, in outputs/F2/; "
                             "F2-P75: the same at P75, in outputs/F2_P75/ (default: F0)")


def _add_duration(parser):
    parser.add_argument("--filter-percentile", type=float, default=None,
                        help="F1/F2: drop events below this percentile of their action "
                             "(default: the variant's, 10 in F1 and F2, 5 in F1-P5, 15 in F1-P15)")
    parser.add_argument("--long-percentile", type=float, default=None,
                        help="F2/F2-P75: add :long to events above this percentile of their action "
                             "(default: the variant's, 90 in F2 and 75 in F2-P75)")
    parser.add_argument("--outlier-k", type=float, default=1.5, help="Outlier fence Q3 + k*IQR (default: 1.5)")
    parser.add_argument("--outlier-scale", choices=["log", "linear"], default="log",
                        help="Scale of the outlier fence (default: log)")
    parser.add_argument("--min-user-occurrences", type=int, default=5,
                        help="Occurrences of an action for a student-level threshold (default: 5)")


def _duration_options(args):
    return {"outlier_k": args.outlier_k, "outlier_scale": args.outlier_scale,
            "min_user_occurrences": args.min_user_occurrences}


def _filter_percentile(args):
    return pipeline._variant_filter(args.variant, args.filter_percentile)


def _long_percentile(args):
    return pipeline._variant_long(args.variant, args.long_percentile)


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
    _add_duration(p_pipe)

    p_simp = sub.add_parser("simplify", help="Turn raw logs into simplified sequences (JSON)")
    _add_common(p_simp)
    p_simp.add_argument("-id", "--assignment-id", type=int, default=None,
                        help="Moodle assignment ID (default: derived from course/activity)")
    p_simp.add_argument("--logs", type=str, default=None, help="Logs CSV (default: from data/raw)")
    p_simp.add_argument("--grades", type=str, default=None, help="Grades CSV (default: from data/raw)")
    p_simp.add_argument("--quiz", type=str, default=None, help="Quiz list CSV (default: from data/raw)")
    p_simp.add_argument("--mapping", type=str, default=None, help="Event mapping CSV (default: from data/raw)")
    p_simp.add_argument("--out-dir", type=str, default=None, help="Output root (default: from the variant)")
    p_simp.add_argument("--split-grade", action="store_true", help="Also write _high/_low grade groups")
    _add_duration(p_simp)

    p_mine = sub.add_parser("mine", help="Mine frequent patterns (PrefixSpan)")
    _add_common(p_mine)
    p_mine.add_argument("-ms", "--minsup", type=float, default=0.08, help="Minimum support fraction (default: 0.08)")
    p_mine.add_argument("--use-split", action="store_true", help="Also process _high/_low grade groups")
    p_mine.add_argument("--sceneries-dir", type=str, default=None, help="Input root (default: from the variant)")
    p_mine.add_argument("--out-dir", type=str, default=None, help="Output root (default: from the variant)")

    p_met = sub.add_parser("metrics", help="Compute metrics and summary reports")
    _add_common(p_met)
    p_met.add_argument("-ms", "--minsup", type=float, default=0.08, help="Minimum support fraction (default: 0.08)")
    p_met.add_argument("-ts", "--total-sequences", type=float, default=None,
                       help="Sequences counted as 100%% support (default: derived from course/activity)")
    p_met.add_argument("--use-split", action="store_true", help="Also process _high/_low grade groups")
    p_met.add_argument("--sceneries-dir", type=str, default=None, help="Sequences root (default: from the variant)")
    p_met.add_argument("--mining-dir", type=str, default=None, help="Mining results root (default: from the variant)")
    p_met.add_argument("--out-dir", type=str, default=None, help="Output root (default: from the variant)")

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    dirs = pipeline.variant_dirs(args.variant)
    scenarios = variant_scenarios(args.variant)

    if args.command == "pipeline":
        pipeline.run_pipeline(
            args.course, args.activity, args.assignment_id,
            minsup=args.minsup, total_sequences=args.total_sequences, use_split=args.use_split,
            variant=args.variant, filter_percentile=args.filter_percentile,
            long_percentile=args.long_percentile, duration_options=_duration_options(args),
        )
    elif args.command == "simplify":
        pipeline.run_simplification(
            args.course, args.activity, args.assignment_id,
            logs=args.logs, grades=args.grades, quiz=args.quiz, mapping=args.mapping,
            out_dir=args.out_dir or dirs["sceneries"], split_grade=args.split_grade, scenarios=scenarios,
            filter_percentile=_filter_percentile(args), long_percentile=_long_percentile(args),
            duration_options=_duration_options(args),
        )
    elif args.command == "mine":
        pipeline.run_mining(
            args.course, args.activity,
            minsup=args.minsup, use_split=args.use_split, scenarios=scenarios,
            sceneries_dir=args.sceneries_dir or dirs["sceneries"], out_dir=args.out_dir or dirs["mining"],
        )
    elif args.command == "metrics":
        pipeline.run_metrics(
            args.course, args.activity,
            minsup=args.minsup, total_sequences=args.total_sequences, use_split=args.use_split,
            scenarios=scenarios, sceneries_dir=args.sceneries_dir or dirs["sceneries"],
            mining_dir=args.mining_dir or dirs["mining"], out_dir=args.out_dir or dirs["results"],
        )


if __name__ == "__main__":
    main()
