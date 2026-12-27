# Task completion matrix
| Task | Status | Evidence / reason | Next |
|---|---|---|---|
| 1 Three verdicts, no success on POST alone | COMPLETED (mocked) | test_closure.py | Live run |
| 1 Idempotency, no duplicate writes | COMPLETED (mocked) | POST sent once; rerun reads only | - |
| 1 No uncontrolled live writes, old AWB untouched | COMPLETED | No live request sent | - |
| 1 Actual live write-back | BLOCKED | TMS host unreachable from this environment | Run the script |
| 2 Consolidate reports, mark historical | COMPLETED | reports/history/ | - |
| 3 Docker build and in-container checks | BLOCKED | No Docker; registry unreachable | Handoff step 3 |
| 3 Docker configuration | IMPLEMENTED | Volume, healthcheck, env, polling off | Verify in container |
| 3 Paid hosting | NOT REQUIRED | Nothing created | - |
| 4 Integration guide | COMPLETED | Shapes checked against TestClient responses (settings config rows and eval from code) | - |
| 4 CORS allowlist | COMPLETED | main.py, test_cors | Set Vercel origin |
| 4 No secrets in frontend, no redesign | COMPLETED | frontend/ unchanged | - |
| 5 Synthetic QA set and run | COMPLETED | 75 cases; 72/75 | Three recognition gaps open |
| 5 Invalid dates coverage | COMPLETED (limited) | Sunday, vague and impossible dates, bad pincode. Specific calendar dates are not parsed by design | - |
| 5 Original 300 samples | NOT REQUIRED | You said not to ask again. Its accuracy remains unmeasured | - |
| 6 Baseline and full regression | COMPLETED | 133, then 147 passed | - |
| 7 Reports and clean ZIP | COMPLETED | reports/, ZIP | - |
