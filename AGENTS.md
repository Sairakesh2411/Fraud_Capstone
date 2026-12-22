# Agent Notes

- Setup: `python3 -m venv .venv`, then `.venv/bin/pip install -r requirements.txt` and `.venv/bin/pip install -e . --no-deps`.
- Verification: run `.venv/bin/pytest` and `.venv/bin/ruff check src tests scripts`.
- The system must never add automatic refunds, account freezes, final fraud verdicts, or write-capable banking evidence tools.
- Preserve the human approval gate and append-only audit behavior.
- Default local operation must remain deterministic and offline-safe; external LLM use is opt-in through `FRAUDCAPSTONE_ENABLE_LLM=true`.
- Synthetic demo API keys are for local development only and must be overridden in shared environments.
