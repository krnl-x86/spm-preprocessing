"""The 24 experiment scenarios and the variants of the event-duration study."""

# The list index is the scenario number.
SCENERY_DEFINITIONS = [
    {"path": "0-zero", "multilevel": False, "spell": False, "coalescing_repeating": False, "coalescing_hidden": False, "tf": False},
    {"path": "1-first", "multilevel": True, "spell": False, "coalescing_repeating": True, "coalescing_hidden": True, "tf": False},
    {"path": "2-second", "multilevel": True, "spell": False, "coalescing_repeating": True, "coalescing_hidden": False, "tf": False},
    {"path": "3-third", "multilevel": True, "spell": False, "coalescing_repeating": False, "coalescing_hidden": True, "tf": False},

    {"path": "4-fourth", "multilevel": True, "spell": False, "coalescing_repeating": False, "coalescing_hidden": False, "tf": False},
    {"path": "5-fifth", "multilevel": False, "spell": False, "coalescing_repeating": True, "coalescing_hidden": True, "tf": False},
    {"path": "6-sixth", "multilevel": False, "spell": False, "coalescing_repeating": True, "coalescing_hidden": False, "tf": False},
    {"path": "7-seventh", "multilevel": False, "spell": False, "coalescing_repeating": False, "coalescing_hidden": True, "tf": False},

    {"path": "8-eighth", "multilevel": True, "spell": True, "coalescing_hidden": True, "coalescing_repeating": False, "tf": False},
    {"path": "9-ninth", "multilevel": True, "spell": True, "coalescing_hidden": False, "coalescing_repeating": False, "tf": False},
    {"path": "10-tenth", "multilevel": False, "spell": True, "coalescing_hidden": True, "coalescing_repeating": False, "tf": False},
    {"path": "11-eleventh", "multilevel": False, "spell": True, "coalescing_hidden": False, "coalescing_repeating": False, "tf": False},

    {"path": "12-twelfth", "multilevel": True, "spell": False, "coalescing_repeating": True, "coalescing_hidden": True, "tf": True},
    {"path": "13-thirteenth", "multilevel": True, "spell": False, "coalescing_repeating": True, "coalescing_hidden": False, "tf": True},
    {"path": "14-fourteenth", "multilevel": True, "spell": False, "coalescing_repeating": False, "coalescing_hidden": True, "tf": True},
    {"path": "15-fifteenth", "multilevel": True, "spell": False, "coalescing_repeating": False, "coalescing_hidden": False, "tf": True},

    {"path": "16-sixteenth", "multilevel": False, "spell": False, "coalescing_repeating": True, "coalescing_hidden": True, "tf": True},
    {"path": "17-seventeenth", "multilevel": False, "spell": False, "coalescing_repeating": True, "coalescing_hidden": False, "tf": True},
    {"path": "18-eighteenth", "multilevel": False, "spell": False, "coalescing_repeating": False, "coalescing_hidden": True, "tf": True},
    {"path": "19-nineteenth", "multilevel": False, "spell": False, "coalescing_repeating": False, "coalescing_hidden": False, "tf": True},

    {"path": "20-twentieth", "multilevel": True, "spell": True, "coalescing_hidden": True, "coalescing_repeating": False, "tf": True},
    {"path": "21-twenty_first", "multilevel": True, "spell": True, "coalescing_hidden": False, "coalescing_repeating": False, "tf": True},
    {"path": "22-twenty_second", "multilevel": False, "spell": True, "coalescing_hidden": True, "coalescing_repeating": False, "tf": True},
    {"path": "23-twenty_third", "multilevel": False, "spell": True, "coalescing_hidden": False, "coalescing_repeating": False, "tf": True},
]

SCENERIES_NAMES = [s["path"] for s in SCENERY_DEFINITIONS]

# Event-duration study: the scenarios without CRPE and without TF + Multilevel.
BASE_SCENARIOS = [0, 3, 4, 7, 8, 9, 10, 11, 18, 19, 22, 23]

# F0 is the current pipeline (all 24 scenarios, written to outputs/); F1 adds the transit-event filter;
# F2 adds the :long suffix (P90) on top of F1; F2-P75 is the same with the P75, as a sensitivity check.
# ``long`` is the default long percentile of the variant (None: no suffix).
VARIANTS = {
    "F0": {"filter": None, "long": None, "scenarios": list(range(len(SCENERY_DEFINITIONS))), "root": "outputs"},
    "F1": {"filter": 10, "long": None, "scenarios": BASE_SCENARIOS, "root": "outputs/F1"},
    "F1-P5": {"filter": 5, "long": None, "scenarios": BASE_SCENARIOS, "root": "outputs/F1_P5"},
    "F1-P15": {"filter": 15, "long": None, "scenarios": BASE_SCENARIOS, "root": "outputs/F1_P15"},
    "F2": {"filter": 10, "long": 90, "scenarios": BASE_SCENARIOS, "root": "outputs/F2"},
    "F2-P75": {"filter": 10, "long": 75, "scenarios": BASE_SCENARIOS, "root": "outputs/F2_P75"},
}


def variant_scenarios(variant):
    """The scenario definitions a variant runs."""
    return [SCENERY_DEFINITIONS[i] for i in VARIANTS[variant]["scenarios"]]
