# 0009: Seeing it flow

**Problem.** The control room's page shows how things stand, but not how they get there: which library does what, which son is alive, what is on its way.

**Decision.** A second page, `/flow`, served by the same program with the same key and the same two accounts (ADR 0007).

- **Every shape that moves is a message that was really sent.** The panel hears it over MQTT and numbers it. The page asks for what came after the last number, twice a second, and shows it a second late, so that nothing jumps.
- **What is refused is shown too**, with a red cross at the door that refused it.
- **Readings are thinned out** to one each second for each meter. Decisions and orders never are, unless 400 newer messages came before the page asked.
- **The sons say themselves how they are**, every two seconds under `andrei/vitals/`: their life, how the last one ended, what waits. The father hands the first two on to them. They are retained, so a page that just opened knows them at once, and the last will says when a son is gone.
- **An admin can start an actor over**, through `desk` with a request of its own. It touches no journal and no battery. Crashing, killing and hanging parts on purpose works only with `HAUNTED=1`.
- **The book of earlier runs** is a bucket of NATS JetStream that `desk` writes and the page reads. Nobody decides anything by it, strigoi's journal is what counts. Without JetStream there is no book, and everything else goes on.
- **Whoever wants no motion gets none.** With "reduce motion" the ways light up instead.
- **The same page runs on the web with a made-up plant**, `ui/demo.js`, and says so. The program never serves that file.

**What is left.**

- The page shows what the MQTT server passed on. What was lost before that, it cannot know.
- Every page that is open asks for itself. It is meant for a few people, not for a wall of screens.
- If `desk` dies just as a run ends, the next life writes it into the book. If several runs of a site end while it is away, only the last one gets in.

**Checked by** `panel_tests.blood`, by `tools/night.sh`, and by eye in Chromium: dark, light, on the width of a phone, and without motion.
