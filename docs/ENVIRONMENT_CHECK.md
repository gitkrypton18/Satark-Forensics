# Environment checkpoint and notebook execution record

Current execution checkpoint (2026-10-31): four primary classifiers plus six message heads have completed training/evaluation/export and ten fresh-process checks; actual local image/PDF/MIME/audio inference, E5 retrieval embeddings, candidate indicators and exact OpenPhish snapshot lookup have run. Research quality limits and observed false predictions remain. Cleanup/runtime packaging are tracked separately. The full phishing platform remains the goal; backend/UI, durable jobs, persisted explainable results, investigations and broad independent media/Gujarati validation are not completed by these notebooks. Read PROJECT_CONTEXT.md, ML_PROGRESS.md and PRODUCT_COMPLETION.md before historical planning text below.


Checked 2026-10-30. User confirmed Anaconda base is the intended training environment. Latest requirement: run each notebook one code cell at a time, inspect and note output, then execute relevant unit tests.

## Verified environment

- Interpreter and base prefix: `F:\ANACONDA\python.exe`, `F:\ANACONDA`.
- Python 3.13.9; NumPy 2.2.6; pandas 2.3.3; SciPy 1.16.2; scikit-learn 1.7.2; joblib 1.5.2.
- Approximately 16 GB physical memory. PyTorch 2.13.0+cpu; torch.cuda.is_available() is false. This describes the installed runtime, not a claim about all possible hardware configurations.
- Imports passed for NumPy, pandas, SciPy, sklearn, joblib, matplotlib, seaborn, nbformat, nbclient, ipykernel, tldextract, xgboost, psutil, Pillow, safetensors, sentence_transformers and onnxruntime.
- Actual classical-library fit/predict smoke test passed on four fictional strings. That in-memory object is not a Satark classifier, has no meaningful fraud metrics, and was not exported.
- Actual offline E5 tokenizer/model loading and pooling/normalization passed on two demonstration inputs: output (2,384), finite vectors with unit norms. This does not validate fraud classification or multilingual language quality.
- Missing Python packages: sentencepiece, pytesseract, fasttext. E5 works with the available tokenizer without sentencepiece in this check. Tesseract executable is not on PATH. OCR/fastText production loading remains unfinished.

## Existing base conflicts and scoped notebook runtime

pip check returned pre-existing version conflicts for google-api-core/requests, pytest-asyncio/pytest, rembg/NumPy/SciPy, Spyder/bcrypt, and Streamlit/protobuf, plus an invalid ~vicorn distribution warning. Preserve the raw audit report. These were not globally repaired or claimed resolved; core imports/smoke tests work, while affected tools may still fail.

Initial notebook kernel startup failed with a libzmq epoll bad-file-descriptor error. A separate official PyPI pyzmq 27.1.0 wheel was installed with --no-deps --target under `F:\HACKHATHONS\Resources\runtime\notebook_zmq_27_1_0`. The Anaconda base interpreter is still used; its installed packages were not overwritten. `ml/src/run_notebook.py` optionally prepends this overlay to the controller/kernel PYTHONPATH. Kernel execution subsequently succeeded. A selector-thread fallback warning was nonfatal. The failure resembles upstream reports, but no unverified root cause is asserted: https://github.com/zeromq/libzmq/issues/4730 .

## Cell-by-cell notebook record

Notebook: `ml/notebooks/00_environment_and_inventory.ipynb`. Markdown cells were reviewed as context; its two code cells were sent individually to a persistent kernel, with each output inspected before submitting the next.

1. Code cell at index 1, execution_count 1: validates repository/resource paths and imports shared helpers. No printed output; no errors. Reviewed before continuing.
2. Code cell at index 2, execution_count 2: finds 20 data files; classical runtime smoke passed; E5 offline shape (2,384), norms 1.0/1.0; PyTorch CPU-only; Tesseract unavailable. Output saved in notebook and reviewed.

Reports: `Resources/experiments/environment/environment_20261030T102849190862Z.json` (reviewed checkpoint run) and `libraries_20261030T102454543828Z.json` (import/dependency audit). Earlier timestamped environment runs are retained; latest reviewed run supersedes run-all as output-review evidence.

Notebook executor supports --cell-by-cell. Send one zero-based code-cell index on stdin, inspect its saved outputs, then send the next; send quit to close. If a cell fails, diagnose/restart as appropriate, rerun dependencies in order, and do not call downstream outputs valid after a failure or stale-state change.

## Tests and next action

From repository ml/ with base Python: `python -m unittest discover -s tests -v`. Four tests passed: invalid-root rejection, notebook format/no-training contract, ordered error-free saved cell execution, and resource/report/E5 output-contract checks. Two are unit/contract tests and two are local checkpoint integration checks. These are not data quality, leakage, model performance, or backend tests.

Next: notebook 01 data audit and fixed splits, with loader/normalization/label/group-leakage tests. No training or split finalization has started. Follow the same inspect-output-then-test procedure for subsequent notebooks.
