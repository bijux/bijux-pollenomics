# Nordic sequence source values

Sequence support orders the depth values represented by the retained Neotoma
sample records. The depth unit remains unspecified by the native payload. It
uses the original sample depth in `sample-support.csv`; the selected age claim
ID binds the age to the retained relational `age_claims` source, whose
`source_age_value` preserves the original value. The `source_age_bp` field is
a normalized decimal rendering and is not the original lexical spelling.

Integers and finite floating-point values enter through their Python decimal
string representation. Text values accept an optional sign, ASCII decimal
digits with an optional decimal point, and an optional signed decimal exponent;
outer whitespace is ignored. Decimal construction preserves the accepted
text's represented value for comparisons. Floating-point values have already
been converted by their upstream reader; their decimal string does not recover
the original token. This rule does not impose a new physical depth unit or
scientific precision claim. Text is limited to 2,048 characters before trimming. Admitted decimal
coefficients contain at most 1,000 digits, with both the
stored exponent and adjusted exponent between -1,000 and 1,000. This supports
all finite binary64 values and bounds the work needed for textual inputs.
Depth gaps use enough decimal precision for exact subtraction within that
domain, independently of the caller’s precision setting.

A malformed or non-finite depth refuses the depth boundary rather than
removing the sample. A malformed resolved age refuses the age ordering while
leaving separately valid depth and count evidence available. Equivalent
represented depths are ties and refuse a unique boundary. These controls do
not establish source correctness or infer a chronology when the source is
missing or ambiguous.
