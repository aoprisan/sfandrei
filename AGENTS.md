# Repository Guidelines

## Project Structure

The root Blood package simulates a power plant. Start at `main.blood`. Site logic lives in `site.blood`, battery activation in `act.blood`, and control room messaging in `desk.blood`. Read `docs/adr/` before changing delivery or recovery behavior.

`ui/` contains plain HTML, CSS, and JavaScript with no build step. Keep `ui/demo.js` in sync with JSON changes in `panel.blood` and `traffic.blood`. Regenerate model outputs with `model/train.py`. Each of `usturoi/` and `taram/` has its own package, lockfile, README, and justfile.

## Build and Local Development

Run these commands from the repository root.

- `just setup` installs Blood 0.0.28. Preserve compiler and library pins during unrelated work.
- `just fetch` downloads dependencies. Then run `blood build sfandrei.main -o sfandrei` to build the executable.
- `just show` starts the local plant and prints dashboard links. Install Mosquitto and nats-server first. Press Ctrl-C to stop.

## Coding Style and Safety

Indent Blood code with four spaces. Use `snake_case` for functions and variables and `PascalCase` for types. Check unfamiliar syntax with `blood guide TOPIC`. Avoid FFI and `unsafe`.

Keep battery orders off NATS. Only a battery report or a human decision can resolve an uncertain order. Never log payloads, passwords, or `NATS_URL`. Render network data with `textContent`.

## Testing

Place Blood tests beside their modules in `*_tests.blood` files. Use descriptive names such as `test "a late answer leaves the current order unchanged"`. Run `just test` for unit tests and `just ci` after edits to fetch, check, and test.

For changes beyond pure logic, run `just night` for end-to-end testing and `just storm 45` for 45 seconds of random process failures. Add new failure scenarios to `tools/storm.py`.

Run package checks from the affected directory.

- In `usturoi/`, run `just ci` and `just orders`. Add `just trials` for trial or model changes.
- In `taram/`, run `just ci` and `just realm`.
- For the admin pages in `operator/` and `taram/web/`, run `just admin` from the root.

## Commits and Pull Requests

Follow the short, imperative subjects in Git history, such as “Move to Blood 0.0.28”. Explain why the change matters in the body. In pull requests, summarize behavior changes, link relevant issues or ADRs, list checks run, and include screenshots for visible UI changes.
