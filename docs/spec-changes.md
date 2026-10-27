# Spec changes

Decisions Matt made after the spec was written. These override the spec.

| Date | Area | Change |
| --- | --- | --- |
| 2026-10-26 | Forecast slide | 3 days (day, high, low, rain/snow chance) instead of 7 days plus a 12-hour chart. Uses the 16×16 weather icons; the 7×7 small forecast icons (asset #34) are no longer needed. |
| 2026-10-26 | Weather now slide | No clock on this slide. |
| 2026-10-26 | Large text | Bigger text gets more detail, not just bigger blocks. Large digits are hand-drawn at 10, 15 and 20 pixels tall (`pixel/font.py`, `BIG`) instead of scaling the 3×5 font. Letters, and sizes without a hand-drawn set, still scale the 3×5 font. |
| 2026-10-26 | Rotation | Slides stay up longer: 30 seconds by default, adjustable from 30 to 120 (spec said 12, from 6 to 30). |
| 2026-10-26 | Layout | A dark 2-pixel border around the whole display. Slides draw on a 60×50 inner canvas (`slides.place`). Only the red stale-data frame and its "!" badge may use the border. |
