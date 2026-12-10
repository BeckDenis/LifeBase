# LifeBase product vision

This document records how the author sees the product: who uses it, how, and where it is going. Product answers often decide technical choices (data model, sign-in, deployment), so they are collected early and kept here. Technical rules live in [CLAUDE.md](../CLAUDE.md); the project map is in [ARCHITECTURE.md](ARCHITECTURE.md).

No personal data here: no names, accounts, addresses or real training data. Describe people by role ("the author", "family members", "friends").

## How this document is used

- Before each roadmap stage, Claude reviews the open questions, adds new ones the stage raises, and asks the author the ones that are due.
- Each question says what it affects and the stage by which it needs an answer.
- When the author answers, the answer moves to "Decisions" (with the date), and CLAUDE.md, ARCHITECTURE.md or the roadmap are updated in the same PR if the answer changes them.
- An answer can change later: update the decision and note what changed and why.

## Vision

*To be written from the author's answers.*

## Decisions

*None yet.*

## Open questions

### Users and access (needed by stage 3)

1. **Who uses the portal and how many people?** Will the circle grow, and could strangers ever use it? *Affects:* allow-list versus registration, invitation flow, scaling assumptions.
2. **One circle or several?** Is there one shared watchlist for everybody, or separate circles (for example family and friends) with their own lists? *Affects:* a `groups` table now (cheap) versus a costly change later; what "shared" means everywhere.
3. **Does everyone have a Google account?** Anyone who would prefer Telegram or has neither? *Affects:* which sign-in comes first; whether another method is needed.
4. **Who manages users?** Is a script run by the author enough, or is an admin page needed (add, disable, change role)? *Affects:* an admin role and admin endpoints.

### Purpose and usage (needed by stage 4)

5. **Portfolio or daily tool, and in what balance?** Should visitors be able to try a public demo? *Affects:* demo sign-in mode, how much polish versus speed, where the demo runs.
6. **Main device and conditions.** Phone in the gym? Is the connection there reliable? Must sets be logged offline? *Affects:* client-generated IDs (UUID) versus database integers, sync design, PWA offline scope.
7. **Look and feel.** Any apps whose style you like? Dark theme? Your own brand (name, colors, logo)? *Affects:* the UI library and design system chosen in stage 4.
8. **Languages.** Only English and Russian, or more later? *Affects:* little now, but confirms the i18n setup.

### Deployment (needed by stage 5)

9. **Budget and location.** Acceptable monthly cost (server, domain, paid APIs)? A domain name idea? Which countries do users live in? *Affects:* VPS provider and region, availability of Google and Telegram, legal requirements for storing personal data.
10. **Reliability.** How bad is an hour of downtime? How much recent data is acceptable to lose? *Affects:* backup frequency, monitoring and alerts.

### Watchlist (needed by stage 6)

11. **Meaning of the shared status.** If one person watched a title and another did not, what is its status? Who may edit or delete titles? Can users see each other's ratings? *Affects:* the shared versus per-user split in the data model.
12. **Current data.** In what form is the existing list kept (spreadsheet, another app's export)? *Affects:* import script, fields that must exist in the model.

### Workouts (needed by stage 7)

13. **Types of training.** Strength only, or also cardio, running, stretching (distance, pace, heart rate)? Does every user follow a program in the same format? *Affects:* set and exercise model, statistics.
14. **Exercises.** A shared exercise catalog or free-text names? *Affects:* reliable per-exercise statistics and charts.
15. **Sharing.** Should users ever see each other's workouts (compare progress, a coach)? *Affects:* the strict per-user isolation model.
16. **Reminders.** Notifications ("workout today", "log your weight")? Through the browser, Telegram or not at all? *Affects:* a scheduler on the server, web push (limited on iOS).

### Later (needed by stage 9 and after)

17. **Assistant.** Which tasks matter most? Telegram, the Claude connector, or both? Monthly budget for the Claude API? *Affects:* assistant design and costs.
18. **New sections.** Which ones are likely (notes, books, habits, finances, health)? How sensitive is the data? *Affects:* modular navigation, per-user enabled sections, extra protection for sensitive data.
19. **Others running their own copy.** Should other people be able to self-host LifeBase? *Affects:* setup documentation, configurability, license.
