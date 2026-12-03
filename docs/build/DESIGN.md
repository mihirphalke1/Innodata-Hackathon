# TaskFoundry design

## Audience and workflow

The primary user is an evaluation engineer reviewing a task batch before handing it to an AI coding benchmark. The user needs to verify the repository snapshot, find the test that catches a realistic wrong implementation, and obtain the exact package and evidence. A hackathon judge should be able to complete the same workflow locally with a keyboard and a narrow viewport.

1. Open the workbench and confirm `pallets/click`, the release tag, and the base commit. Start with **Build and validate**.
2. Follow the server-reported stage and actual completed tasks. When the first task becomes inspectable, open it. Keep the user's selection across subsequent updates.
3. Read the task instruction. In **Validation**, compare the unchanged baseline, the reference implementation, and the deliberate behavior mutations. Open a requirement-linked test or log to see why a run passed or failed.
4. Inspect the package file structure and download the selected task or the available batch. The downloaded manifest carries the actual validation status, exact base commit and recorded outcomes.

## Workbench hierarchy

- Header carries **TaskFoundry**, one navigation landmark if navigation exists, and live repository provenance. Show the abbreviated SHA visually only if the full SHA is available in the page or evidence. Use selectable monospace type for the complete hash, with safe wrapping on mobile.
- Main heading is **Build a task batch**. Supporting sentence is “Generate five Click feature tasks and inspect the tests that qualify them for Harbor.” Place **Build and validate** next to or immediately below this heading and move the primary action naturally to a full-width row on small screens.
- An inline live status reports server-observed stage transitions. A count represents completed task outputs or completed validations only when counted from the backend. Give each count an explicit noun. An indeterminate indicator may accompany actual pending work.
- The main split view uses a task list and one inspector. In **Tasks**, rows show their unique feature title, working area, and real status. If the backend publishes the planned titles before generation, identify those rows as planned and disable selection until there is evidence to inspect. If it publishes tasks only after construction, use a single contextual empty state until then.
- The inspector heading is the selected task title. Its sections are **Requirements**, **Validation**, and **Package**. Use ordinary buttons or links with the selected state expressed in text or semantics. If implementing true tabs, implement the complete keyboard tab pattern with tabpanel labelling and arrow navigation. Requirements show public instruction. Package shows actual produced files and a download action. Validation puts the small outcome table first, then test and log disclosures.
- A desktop log or diff may use an inset code surface. The overall page stays light. Offer raw text through an existing download or log link when available. Each download names its scope, for example **Download task** and **Download batch**. The latter stays with the batch summary and applies to the entire batch.

## Evidence language

Use a status word with each color and icon. Distinguish **Local pytest** and **Harbor 0.25.x** in headings or table rows. The expected outcome for an unchanged checkout is that feature tests fail and upstream tests pass. Present **Expected feature failure** at baseline when both observations are known. For local reference validation, show real feature and regression counts together with their sources. For Harbor, label **NOP** and **Oracle** explicitly and show recorded decimal rewards only when the actual framework returned them. A missing reward is **Unavailable**, **Pending**, or **Environment error**, according to the observed state.

Mutations are deliberately wrong implementations. Render each with the violated rule and the linked test name, plus **Caught**, **Survived**, or **Invalid run**. A collection or environment error is an invalid run. A local verifier outcome and a Harbor outcome can disagree and remain visible simultaneously. Batch-level summaries should say what has actually qualified, such as “5 packages generated · 5 local checks passed · Harbor validation pending.” Scope **Download batch** to the artifact actually present and retain the evidence level in the export.

| State | Display and recovery |
|---|---|
| Initial | “Build a batch to inspect its requirements, test evidence, and package files.” Render a genuine starting state with configured provenance. |
| Running | Stage and completed-task count from the server. The primary button reads **Building and validating…** and is disabled while that job is active. Keep task results inspectable as they become available. |
| Task verified | Show the attained validation level and linked evidence. Preserve a record of the baseline test failures because expected failures prove that the verifier detects missing behavior. |
| Task rejected | Show the failed stage and the affected test if available. Preserve evidence and keep other tasks inspectable. |
| Harbor unavailable | Show the observed prerequisite or execution failure and its direct evidence. Keep real local reports usable. Display Harbor rewards only for runs that produced a reward. |
| Batch failure | State the observed failure, keep any available results, and restore the real **Build and validate** action when a new run can start. |
| Transport interrupted | Report “Couldn’t refresh this run.” Use a real retry or continue polling the existing run with bounded backoff. |

## Visual and responsive system

Use a warm paper canvas (`#f7f6f1`), off-white working surfaces, dark ink (`#142a27`), and one pine accent (`#145647`). Use rules and spacing to separate task rows and evidence, with a fine border on the main inspector. Use monospace only for code, commits, filenames, and rewards. Headlines should be editorial and compact, with a readable system sans fallback. Use at least 4.5:1 contrast for normal text including status labels. Keep explanatory copy beside the specific action or result it clarifies.

At wide widths, allocate roughly one third to task navigation and two thirds to evidence. Below about 760px, stack the list and inspector in document order. Selecting a row on a narrow screen can scroll to the inspector if user intent is explicit and browser focus remains predictable. Make status text and download controls wrap. Contain any horizontal scroller within a log or source region and provide an accessible name where a focusable scrolling region is needed. Body layout must fit 360px without horizontal scrolling.

## Acceptance checks

- Start a fresh batch by keyboard. Focus remains visible and predictable as the action disables, updates and re-enables. Status announces stage changes politely once, and an actionable failure appears in text.
- Navigate between all five generated tasks with standard controls. Verify selection stays stable after polling, outcomes and instructions change with selection, and expanded rows remain attached to the correct task.
- Demonstrate one real expected baseline failure, one passing reference behavior, and one linked wrong implementation. Inspect a real log and verify displayed counts and test names match its evidence.
- In a local-only environment, verify that the UI communicates the reason Harbor evidence is missing and displays rewards only for executed Harbor runs. Verify download packaging and manifest provenance independently.
- At 360px and a desktop width, inspect task navigation, long commit hashes, logs, and export controls. The page remains usable at 200% zoom, controls have visible focus, statuses have text labels, and motion respects the reduced-motion setting.
