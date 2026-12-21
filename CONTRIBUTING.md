# Contributing

Thanks for your interest in improving the Fuel Route API.

## Getting started

1. Fork the repository and clone your fork.
2. Create a virtual environment and install the dev dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```

3. Run the tests before and after your change:

   ```bash
   python -m pytest -q
   ```

4. Run the API locally to try your change:

   ```bash
   uvicorn app.main:app --reload
   ```

## Guidelines

- Keep calculation logic in `app/services.py` (pure functions) and HTTP
  concerns in `app/main.py`; request/response shapes belong in
  `app/schemas.py`.
- Add or update tests in `tests/` for every behaviour change,
  including validation and edge cases.
- This is a calculation API. Please don't add claims of live maps,
  routing, traffic or live fuel prices unless a real data source is
  integrated and documented.
- Never commit secrets or a real `.env` file. Configuration goes
  through environment variables (see `.env.example`).
- Keep pull requests focused: one change, a clear description, and
  passing tests.
