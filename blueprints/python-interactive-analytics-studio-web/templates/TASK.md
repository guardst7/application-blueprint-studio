# Project maintenance

Before adapting the sample to production data, identify the business keys, reporting timezone, event coverage, and metric definitions. Reconcile totals and prior-period behavior against known fixtures. Preserve import validation, scoped exports and record drill-through when replacing the demo domain.

Run the generated test command from [README](README.md). Use an isolated data directory to test schema updates and database recovery.
