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

## Run the hromada example

    python -m lucerna hromada-example

The four-hour window has three disjoint pieces. Raion 1 contains hromada A
and remainder B, each with area weight 1. Raion 2 is C with weight 2.

| Construction | A hours | B hours | C hours | Area-unit-hours |
| --- | ---: | ---: | ---: | ---: |
| Fine recorded | 4 | 3 | 1 | 9 |
| Fine district-widened | 4 | 3 | 3 | 13 |

The duplicated hromada warning runs from hour −1 to 2 and contributes two
direct hours to A in both constructions. The raion 1 warning runs from hour
1 to 3 and the oblast warning runs from hour 3 to 5. Clipping and unioning
count each covered hour once. With the same records and parent weights,
legacy coarsening gives 10 recorded and 14 district-widened area-unit-hours.

## Method

For each district, Lucerna clips half-open intervals to the same UTC
window and unions overlaps before counting duration. A province warning covers
all its districts. Legacy calculations use a community's parent district as an
approximation. The original example gives each district a weight of one. The study uses
district shares of total registry area and measures registry-area hours.
The contrast describes the two geographic constructions under the stated
assumptions.

Fine mode takes a complete partition of each district into disjoint pieces.
It uses a resolved hromada piece in both constructions, widens raion
warnings to the oblast in the district-widened construction, and covers
the entire oblast for oblast warnings. It requires a resolved footprint
in the record's parent district for each overlapping hromada warning.
Callers supply vetted partitions and weights that preserve each district's
total area weight.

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

## Run a local dataset

Lucerna 0.9 includes a desktop window and a command-line calculator.
Both use a versioned JSON dataset profile and a local CSV containing
alert records. In the offline Windows bundle, open the desktop launcher
or run the console launcher with the bundled dataset. From installed
source code, use these commands.

    python -m lucerna gui --data data/dataset_profile.json
    python -m lucerna compare --data data/dataset_profile.json
    python -m lucerna compare --data data/dataset_profile.json --method legacy

Use hromada resolution for the default comparison. Set the start and end
within the profile's supported interval. Dates are UTC midnight and the
end is exclusive. Use the tests to check the synthetic example and the
documented calculation behavior.

## Dataset format

The JSON profile uses the schema field lucerna-dataset-1. It contains a
display name, a two-element UTC window, and csv metadata with the local
filename, SHA-256 and optional source URL. It supplies the province-to-raion
hierarchy as children, normalized district_weights, and the original
province_labels, raion_labels and hromada_labels. Raion label entries
contain oblast, raion and district fields. Hromada entries add the original
hromada label and a resolved id. The fine object contains district_pieces,
hromada_pieces and normalized piece_weights.

The CSV contains the seven fields oblast, raion, hromada, level, started_at,
finished_at and source. Timestamp precision is one second. The profile
defines the date support and scope of the supplied geographic and area
mapping. The calculator checks the CSV's SHA-256, rejects mismatched area
weights and validates the labels used in the requested window.

The study comparison reports registry-area hours for recorded coverage,
widened coverage and their difference. Reduction percent expresses the
difference as a percentage of widened coverage. Missing widened coverage
produces a null percentage.
