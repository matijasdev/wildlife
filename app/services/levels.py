LEVEL_THRESHOLDS = [
    0,
    70,
    170,
    310,
    490,
    730,
    1050,
    1470,
    1960,
    2520,
    3220,
    4020,
    4920,
    5920,
    7020,
    8220,
    9520,
    10920,
    12420,
    14020,
    15720,
    17520,
    19420,
    21420,
    23520,
    25720,
    28020,
    30420,
    32920,
    35520,
    38220,
    41020,
    43920,
    46920,
    50020,
    53220,
    56520,
    59920,
    63420,
    67020,
    70720,
    74520,
    78420,
    82420,
    86520,
    90720,
    95020,
    99420,
    103920,
    108520
]

for level in range(51, 101):
    LEVEL_THRESHOLDS.append(
        LEVEL_THRESHOLDS[-1] + 800 + (level - 12) * 100
    )


def get_level_info(score):

    level = 1


    for index, threshold in enumerate(LEVEL_THRESHOLDS):

        if score >= threshold:

            level = index + 1


    floor = LEVEL_THRESHOLDS[level - 1]


    if level < len(LEVEL_THRESHOLDS):

        next_level = LEVEL_THRESHOLDS[level]

        span = next_level - floor

        percent = max(
            0,
            (score - floor) / span * 100
        )

    else:

        next_level = None

        span = 0

        percent = 100


    return {
        "level": level,
        "score": score,
        "into_level": max(score - floor, 0),
        "level_span": span,
        "next_level_score": next_level,
        "percent": round(percent)
    }
