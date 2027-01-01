# PR review rubric

Read by the advisory *CI · AI PR review* workflow. `README.md` holds the rules of the app.
Report higher tiers first.

## 1. Data integrity (highest priority)
- Nothing can lose or silently overwrite a logged feed or mood.
- Migrations are forward-only and never edited once released; they are safe on existing data.
- Only mood start times are stored, so moods can never overlap.

## 2. Domain correctness
- A day runs from 00:00 to 00:00 in the household time zone, including 23 and 25 hour days.
- The daily total counts exactly the feeds of that day; a mood running at midnight carries over.
- Both phones converge: a stale screen must not overwrite a newer edit with unchanged values.

## 3. Exposure
- There is deliberately no authentication. Do not report its absence.
- Report anything that widens exposure: CORS headers, state changes on GET, new outbound calls.
- No real data or secrets committed: the repository is public.

## 4. Engineering hygiene
- New behaviour has tests; `docs/openapi.json` and `web/src/schema.d.ts` match the API.
- Workflow changes keep least-privilege permissions and pinned third-party actions.

## What NOT to report
Style, anything CI enforces, speculation you cannot show in the code, praise, pre-existing problems.

## Output format
The final message is posted as written:

```
## PR review (advisory)

**Verdict:** <No findings | N findings>

### <Tier name>
- **<file>:<line>** — <what is wrong, how you verified it, one-line fix>
```
