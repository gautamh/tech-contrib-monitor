# Progress Log

This log tracks the progress of development work.

## Session: 2025-11-02

**Objective:** Update Playwright tests to ensure they are comprehensive and robust.

**Progress:**

*   Reviewed existing tests in `tests/features.spec.ts`.
*   Added a test suite for the "Individual Contributions" tab.
*   Fixed a bug in the test suite where the button name was incorrect.
*   Added a test for the expand and collapse functionality in the "Individual Contributions" tab.

## Session: 2026-01-31

**Objective:** Update contribution clustering logic to reduce cluster span.

**Progress:**
*   Updated `scripts/format_data.py` to implement chaining clustering logic: contributions are grouped if they are within 30 days of the previous contribution in the cluster.
*   Updated `scripts/tests/test_format_data.py` with new test cases and realistic test data to verify the chaining logic.
*   Verified changes with automated tests.

**Future Work:**

*   Add tests for the remaining UI elements.
*   Explore options for mocking data to make tests more reliable.

## Session: 2026-12-19

**Objective:** Investigate missing post-September 2026 PAC contributions and post-Summer 2025 executive clusters, and fix underlying data pipeline and formatting bugs.

**Progress:**

*   Confirmed via FEC `/reports/` that the September 2026 PAC cutoff is upstream FEC Schedule B processing lag (Oct–Nov 2026 `12G`/`30G` filings have been submitted by the PACs but are not yet indexed in processed Schedule B).
*   Fast-forwarded local `master` to `origin/master`.
*   Updated `scripts/fetch_data.py` to use FEC keyset pagination (`last_indexes`), pass `two_year_transaction_period` on Schedule A queries (eliminating 504 timeouts), incrementally merge `pac_contributions.json` by `transaction_id`, expand the 2026 Google/Alphabet executive list, and query `Alphabet`/`YouTube`/`DeepMind` employer aliases.
*   Updated `scripts/format_data.py` to fix Meta's PAC ID (`C00502906`), add `normalize_employer`, and canonicalize executive name aliases.
*   Expanded unit tests in `scripts/tests/test_fetch_data.py` and `scripts/tests/test_format_data.py` (34/34 passing), refreshed data via the live pipeline (2,451 PAC donations from Jan 2023–Sep 2026; 14 clusters with 3+ execs including June 2026 Google clusters and Nov–Dec 2025 *Rounds for Senate*), fixed offline locator scoping in `tests/features.spec.ts` (7/7 Playwright tests passing), built the static site, and verified the running site locally in the browser with zero console or network errors.