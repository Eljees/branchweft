# Branchweft design

A code review shows the final patch, but it can conceal discarded attempts, and it does not show which commits repeatedly touched a file. Branchweft puts both views side by side. This is an inspection tool, not a score, lint pass, or recommendation to review a particular person.

## Data flow

1. Resolve a local repository and a pair of commit objects. Choose a bounded history for a bare one-command run. Use explicit refs for reproducible demos and CI.
2. Ask Git for the final path diff and a bounded first-parent history. Keep binaries and renames explicit instead of assuming the stats are text counts.
3. Match record paths to history paths where the identity is known. A history-only row means a path appeared in the sampled history but not the final diff. It does not mean that the file was definitely reverted.
4. Build one versioned data object. The CLI prints a colored summary, can emit JSON, and normally writes an offline HTML report. The demo uses the exact same HTML template with several pinned datasets.

## Boundaries

No worktree edits, source text in the report, network lookups, hosted backend, or runtime dependencies other than Python and Git. Commit subjects, file paths, and commit IDs are shown in the report, so judge whether a report is suitable to share. If a repository is shallow, unusual, or exceeds the bounded scan, diagnostics are preferable to fabricated metrics. Treat Git paths and subjects as input data, never HTML or terminal instructions.

## Checking report zoom

Open a generated report at 200% browser zoom. In Chrome 159 on Windows, a 522-pixel-wide window left 250 CSS pixels for the report. Check that `document.documentElement.scrollWidth` equals `window.innerWidth` before and after selecting a path. The commit lane can scroll independently.

With a 143-character filename touched by 20 commits, toggle the theme, switch file filters, then search for the filename. Press Tab and Enter to open the matching file. Check that the path wraps and the last commit is reachable by scrolling the evidence list. Repeat at 320 CSS pixels.

## Done

Report output runs from a clean wheel, loads with the network disabled, supports selecting a file and historical commit, and remains usable at phone width. Tests exercise real temporary repositories (including add/revert, binary paths, renames, and option-like refs). CI checks the package on supported Python versions. Published sample timings use exact refs and explicitly label the measured host, metric, and sample size.
