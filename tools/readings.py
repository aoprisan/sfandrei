#!/usr/bin/env python3
"""Made-up readings of a site for so many days, as `sfandrei record` writes them: 300 kW, and 80 more from 12 to 13 o'clock. For the night."""
import datetime
import random
import sys

dice, at = random.Random(1), datetime.datetime(2026, 11, 2, tzinfo=datetime.timezone.utc)
print("time,load,temperature,cloud")
for i in range(int(sys.argv[1]) * 24 * 4):
    t = at + datetime.timedelta(minutes=15 * i)
    print(f"{t:%Y-%m-%dT%H:%M:%SZ},{300 + 80 * (t.hour == 12) + dice.gauss(0, 5):.3f},{dice.gauss(8, 5):.1f},{dice.random():.2f}")
