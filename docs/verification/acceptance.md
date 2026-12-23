# Manager walkthrough · NFR-02

**Status: pending independent participants.** This form is for a live usability check. Automated tests and the authors' own walkthroughs do not count as participant results.

## Setup

Use an isolated local demo instance with the reference profile selected. Do not use the team's saved orders or a production database. Check that the site and API are healthy. Recruit three people unfamiliar with the interface. Obtain their permission to record elapsed time and task outcomes only. Identify them as A, B and C. Remove personal details from notes.

## Participant prompt

> A customer wants seven identical oval dining tables. Each table is 2,000 mm long, 700 mm high and 600 mm deep. Use solid wood, a painted finish and a minimum drying hold of 24 hours. Each table has four seats and an extendable design. All materials are available. Use your assigned demo alias and a requested date 60 days from today. Find the recommended completion date and confirm the order for that date.

Read only the prompt before starting. Start the clock when the participant sees the order form. Stop at successful confirmation. Count distinct screens visited before confirmation, including any return to an earlier screen as a new visit. Record any help, validation errors and abandoned attempts. Keep failed and delayed attempts in the record. Check the saved order against the prompt afterwards.

| Participant | Time in seconds | Screens | Confirmed P80 | Correct order | Assistance | Notes |
|---|---:|---:|---|---|---|---|
| A | | | | | | |
| B | | | | | | |
| C | | | | | | |

The target for each participant is a correct order confirmed unaided in under 180 seconds and at most five screens. Report each observation. A sample of three people provides a formative check only.

## Separate regression checks

The following can be performed after the timed task. They do not alter the usability result.

- Switch between a wardrobe, kitchen and dining table. Verify independent parameter sets and photo reference attribution.
- Select a future material date. Verify the first work segment follows the latest material release and the opening calendar.
- With two confirmed orders, report one available workstation on the first. Check that an overlapping assignment on the other order is rejected and that each saved stage persists after reload.
- Inspect the 3D calculated route and the reported view. A planned resource assignment must not be presented as a staff report.
- On the study page choose the 95% high-disruption scenario and check the matched example against the corresponding row of the evidence table.
