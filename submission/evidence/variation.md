# TaskFoundry variation evidence

- Pinned Click commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- Task families: 5; policy variants: 17; possible five-task batches: 384
- Variants passing baseline, reference and mutation gates: 17/17; mutants caught: 34/34
- Cross-policy pairs where variant B's tests reject variant A's reference solution: 44/44
- Every variant's reference passes its own tests: True
- Seed sweep 0–4095: 384 distinct batches observed

Rows are reference solutions; columns are the hidden feature tests of each variant. Cells show failing feature tests out of the total. `0/n` on the diagonal is required; a nonzero count off the diagonal shows that the two variants demand different behavior.

## grouped-option-help

- V1: alphabetical=True, options_last=False
- V2: alphabetical=True, options_last=True
- V3: alphabetical=False, options_last=False
- V4: alphabetical=False, options_last=True

| Solution \ Tests | V1 | V2 | V3 | V4 |
|---|---|---|---|---|
| V1 | 0/3 | 1/3 | 1/3 | 2/3 |
| V2 | 1/3 | 0/3 | 2/3 | 1/3 |
| V3 | 1/3 | 2/3 | 0/3 | 1/3 |
| V4 | 2/3 | 1/3 | 1/3 | 0/3 |

## option-relationships

- V1: relation=at_most_one
- V2: relation=all_or_none
- V3: relation=exactly_one
- V4: relation=at_least_one

| Solution \ Tests | V1 | V2 | V3 | V4 |
|---|---|---|---|---|
| V1 | 0/4 | 4/4 | 4/4 | 4/4 |
| V2 | 4/4 | 0/4 | 3/4 | 3/4 |
| V3 | 3/4 | 3/4 | 0/4 | 3/4 |
| V4 | 3/4 | 3/4 | 3/4 | 0/4 |

## command-aliases

- V1: discoverable=True
- V2: discoverable=False

| Solution \ Tests | V1 | V2 |
|---|---|---|
| V1 | 0/3 | 1/3 |
| V2 | 1/3 | 0/3 |

## choice-prefix

- V1: minimum=2
- V2: minimum=3
- V3: minimum=4

| Solution \ Tests | V1 | V2 | V3 |
|---|---|---|---|
| V1 | 0/4 | 1/4 | 1/4 |
| V2 | 1/4 | 0/4 | 1/4 |
| V3 | 2/4 | 2/4 | 0/4 |

## envvar-delimiter

- V1: keep_empty=True, strip_fields=False
- V2: keep_empty=True, strip_fields=True
- V3: keep_empty=False, strip_fields=False
- V4: keep_empty=False, strip_fields=True

| Solution \ Tests | V1 | V2 | V3 | V4 |
|---|---|---|---|---|
| V1 | 0/4 | 1/4 | 1/4 | 1/4 |
| V2 | 1/4 | 0/4 | 1/4 | 1/4 |
| V3 | 1/4 | 1/4 | 0/4 | 1/4 |
| V4 | 1/4 | 1/4 | 1/4 | 0/4 |
