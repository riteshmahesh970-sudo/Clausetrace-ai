# Contributing to ClauseTrace

Start with the [setup guide](README.md#quick-start). Use a temporary database and fictional examples. Keep private inputs in a separate location outside the checkout.

## Local checks

Run these from the project root after installing the dependencies.

```bash
python ClauseTrace.py --self-test
python -m unittest discover -s tests -v
python evaluate.py
python make_demo.py
git diff --exit-code -- docs/index.html
```

When changing the portable edition, edit [the template](web/example.html) or [the comparison script](web/portable.js). Regenerate [the offline page](docs/index.html), review the intended changes and include it in the same commit. Rebuilding from a clean checkout should leave no diff.

- Node 20 or newer can run `node --test tests/portable.test.js`. The Python suite also invokes these tests when Node is present.
- For an optional local browser check, install Playwright in the test environment with `python -m pip install playwright`, run `python -m playwright install chromium`, then run `python tests/browser_smoke.py`. It uses a temporary database, checks mobile widths and rejects outgoing requests outside loopback and the local file.
- Test both core-only and optional model configurations. After setup use `python model_files.py --check` and `python verify_local_ai.py`. Set `CT_TEST_AI=1` for a browser check that requires a generated answer. Keep model weights and private workspaces outside the repository.
- Run `python measure_speed.py` for illustrative timings. Record the environment, measured workload and whether the run includes OCR startup. Use separate evidence for claims about accuracy.
- A change to extraction needs a positive example and an ambiguous or unsupported case. Keep quoted text and original page references intact. Changes to storage need a rollback test and an older database test.

Leave the launcher and report verifier usable with existing installations. Avoid mandatory online services. Keep changes small enough to review and list the checks you ran in your pull request.

The repository code is distributed under the [MIT License](LICENSE). Dependencies and OCR models retain their own terms.
