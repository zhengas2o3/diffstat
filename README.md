# diffstat

Parse and summarize unified diffs / `git diff` patches with visual `+`/`-` bars, file-extension breakdowns, rename/binary detection and hunk hotspot ranking. Zero dependencies.

## Install

```bash
pip install .
```

Or run without installing:

```bash
python3 -m diffstat --help
```

## Usage

### Pipe directly from `git diff`

```bash
git diff main...HEAD | diffstat summary
git diff | diffstat ext
git diff | diffstat hotspots --top 10
```

### Or inspect a `.patch` file

```bash
diffstat summary changes.patch --sort churn
diffstat summary changes.patch --json
```

## Run tests

```bash
python3 -m unittest discover -s tests
```

## License

MIT
