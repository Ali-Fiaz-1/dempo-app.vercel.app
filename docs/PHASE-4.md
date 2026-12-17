# Phase 4 – Intelligence, reports and production

## Part 4.1 – Efficiency score (done 17 Dec 2026)

Requirements: SCOR-01 to SCOR-08, Annex B.3.

### How a day is scored

For one employee on one working day (leave, holidays and weekly offs are not scored):

| Part | Formula |
|---|---|
| Attendance | 100 × minutes present inside the shift / scheduled shift minutes, at most 100 |
| Active time | 100 × Working minutes / (present minutes − break allowance), at most 100 |
| Posture | 100 × Good minutes / (Good + Bad). Uncertain minutes are left out |
| Tasks | 100 × tasks done on time / tasks due that day. No task due: left out |

Score = Σ(weight × part) / Σ(weights of the parts that are included), one decimal. Worked example 90/80/70/100 with
25/35/15/25 gives 86.0 (`test_worked_example_from_annex_b`).

- **No camera data** that day (field duty, no seat zone): Active time and Posture are left out, the weights re-balance,
  and the camera coverage shows 0 % (SCOR-08).
- **Live and final** (SCOR-05): during the shift, attendance is measured against the shift minutes so far and only
  tasks already due count. A live score is recomputed when it is older than 60 seconds. One hour after the shift end it
  is marked Final.
- **Breakdown** (SCOR-04): each part's value, weight and points (the points add up to the score exactly), plus reasons
  such as "late 22 min", "idle 48 min", "bad posture 41 min", "1 of 2 tasks on time". The employee and their manager
  both see it.
- **Branch score** (SCOR-03): the average of that day's employee scores; people on leave or holiday have no score, so
  they are not counted.
- **Rankings** (SCOR-06): top 10 and bottom 10 for a day, week or month, per branch (managers) or company-wide.
- **Bands and low performers** (SCOR-07): Excellent ≥ 85, Good ≥ 70, Needs improvement ≥ 50, Low below; low performer
  below 70. All editable.
- **Goal progress**: a monthly goal score (default 80). Progress = month average / goal.

### Score rules (SCOR-02)

Settings → Scoring. The Super Admin sets weights (total 100), bands, the low-performer limit and the goal, and picks the
date they apply from. Saved scores keep the rule they were made with; **Recalculate** re-scores a date range (at most 3
months) with the rule valid on each day. Both actions are audit-logged (`score_rule_saved`, `scores_recalculated`).
Changing the weights in the old weights form also makes a rule from today.

### Code

| Where | What |
|---|---|
| `backend/app/services/scoring.py` | The formulas, live/final, rules by date, recalculate |
| `backend/app/api/routes/scores.py` | `/scores`, `/scores/me`, `/scores/employee/{id}`, `/scores/rankings`, `/scores/goals`, `/scores/me/goal`, `/score-rules`, `/scores/recalculate` |
| `backend/app/models/score.py` | `score_rules`, `daily_scores` (migration 0011) |
| `app/lib/features/scores/` | Scores page (rankings, daily scores, goal progress, my score), breakdown dialog, Scoring settings tab, dashboard cards |
| `backend/tests/test_scores.py` | 12 tests, including the hand check of a breakdown |

Scores are computed when someone asks for them and then stored, so no background job is needed on Vercel.
