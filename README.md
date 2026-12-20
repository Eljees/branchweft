<div align="center">
  <h1><img src="assets/mark.svg" width="46" alt=""> Branchweft</h1>
  <a href="https://github.com/metraflaxtech-png/branchweft/actions/workflows/ci.yml"><img alt="Main CI" src="https://github.com/metraflaxtech-png/branchweft/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-6657c5"></a>
  <a href="#30-second-quickstart"><img alt="Python 3.10 or newer; Git required" src="https://img.shields.io/badge/Python-3.10%2B-4e527d"></a>
  <a href="https://pypi.org/project/branchweft/"><img alt="PyPI release version" src="https://img.shields.io/pypi/v/branchweft?color=6657c5"></a>
  <a href="pyproject.toml"><img alt="Zero Python runtime dependencies" src="https://img.shields.io/badge/Python_runtime_deps-0-1a7970"></a>
  <p><strong>The diff is only half the story.</strong></p>
  <a href="https://metraflaxtech-png.github.io/branchweft/"><img src="assets/hero.svg" alt="Flask's interactive commit lane: 47 final paths and 2 paths seen only in history." width="1200"></a>
  <p><a href="https://metraflaxtech-png.github.io/branchweft/"><strong>Try the Live Interactive Demo</strong></a></p>
  <p><code>pip install branchweft</code></p>
</div>

A diff tells you where a branch ended. Branchweft also shows how it got there: what was touched repeatedly, which commits touched each path, and which paths disappeared from the final comparison. Run it on a local Git checkout. It prints a colored summary and writes a single HTML report you can open offline.

| Terminal | Interactive report |
| --- | --- |
| <img src="assets/terminal-preview.svg" alt="Terminal summary showing Flask's 36 commits and two history-only paths."> | <a href="https://metraflaxtech-png.github.io/branchweft/"><img src="assets/report-preview.svg" alt="Report with a commit lane, paths filter and evidence panel."></a> |

## 30-second quickstart

You need Python 3.10+ and Git. No config, network calls, or Python runtime dependencies.

```sh
pip install branchweft
cd your-repo
branchweft                 # terminal + branchweft.html
branchweft --open          # also open the report locally
```

Prefer a direct download? Install the [v0.1.0 wheel from GitHub Releases](https://github.com/metraflaxtech-png/branchweft/releases/download/v0.1.0/branchweft-0.1.0-py3-none-any.whl).

A reproducible comparison, a JSON export, or a terminal-only view:

```sh
branchweft --base origin/main --head HEAD --html review.html
branchweft --base origin/main --json > review.json
branchweft --no-html
```

With `--json`, stdout contains only versioned JSON. In the example above, the shell creates `review.json` via `>`.

| Command | What happens on disk |
| --- | --- |
| `branchweft --json` | Writes no files. |
| `branchweft --json --html path.html` | Also writes the HTML report to `path.html`. |
| `branchweft --json --open` | Writes `branchweft.html` and tries to open it in your default browser. |

- **Commit lane:** Click a bar to see what that commit touched. Merge commits are compared with their first parent.
- **File explorer:** Search a path, filter to the final diff or history-only paths, and select a row to read its commit evidence.
- **What “history only” means:** The path was touched in the scanned commits but isn't in the final path diff. That can happen when a temporary file is added then removed, or an edit is undone. It doesn't prove why it happened.

## GitHub Actions

Generate a review artifact without commenting on the PR or sending its Git history to an outside service. Set checkout depth to 0 so Git can find the merge base. A generated artifact includes paths and commit subjects; check before sharing.

```yaml
name: Branch report
on: pull_request
permissions:
  contents: read
jobs:
  report:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          ref: ${{ github.event.pull_request.head.sha }}
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install branchweft==0.1.0
      - run: branchweft --base "$BASE_SHA" --html branch-report.html
        env:
          BASE_SHA: ${{ github.event.pull_request.base.sha }}
      - uses: actions/upload-artifact@v4
        with:
          name: branch-report
          path: branch-report.html
```

## Real demos, measured locally

| Repository / range | Commits | Final paths | History only | Median |
| --- | ---: | ---: | ---: | ---: |
| [Flask](https://github.com/pallets/flask), 3.1.1 → 3.1.3 | 36 | 47 | 2 | 39 ms |
| [Click](https://github.com/pallets/click), 8.2.1 → 8.3.1 | 70 | 85 | 2 | 54 ms |
| [Rich](https://github.com/Textualize/rich), v14.1.0 → v14.2.0 | 4 | 10 | 0 | 21 ms |

Median of five warm runs per comparison, including analysis and HTML write, on Linux x86_64, Python 3.12.16 and Git 2.56.1. Excludes clone time. See [samples](docs/benchmarks.json), [pinned commits](docs/demo-sources.json), and the [rebuild script](scripts/build_demo.py).

| Question | What Branchweft reads |
| --- | --- |
| What will I review? | Git's tree diff from the resolved base to head, with text counts and detected renames. |
| How did we get there? | Up to 120 first-parent commits by default. No blame, source upload, or working-tree changes. |
| What if history is missing or unusually large? | The report flags missing history and omits uncertain history-only totals. The default Git scan has a four-second deadline and output caps, not a speed guarantee for every repo. |

An explicit base is compared from its merge base with head when one exists. For an automatic base, the tool checks the upstream or default branch before falling back to a bounded recent window. See the [design notes](docs/design.md) for details.

## Contributing

Start with an [open good first issue](https://github.com/metraflaxtech-png/branchweft/issues?q=is%3Aopen+is%3Aissue+label%3A%22good+first+issue%22) or see the [contributor guide](CONTRIBUTING.md).

[MIT](LICENSE) · Sangram More
