# Input contract and exact arithmetic

A single bounded UTF-8 JSON file. Exact top-level fields:
- `schema_version`: integer 1.
- `basis_count`: integer 1–128.
- `samples`: array of 1–512 distinct sample objects, at most 16,384 total weight entries.
- optional `basis_coordinates`: array of exactly basis_count coordinate vectors of a single dimension 1–3.

Every sample is an object with `id` (unique ASCII identifier, 1–96 chars, starting with a letter, followed by letters/digits/_.:-), `weights` (array of exactly basis_count numbers), optional `claims` (object), and `coordinate` (required if basis_coordinates supplied, otherwise prohibited; same dimension). Coordinates are supplied, not inferred from weights. Numeric values must be **strings** in signed decimal or rational syntax: `"0"`, `"-2"`, `"0.125"`, `"-3/8"`. No leading plus, leading zeros except zero, exponent, whitespace, decimal point without fractional digits, negative/zero denominator, or JSON floats. Each integer component max 12 digits; decimal fractional part max 12 digits. Values are reduced exactly using Python Fraction, with negative weights allowed. The parser rejects duplicate JSON keys, unknown fields, malformed UTF-8/JSON, Boolean/integer substitution and dimensions/counts outside bounds.

For each row:
- `sum` = Σ wᵢ, exact; `partition_pass` iff sum equals 1.
- If coordinates supplied: `reproduced_coordinate` = Σ wᵢ xᵢ coordinate-wise; `linear_pass` iff identical to the supplied sample `coordinate`.

Claims are optional individually, exact field names `sum`, `partition_pass`, and, if coordinates supplied, `reproduced_coordinate`, `linear_pass`. The two pass claims must be actual JSON booleans; sum/vector claims use the same numeric-string syntax. Claims are compared by mathematical value, not spelling. Missing claims -> REVIEW unless another failure exists; contradicted claims or any actual equality failure -> FAIL. A reported false claim that correctly describes an actual equality failure still FAILs. Otherwise PASS. No tolerance, extrapolation, positivity, rank, Jacobian, PDE, or continuous-domain checks.

Output has `schema_version`, `status`, `samples`; each row reports `id`, `sum`, `partition_pass`, optional `reproduced_coordinate`, `linear_pass`, `missing_claims` (field names), `contradictions` (objects field/claimed/observed), `status`. Rational output is canonical reduced string, denominator omitted for integers. Overall status FAIL > REVIEW > PASS. Exit codes 0, 1, 2, respectively; invalid/unreadable/changing input exits 3 with `status: INVALID` and no partial results.

Input max 1 MiB. POSIX-only no-follow/nonblocking regular-file read, pre/open/post/final metadata identity checks, reject final-component symlink, FIFO, directory, oversize or detected changes. Parent directory symlinks not forbidden. This is not a cryptographic snapshot or malicious-filesystem proof. No output files or network writes.
