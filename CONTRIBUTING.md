# Contributing to Peersive

Thanks for helping. Bug reports, ideas, docs fixes and code are all welcome. Please be kind: see the [Code of Conduct](CODE_OF_CONDUCT.md).

## Before you start

- **Bugs and ideas:** open an issue using one of the templates. Search first; someone may already have asked.
- **Security problems:** do **not** open a public issue. Follow [SECURITY.md](SECURITY.md).
- **Bigger changes:** open an issue to talk it through before you write a lot of code, so your time is not wasted.

## Set up

You need Python 3.11 or newer. Node 20 or newer is only needed if you change the interface.

```bash
git clone <your fork>
cd peersive
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt

python run.py --demo --simulate --port 5077 --data-dir /tmp/peersive-dev
```

`--demo` fills 45 days of sample data and `--simulate` feeds scripted activity, so it runs on any machine without touching the OS.
Create an account on first run (anything you like, it is a throw-away folder).

Changing the interface (`web-src/`, React 18 + Vite):

```bash
cd web-src
npm ci
npm run dev        # hot reload on :5173, proxies the API to :5077
npm run build      # writes ../web, which is committed so people can run Peersive without Node
```

If you change anything in `web-src/`, **run `npm run build` and commit the updated `web/`** in the same pull request.

## Checks to run before a pull request

```bash
ruff check .                  # lint (pyflakes + syntax errors)
python -m pytest tests -q     # ~180 backend tests, about a minute
```

For interface changes also click through it. `tests/e2e/click_everything.js` is a Playwright script that clicks every control on every page and reports
JS errors, console errors and failed API calls:

```bash
npm i -g playwright
python run.py --demo --simulate --port 5077 --data-dir /tmp/e2e &   # a fresh folder: the script creates its own test account
node tests/e2e/click_everything.js
```


## Guidelines

- **Keep it local and private.** Nothing may be sent to a network service without an explicit, off-by-default setting. No analytics, no telemetry.
- **Be honest in the UI.** A prediction that does not beat its baseline must say so. Do not imply certainty the data does not support.
- **Tests with every behaviour change.** Backend logic gets a pytest; if you fix a bug, add the test that would have caught it. Use synthetic data in a throw-away database (see `tests/conftest.py`).
- **Validate input** at the API edge and return a clear message (`{"error": "..."}` with a 4xx status). Look at neighbouring routes in `server/app.py` for the pattern.
- **Small, readable functions** and short comments that explain *why*. The existing code is the style guide; match it.
- **Accessibility:** controls need a label, focus must be visible, and nothing may rely on colour alone.
- **Cross-platform:** Windows, macOS and Linux share most code. Put OS-specific code in `server/osdep.py` and guard it, so tests run everywhere.
- **Do not commit** user data, databases, keys, recovery files or build output (`dist/`, `build/`).

## Pull requests

1. Fork, make a branch (`fix-limit-rounding`, `feature-weekly-goal`).
2. Keep the change focused; unrelated clean-ups go in a separate PR.
3. Fill in the pull request template: what changed, why, how you tested it, and a screenshot for interface changes.
4. CI must pass (tests on Linux, lint, interface build). Windows and macOS jobs are informational for now, but please look at them if they fail.

Use short, plain commit messages in the imperative ("Fix limit rounding at midnight").

## Good first contributions

- Try it on **Windows or macOS** and report what does not work. Those code paths are written but have had much less testing than Linux. This is the most valuable help right now.
- More quote and story entries (original writing, or short widely quoted lines with correct attribution) in `server/wisdom.py`.
- Translations: all text lives in the React components today, so a first step would be an extraction plan.
- Screenshots, docs and typo fixes.

## Releasing (maintainers)

1. Update the version in `server/config.py` and add a section to `CHANGELOG.md`.
2. Run the tests, `npm run build`, and commit.
3. Tag: `git tag v2.7.0 && git push --tags`. The *Build Windows installer* workflow tests the program on Windows, builds it and the installer, tests the installer (install, shortcuts, uninstall), and attaches `Peersive-Setup-<version>.exe` and a portable zip to the release.
