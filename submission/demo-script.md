# TaskFoundry walkthrough

Target length is 120 seconds. Start with Docker running and TaskFoundry open on the browser workbench. The walkthrough uses a real seed 42 run. If the recording skips the wait for local and container trials, label the cut so the video does not imply a two-minute build.

| Time | On screen | Narration |
| --- | --- | --- |
| 0:00–0:15 | Show the workbench header, pinned baseline, batch seed and validation options. | “To evaluate coding agents on new features, a benchmark team needs tests that reject tempting mistakes. TaskFoundry generates five different feature tasks from one verified Click 8.5.1 commit.” |
| 0:15–0:32 | Enter seed 42, choose **Local pytest + Harbor**, and select **Build and validate**. Show the five generated task rows. | “The seed selects behavior policies. Each recipe reads the repository and generates an instruction, a reference patch, and tests. These tasks cover help formatting, option relationships, command dispatch, type conversion, and environment parsing.” |
| 0:32–0:53 | Select **Unique choice abbreviations**. Open **Requirements** and point out exact-match priority and how the task handles ambiguous input. | “Here we ask Click to accept unique prefixes. An exact value keeps priority, and ambiguous input must fail clearly. The task states what the agent needs to implement through Click’s public API.” |
| 0:53–1:20 | Open **Validation**. Show the Harbor NOP and Oracle rows, full upstream regression counts, and both behavior mutations. Open **Verifier log** briefly. | “Harbor runs the verifier against an unchanged checkout and the reference solution. NOP earns zero because the feature tests fail while regressions pass. Oracle earns one. The local mutation checks also reject a patch that picks the first ambiguous match.” |
| 1:20–1:43 | Open **Package**, show the baseline metadata and test manifests, then download the task or batch ZIP. | “Each package includes the same commit hash, the Docker environment, and exact feature and regression test lists. The batch download bundles the packages, the reports, and the logs so a judge can reproduce the run.” |
| 1:43–2:00 | Show the completed task list and briefly open the downloaded batch. | “This prototype supports five feature families on the pinned Click release. Run any package in Harbor or generate the same batch again from the seed.” |

For a CLI verification during Q&A, use the commands in the [project README](../README.md). The [seed 42 sample archive](taskfoundry-seed-42.zip) is the fallback if the live environment cannot start.
