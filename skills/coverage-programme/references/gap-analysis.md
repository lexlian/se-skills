# From gap to test

The gate says a group is below its goal. This file is the method for turning
the report into tests that would catch a defect, not tests that make a line
green.

## 1. Read the report correctly

Two different gaps, two different questions:

- **Uncovered lines** (`DA:12,0` in lcov): the statement never ran. Ask *what
  behaviour would make it run?*
- **Partial branches** (`BRDA:12,0,1,0`): the line ran but one outcome never
  did. Ask *which condition was never false (or never true), and what does the
  caller do in that case?*

Partial branches are the higher-value target. A line with `if (!user) return
null` is "covered" when the happy path runs, and the `null` path — the one that
crashes production — is not. Most coverage tools report line coverage that
hides this; branch coverage is why the goal has a second number.

Sort by **risk × deficit**, not by deficit alone:

1. Money, auth, authz, data loss.
2. Code that changed recently (high churn) or has had bugs.
3. Public API / request path.
4. Internal helpers, formatting, CLI output.

A 12-branch gap in a payment adapter outranks a 200-line gap in a formatter.

## 2. Classify the gap before writing anything

Every uncovered region is one of six things. The classification decides the
test, and sometimes decides that there should be no test.

| Class | How to recognise it | Response |
|---|---|---|
| **Reachable behaviour** | A normal input the tests never tried | One focused test at the public seam |
| **Error / defensive path** | `throw`, `catch`, `?? fallback`, validation | Assert the error type and the state after it; do not swallow |
| **Configuration matrix** | `if (env.DEBUG)`, feature flags, provider variants | Table-driven test over the matrix; inject config, do not mutate globals |
| **Integration seam** | Needs a server, DB, queue, filesystem, clock | Integration test with a real dependency; skip without prereq, fail loudly with the flag |
| **Dead code** | No caller, impossible condition, old branch | Delete it. A test for dead code is debt with a green tick |
| **Generated / type-only** | Codegen output, `.d.ts`, pure types | Exclude from scope; do not test |

The last two are the ones people forget. Chasing 100% forces you to write tests
for code that should not exist, which is how a suite becomes slow and a
codebase keeps its dead branches.

## 3. Write the test at the highest seam that reaches the gap

"Highest seam" means the outermost public function, route or command that a
user or caller actually uses. Testing a private helper to reach a line couples
the test to an implementation detail that will move; the coverage number goes
up and the test's value goes down.

A good test has:

- **One reason to fail.** If it asserts five unrelated things, a failure does
  not tell you what broke.
- **An observable assertion.** Return value, thrown error, emitted event,
  persisted row, HTTP response. Not "it did not throw".
- **The condition that was missing.** If the gap is the `else` of
  `if (amount > limit)`, the test must use an amount above the limit and assert
  the rejection — not just call the function again on the happy path.

### Worked example: a partial branch

```ts
// src/discount.ts — 75% branches; line 7's false path never runs
export function discountFor(customer: Customer): number {
  if (customer.tier === 'gold') return 0.2
  if (customer.tier === 'silver') return 0.1
  return 0
}
```

The uncovered outcome is not "call it again with gold". It is a customer whose
tier is neither:

```ts
it('gives no discount to a customer with no tier', () => {
  expect(discountFor({ tier: 'none', years: 0 })).toBe(0)
})
```

One test, one assertion, and it pins the default that a future `if` could
break.

### Worked example: an error path

```ts
// src/charge.ts — the catch is uncovered
export async function charge(gateway: Gateway, amount: number) {
  try {
    return await gateway.debit(amount)
  } catch (error) {
    throw new PaymentFailed('debit failed', { cause: error })
  }
}
```

```ts
it('wraps a gateway failure in PaymentFailed and keeps the cause', async () => {
  const gateway = { debit: vi.fn().mockRejectedValue(new Error('timeout')) }
  await expect(charge(gateway, 10)).rejects.toMatchObject({
    name: 'PaymentFailed',
    cause: { message: 'timeout' },
  })
})
```

The assertion is on the *contract* (the error type and the cause), not on the
implementation detail that a `try/catch` exists.

### Worked example: a configuration matrix

```ts
it.each([
  ['production', false, 1],
  ['production', true, 2],
  ['development', false, 2],
  ['development', true, 3],
])('retries %s (debug=%s) %i times', (env, debug, expected) => {
  expect(retriesFor({ env, debug })).toBe(expected)
})
```

A table is how a matrix stays readable and how a new case is one line rather
than a new test file. Inject the config; do not mutate `process.env` in a test
that another test can observe.

### Worked example: an integration seam

```ts
const enabled = process.env.REDIS_URL !== undefined
describe.skipIf(!enabled)('the cache adapter against real Redis', () => {
  it('returns the value written by another instance', async () => {
    // real client, real server, one assertion about cross-instance visibility
  })
})
```

If a flag turns the suite on in CI, a missing prerequisite must **fail
loudly**, not skip:

```ts
if (process.env.CI_CACHE_E2E === '1' && !enabled) {
  throw new Error('CI_CACHE_E2E=1 but REDIS_URL is unset')
}
```

A silent skip in the one job that was supposed to prove the integration is how
a green build lies.

## 4. Verify the flip

After adding the test, re-measure **the specific line**, not just the total:

```bash
pnpm vitest run --coverage
node scripts/coverage/coverage-gaps.mjs --group src --files 5
```

The line or branch must disappear from the gap report. If it does not, one of
these is true:

| Symptom | Cause | Fix |
|---|---|---|
| The test passes but the line is still uncovered | The test reaches a different path (mock, early return, short-circuit) | Assert the path you think you are on; remove the mock that bypasses it |
| The branch is still partial | The condition has more outcomes than you tested | Read the compiled condition; add the missing combination |
| The line never appears in lcov at all | Not executable (comment, type) or excluded | Nothing to test; confirm the scope |
| The line is reported but unreachable | Dead code, or a condition the type system makes impossible | Delete it, or prove it with a comment and a targeted ignore |
| Coverage dropped elsewhere | The new test changed shared state or the mock leaked | Isolate the fixture; check test order |

This step is the difference between "I added tests" and "I closed the gap".

## 5. Anti-patterns

Each of these raises the percentage and lowers the information:

- **Assertion-free execution.** `expect(() => fn()).not.toThrow()` on a branch
  that is supposed to reject. The line is covered; the contract is not.
- **Snapshot-only tests for logic.** A snapshot of a formatted string does not
  assert the branch that chose the format.
- **Testing private helpers.** It reaches the line and couples the test to an
  implementation that will move. Test the public behaviour that uses it.
- **Mocking the subject.** A test that mocks the function under test measures
  the mock.
- **`expect(true).toBe(true)`** or an assertion on a constant. It cannot fail.
- **Catching and ignoring.** `try { await fn() } catch {}` covers the error path
  and asserts nothing about it.
- **A blanket ignore comment.** `/* v8 ignore next */` without a reason is a
  permanent blind spot. If a line is genuinely unreachable, delete it or write
  why next to the ignore.
- **Chasing 100%.** The last few points are usually generated code, defensive
  `default:` branches and framework glue. Spend the effort on mutation testing
  or on the next risk class instead.
- **One giant integration test.** It covers many lines, fails for many reasons,
  and is slow. Prefer several focused tests plus one real end-to-end path.

## 6. When a test finds a bug

Coverage campaigns find defects because they force someone to read the branch
nobody exercised. Handle it as a deliverable, not a detour:

1. **Reproduce it in a test.** The test must fail for the right reason.
2. **File it** in the issue tracker with the failing input and the expected
   behaviour.
3. **Fix it** if it is in scope, and keep the test as the regression.
4. If the fix must wait, **encode the expectation** so the suite stays green
   and flips red when someone fixes it:

```ts
// Vitest: the test passes while the bug exists and fails when it is fixed.
it.fails('rejects a negative amount [BILL-142]', () => {
  expect(() => charge(gateway, -1)).toThrow(ValidationError)
})
```

```ts
// Jest
test.failing('rejects a negative amount [BILL-142]', () => {
  expect(() => charge(gateway, -1)).toThrow(ValidationError)
})
```

A skipped test hides the bug; `it.fails` documents it and turns the fix into a
red test that must be updated deliberately. Link the issue id in the title so
the next reader can find the context.

## 7. Effort and stopping

Rough cost per gap class, useful for planning a campaign:

| Class | Cost | Notes |
|---|---|---|
| Reachable behaviour | minutes | Usually one test per condition |
| Error path | minutes | Assert the type and the state |
| Configuration matrix | an hour | Table-driven; one case per row |
| Integration seam | hours | Real dependency, CI prerequisite, cleanup |
| Dead code | minutes | Delete, do not test |
| Generated/type-only | minutes | Exclude, do not test |

Stop a campaign when the group meets its goal, or when every remaining gap is
classified as dead, generated or genuinely unreachable — and then fix the
classification (delete or exclude), not the percentage.

Do not stop because the remaining gap is "only 2%". Check what the 2% is first;
it may be the error path that matters most.
