---
name: basis-partition-unity-audit
description: Audit explicitly sampled basis weights for exact partition of unity and optional coordinate linear reproduction from admitted rational or decimal data. Use when reviewing finite-element shape-function, interpolation, or basis validation evidence; not for renormalizing weights, inferring missing coordinates, or proving PDE or geometric correctness.
---

# Basis partition-of-unity evidence audit

Read [schema and limits](references/schema.md). Prepare admitted sample weights and, if available, explicitly supplied basis coordinates and independently specified sample coordinates. Preserve exact decimal or rational strings; do not convert rounded binary floats into claims of exact mathematical identity.

Run `python3 scripts/audit.py /absolute/path/to/evidence.json` from this skill's directory. The read-only helper checks each sum, optional linear reproduction and claims. Exit 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID. Report exact observed quantities, sample IDs and failing/missing claims. Never silently normalize weights, manufacture coordinates, suppress failing samples, or interpret absent evidence as a pass.

A finite sample pass only checks the supplied numerical identities; it is not a proof over a continuous domain, of interpolation order, mesh geometry, nonnegativity, convergence, boundary conditions, PDE correctness or a physical system. Negative basis weights can be legitimate in higher-order interpolation. If the input came from rounded numerical data, recommend a separately defined tolerance policy rather than silently relaxing exact checks.
