# Scripts

These entry points reproduce closed studies. Do not run a scientific script to create new answers.

`build_manuscript_figures.py` reads sanitized JSON only. `validate_environment.py` checks the local environment. `cross_dataset_synthesis.py` rereads saved confirmation rows and writes aggregates; it does not call a model. Running it again is unnecessary for paper preparation.

The stage, PubMedQA, EHRNoteQA, and mechanism runners stay in the tree so the execution path remains visible. Their authorizations are closed.
