"""Built-in tax tables for 2027. Update these once a year.

Anyone elsewhere can type their own brackets in the app instead.

name: (brackets, deduction, credit), all yearly. Brackets are (income where the rate starts, rate).
Sources: IRS IR-2026-133 and Rev. Proc. 2026-35, SSA, California EDD 2027 Method B and rates page.
"""
TAX_TABLES = {
    "Federal 2027, single": (
        [(0, 0.10), (12_800, 0.12), (52_025, 0.22), (109_125, 0.24), (208_325, 0.32),
         (264_550, 0.35), (661_375, 0.37)], 16_600, 0),
    "Federal 2027, married": (
        [(0, 0.10), (25_600, 0.12), (104_050, 0.22), (218_250, 0.24), (416_650, 0.32),
         (529_100, 0.35), (793_650, 0.37)], 33_200, 0),
    "Federal long-term gains 2027, single": ([(0, 0), (51_050, 0.15), (563_200, 0.20)], 16_600, 0),
    "Federal long-term gains 2027, married": ([(0, 0), (102_100, 0.15), (633_600, 0.20)], 33_200, 0),
    "Early retirement withdrawal, extra 10%": ([(0, 0.10)], 0, 0),
    "Social Security 2027": ([(0, 0.062), (192_300, 0)], 0, 0),
    "Medicare 2027": ([(0, 0.0145), (200_000, 0.0235)], 0, 0),
    "California 2027, single, 1 allowance": (
        [(0, 0.011), (11_456, 0.022), (27_157, 0.044), (42_861, 0.066), (59_498, 0.088),
         (75_197, 0.1023), (384_109, 0.1133), (460_927, 0.1243), (768_213, 0.1353),
         (1_000_000, 0.1463)], 5_900, 173.80),
    "California SDI 2027": ([(0, 0.014)], 0, 0),
}


def read_brackets(text):
    """Turn "0: 10%; 12000: 12%" into [(0, 0.10), (12000, 0.12)]."""
    steps = []
    for part in filter(None, (p.strip() for p in (text or "").replace("\n", ";").split(";"))):
        try:
            start, rate = part.split(":")
            steps.append((float(start.replace(",", "").replace("$", "")), float(rate.strip(" %")) / 100))
        except ValueError:
            raise ValueError(f'I can\'t read "{part}". Write brackets like 0: 2%; 10000: 4%') from None
    return sorted(steps)
