# Requirement matrix

| Requirement | Code | Test | Status |
|---|---|---|---|
| TMS operations | app/tms.py | test_tms | Fake only; paths not checked against live docs |
| Rate limit, retry, 429, pagination | app/tms.py | test_tms | Done, fake only |
| Unknown-write reconciliation | app/reconcile.py | test_safety | Done; field names assumed |
| Consent before writes, STOP | app/agent.py, nlu.py | test_agent, test_safety | Done |
| Four languages | nlu.py, replies.py | test_safety (partial) | Templates need native review |
| LLM interpretation | llm.py, nlu.py | test_llm, test_safety | Intent fallback only; no generated replies or LLM extraction |
| One reminder | agent.remind_due | test_safety | Done |
| Restart safety | db.py | test_safety | Done; eval conversations still need the key again (in memory) |
| Eval endpoints | main.py | test_api | Done, fake TMS |
| Ops and metrics | main.py, ops.html | test_api | Done; UI not tried in a browser |
| Customer chat | chat.html | test_api (API only) | UI not tried in a browser |
| BYOK | llm.py, settings.py | test_llm | Mocked; applies to webhook/polling conversations of TMS_TENANT |
| Webhook / polling intake | main.py, intake.py | test_api | Done; list shape assumed |
| PII masking | nlu.mask | test_safety | Numbers and emails only |
| 300-sample evaluation | scripts/evaluate_samples.py | - | Not rerun after this round |
| Deployment | Dockerfile | - | Not built or deployed |
