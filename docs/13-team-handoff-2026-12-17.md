# Team handoff · 18 December 2026

> Archived plan. Use the [current assignment and patch order](21-team-handoff.md) for the 23 December review.

The combined source is a local review copy. The assignment follows [the project plan](10-project-management.md). The backend and the companion files must be tested together. No single issue contains a complete application.

## Responsibilities

| Owner | Review scope |
|---|---|
| Zhannur Meirambek | Factory assumptions, order schema, SimPy, the manager interface, Three.js workshop, requirements, architecture, statistical tests, figures and interpretation |
| Ayazhan Orynbasar | API, PostgreSQL, stage history, emulator, synthetic data, B1 and B2, experiment runner, Docker Compose, verification and project plan |
| Both | Review the trained model and data attribution, agree on requirements, check the results and prepare the article, report and defense |

Zhannur coordinates the fitted model and operation-duration adapter used by the twin. Ayazhan coordinates the separate synthetic dataset. The active model predicts operation times. The current manager estimate uses the [P80 of 200 full-order schedules](17-catalog-planning.md). The date is conditional on the [reference workshop](../REFERENCE-FORECAST-RU.md). The ML dataset generator leaves the fitted weights unchanged.

## Review sequence

1. Check the issue number, scope and assignee in YouTrack. The branch convention is `DIP-N-short-name`. The review patches start at the backend draft commit `6bcd07f7c677dd6e7881078e8ba6c6406889a084`. Applying them directly to an unrelated version of main may lose required API files.
2. Review each task separately with its dependencies. The shop profile, domain schema and duration model support the scheduling layer. The stage interface and the manager screens must be present together. The runner calls the statistics module. Separate patches can be reviewed in any order, but a complete integration check requires all dependencies.
3. Have the other participant review each change against its acceptance criteria. Keep incomplete work open. Record a link only for the actual reviewed pull request. The assignment of a task does not establish exclusive authorship of shared material.

## Evidence and limits

The [experiment guide](../experiments/README.md) covers the emulator, order generator, paired comparison and separate training splits. The [study report](14-experiment-results.md) documents the failed on-time hypothesis, shared source assumptions and equipment mismatch. The [container checks](15-docker-verification.md) cover a complete deployment. The Windows inspector retains its local history, while Docker serves a read-only evaluation at `/ml/`.

The workshop scene is a visualization of recorded stages. It does not connect to equipment. The published configuration supports a limited wooden-chair process. Other categories, individual photo permissions and accuracy on real complete orders still need verification. The original repeated-run and confidence-interval requirements require a documented scope decision.
