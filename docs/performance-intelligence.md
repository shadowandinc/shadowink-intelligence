# Performance Intelligence v0.1

Initialize the performance table on the publishing SQLite connection. Record manual observations for an existing manually published campaign, with UTC-compatible timestamps, source and BRL or USD. Use integer minor currency units. Missing metrics remain null, not zero. Artist margin is the seller's attributable earnings after marketplace deductions; campaign costs are separate. Net contribution excludes any unrecorded overhead or taxes. ROI is undefined for zero cost. Rates are ratios, not percentages. Only enter attributed sales when evidence supports attribution.

Reports return separate observation windows; overlapping periods must not be summed. No automatic API ingestion, currency conversion, attribution verification, revenue gross reporting or dashboard yet. Tests require execution. No paid dependencies.
