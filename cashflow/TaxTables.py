"""Tax withheld from pay in 2027. Update these once a year.

name: (brackets, deduction, credit), all yearly. Brackets are (income where the rate starts, rate).
Sources: IRS IR-2026-133, SSA, California EDD 2027 Method B and rates page.
"""
TAX_TABLES = {
    "Federal 2027, single": (
        [(0, 0.10), (12_800, 0.12), (52_025, 0.22), (109_125, 0.24), (208_325, 0.32),
         (264_550, 0.35), (661_375, 0.37)], 16_600, 0),
    "Federal 2027, married": (
        [(0, 0.10), (25_600, 0.12), (104_050, 0.22), (218_250, 0.24), (416_650, 0.32),
         (529_100, 0.35), (793_650, 0.37)], 33_200, 0),
    "Social Security 2027": ([(0, 0.062), (192_300, 0)], 0, 0),
    "Medicare 2027": ([(0, 0.0145), (200_000, 0.0235)], 0, 0),
    "California 2027, single, 1 allowance": (
        [(0, 0.011), (11_456, 0.022), (27_157, 0.044), (42_861, 0.066), (59_498, 0.088),
         (75_197, 0.1023), (384_109, 0.1133), (460_927, 0.1243), (768_213, 0.1353),
         (1_000_000, 0.1463)], 5_900, 173.80),
    "California SDI 2027": ([(0, 0.014)], 0, 0),
}
