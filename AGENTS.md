# Repository Guidelines

## Project Structure & Module Organization

- `flight_agent/agent.py` coordinates decisions, `flight_agent/config.py` defines defaults, and `flight_agent/__main__.py` exposes the CLI.
- The numbered packages under `flight_agent/` implement course topics such as search and Bayesian inference. Use `data/`, `planning/`, `training/`, `evaluation/`, and `llm/` within that package for their respective workflows.
- `app.py` and `training_dashboard.py` are Streamlit entry points. Tests live in `tests/`, Slurm jobs in `hpc/`, and research figures in `paper/figures/`.
- `dataset/data/` contains raw, interim, and processed weather and airport data. Data preparation notebooks live in `dataset/notebooks/`, and evaluation outputs go in `reports/` by default.

## Build, Test, and Development Commands

Run commands from the repository root with Python 3.12. Create and activate a virtual environment, then run `python -m pip install -r requirements.txt`.

- `python -m flight_agent build` caches weather data and fits the HMM and Bayesian network.
- `python -m flight_agent train` runs the course-wide training pipeline.
- `streamlit run app.py` opens the decision dashboard. Use `streamlit run training_dashboard.py` to view training progress.
- `python -m pytest` runs the offline test suite.

## Coding Style & Naming Conventions

Use four spaces for Python indentation, `snake_case` for modules and functions, `PascalCase` for classes, and `UPPER_CASE` for constants. Match nearby code for type annotations and docstrings.

## Testing Guidelines

Use pytest with `test_*.py` files and descriptive `test_*` functions. Group algorithm tests by topic or course week and put end-to-end decision checks in `tests/test_integration.py`. Use fixtures and fake JEV responses to keep tests offline. Run a focused suite with `python -m pytest tests/test_integration.py`.

## Commit & Pull Request Guidelines

Follow the short, imperative subjects in Git history, such as “Visualize flight search and Bayesian approach risk.” Summarize the change and validation in the PR, link a relevant issue when available, and include screenshots for dashboard changes.

## Configuration

Use `.env.example` for optional local JEV configuration and keep credentials in the ignored `.env` file. Preserve chronological train/test boundaries when fitting or evaluating models.
