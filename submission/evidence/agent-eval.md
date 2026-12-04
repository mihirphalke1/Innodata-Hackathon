# Agent evaluation

Agent: Harbor terminus-2 · attempts per task: 1 · turn limit: 50 · task containers have no network.
Trials interrupted by a provider error and rerun: 3. Each model and task keeps exactly one scored attempt; a scored attempt is never retried.

| Model | Solved | Mean reward | Partial | Failed | Broke regressions | Broke build | Errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| gemini/gemini-3.5-flash-lite | 4/5 | 0.8 | 0 | 0 | 1 | 0 | 0 |
| gemini/gemini-3.1-flash-lite | 1/5 | 0.317 | 2 | 0 | 0 | 2 | 0 |

| Task | gemini/gemini-3.5-flash-lite | gemini/gemini-3.1-flash-lite | Solve rate |
|---|---:|---:|---:|
| choice-prefix | 0.0 | 0.0 | 0.0 |
| command-aliases | 1.0 | 0.3333333333333333 | 0.5 |
| envvar-delimiter | 1.0 | 0.25 | 0.5 |
| grouped-option-help | 1.0 | 1.0 | 1.0 |
| option-relationships | 1.0 | 0.0 | 0.5 |

## Trial details

- gemini/gemini-3.1-flash-lite · choice-prefix: **broke-build** (tests could not run; Candidate source does not import: SyntaxError (regraded 0.0))
- gemini/gemini-3.1-flash-lite · command-aliases: **partial** (1/3 feature tests passed)
- gemini/gemini-3.1-flash-lite · envvar-delimiter: **partial** (1/4 feature tests passed)
- gemini/gemini-3.1-flash-lite · grouped-option-help: **solved** (3/3 feature tests passed)
- gemini/gemini-3.1-flash-lite · option-relationships: **broke-build** (tests could not run; Candidate source does not import: IndentationError (regraded 0.0))
- gemini/gemini-3.5-flash-lite · choice-prefix: **broke-regressions** (4/4 feature tests passed; broke upstream `tests/test_info_dict.py::test_parameter[Choice ParamType]`)
- gemini/gemini-3.5-flash-lite · command-aliases: **solved** (3/3 feature tests passed)
- gemini/gemini-3.5-flash-lite · envvar-delimiter: **solved** (4/4 feature tests passed)
- gemini/gemini-3.5-flash-lite · grouped-option-help: **solved** (3/3 feature tests passed)
- gemini/gemini-3.5-flash-lite · option-relationships: **solved** (4/4 feature tests passed)
