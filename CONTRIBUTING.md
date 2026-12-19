# Contributing

Python 3.10+ and Git are enough for local use. No project dependencies are needed.

```sh
git clone https://github.com/metraflaxtech-png/branchweft
cd branchweft
python -m pip install -e .
python -m unittest discover -s tests -v
branchweft --html /tmp/branchweft-local.html
```

For an analysis change, add a test with a tiny temporary repository. For a report change, check a narrow viewport and keyboard navigation. Keep reports offline and do not interpolate path names, commit subjects, or other Git-provided data as HTML.

See the [starter issues](https://github.com/metraflaxtech-png/branchweft/issues?q=is%3Aopen+is%3Aissue+label%3A%22good+first+issue%22).
