# Lucerna

Lucerna calculates how long geographic units were in a warning state. It
compares the recorded warning scope with a construction that widens district
warnings to the parent province while holding warning times fixed.

## Run the example

Use Python 3.12 or later. A virtual environment is recommended.

    python -m pip install .
    python -m lucerna example

The example prints **3 recorded, 7 district-widened, and 9 all-widened
district-hours**. The district-widened comparison is (7 - 3) / 7, or about
**57.14%**.

The fictional province has three districts. A two-hour district warning
contributes two recorded district-hours and six widened district-hours. A
separate one-hour community warning is assigned to its parent district in both
arms. The all-widened diagnostic extends that community warning to all three
districts as well.

## Method

For each district, Lucerna clips half-open intervals to the same UTC
window and unions overlaps before counting duration. A province warning covers
all its districts. A community warning uses the parent district as an
approximation. The example gives each district a weight of one. The study uses
district shares of total registry area and measures registry-area hours.
The contrast describes the two geographic constructions under the stated
assumptions.

This checkout contains the calculation and fictional inputs. The empirical
datasets, private reproduction workflow, and qualification evidence are held
separately.

## Tests

    python -m unittest discover -s tests

- test_intervals.py covers unions, clipping, UTC month boundaries, and invalid endpoints.
- test_policies.py covers geographic rules, weights, masks, and invariants.
- test_metrics.py covers descriptive statistics and warning episodes.
- test_reference.py checks a separate endpoint-sweep algorithm against a simple time grid.
- test_cli.py checks the shipped example through the command entry point.

Seeded randomized tests use short synthetic timelines so failures are repeatable.

## License

MIT. See [LICENSE](LICENSE).

## AI assistance

OpenAI Codex assisted with writing and refactoring code, adding tests, and preparing documentation.
