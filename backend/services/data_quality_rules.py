
MISSING_MARKERS = {
    "",
    "na",
    "n/a",
    "null",
    "none",
    "nan",
    "..",
}


def is_missing(value: str) -> bool:
    return value.strip().casefold() in MISSING_MARKERS
