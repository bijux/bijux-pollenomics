# Temporal contrasts and laboratory batches

For each named sample, the finite additive model is `Y=μ+δI(late)+b(batch)+ε`
with b(reference)=0. The design matrix has intercept, late indicator and one
column for each nonreference batch. The target is the model coefficient δ,
not an unconditional claim about all ecological histories. It is estimable
from noiseless expected values exactly when the δ contrast lies in the row
space of the design matrix: equivalently every nullspace direction of the
matrix has zero δ component. The exact rational checker compares the rank of
the design with the rank after appending that contrast. Noise changes
precision and inference, not this algebraic identification condition.

The synthetic per-sample provenance is:

| Sample | Lake | Period | Batch | Design |
| --- | --- | --- | --- | --- |
| s1 | lake-1 | early | A | confounded and interleaved |
| s2 | lake-1 | late | B | confounded and interleaved |
| s3 | lake-1 | early | B | interleaved only |
| s4 | lake-1 | late | A | interleaved only |

With s1 and s2 alone, the exact null vector `(0,1,-1)` changes δ by one
while leaving both expected values unchanged. Adding s3 and s4 identifies δ
within this additive model. These are multiple sample rows from one synthetic
lake, not independent lakes or proof that technical replicates are biological
replicates. Reordering rows does not change the decision. A claimed actual
trend or batch effect needs source-qualified sample, laboratory and temporal
metadata, a justified response model and an uncertainty law.

The synthetic sensitivity figure can be regenerated using
`PYTHONPATH=packages/bijux-pollenomics/src python -m bijux_pollenomics.analysis.lra.observation.classification.batch_estimability > artifacts/batch-sensitivity.svg`
after creating the `artifacts` directory.
