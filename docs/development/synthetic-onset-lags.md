# Synthetic onset lag certificates

The source-owned `lra_validation.propagation.onset_lags.inspect` reads the
pinned synthetic propagation and change-time reports, binds the propagated
scenario and event identities to their represented native samples, and sends
every directed candidate to the compiled `onset-lag-checker`. The test also
rebuilds both reports with their maintained producers and compares their JSON
representations. The two reports are separate synthetic fixtures; matching
producer outputs does not make their samples a shared real population.

Under the declared permanent-step and perfect-detection model, BP ages decrease
toward the present. A positive sample must have age at most the integer onset,
and a negative sample must have age strictly greater. For independently
selectable integer ages within each reported closed sample interval, the exact
onset bracket has lower endpoint equal to the maximum positive younger bound
and upper endpoint one less than the minimum negative older bound. Missing
brackets, duplicated sample identities and inconsistent observations are
refused. Independent age choices are a Cartesian-product assumption, not a
statistical independence or chronological calibration claim.

For source bracket `[a,b]` and target bracket `[c,d]`, independently selectable
onsets have exactly the integer lag support `[a-d,b-c]`. A negative minimum
witnesses a possible onset reversal; every lag lies within the declared
nonnegative scenario limit exactly when the minimum is nonnegative and the
maximum does not exceed that limit. Lean proves the individual-sample bracket,
attainability of every integer lag, the reported reversal witness and universal
limit. The executable checks the represented endpoint arithmetic and flags;
Python owns source JSON parsing, identity mapping, sample-to-bracket reduction
and transport to the executable. A passing checker does not verify those host
steps or the source data's factual accuracy.

The retained synthetic roster yields 164 directed scenario edges, 136 with a
possible reversal and 16 with a guaranteed lag within the scenario limit. The
unit is scenario-edge occurrences, not distinct physical events. Each pair is
considered under its own independent support; the aggregate does not assert
one jointly attainable global assignment across all edges. None of this
establishes a real migration route, ecological onset or detection accuracy.
