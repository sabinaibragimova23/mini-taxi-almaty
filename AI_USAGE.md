# AI usage

We used Claude (Anthropic) while working on MiniTaxi Almaty.

| What we used it for | What we did ourselves |
|---|---|
| Help writing code for our features (Python, SQL, JavaScript) and pytest tests | All ideas were ours: which features to build and how they work. We read the code, changed and fixed parts of it ourselves and merged it with pull requests. |
| First versions of some pages (price popup, saved places, footer) | We changed the design several times before it went into main. |
| Explaining errors, migrations and git commands | We fixed merge conflicts ourselves and checked that an old taxi.db still works after each change. |
| Help with wording of the reports and README | We checked that every fact and link is true and is in this repo. |

How we checked AI code: we ran all pytest tests (112 pass), checked the constraints in DB Browser
(docs/constraints_demo.sql) and tried every feature on the site with the demo accounts.
