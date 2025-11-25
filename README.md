# DHM Hydro QC

QC of Danish DHM hydro adjustment objects (DHMTilpasninger).

## Installation

### Using Micromamba (Recommended)

1. **Install micromamba** (if not already installed):
   ```bash
   curl -Ls https://micro.mamba.pm/install.sh | bash
   ```

2. **Create the environment**:
   ```bash
   # For users
   micromamba env create -f environment.yml

   # For developers
   micromamba env create -f environment-dev.yml
   ```

3. **Activate the environment**:
   ```bash
   # For users
   micromamba activate dhm-hydro-qc

   # For developers
   micromamba activate dhm-hydro-qc-dev
   ```

4. **Install pre-commit hooks** (developers only):
   ```bash
   pre-commit install
   ```

### Using Make (Convenience)

```bash
# For users
make install

# For developers
make install-dev
```

## Development

### Running Tests

```bash
pytest
# or
make test
```

### Code Formatting

```bash
black src tests
ruff check --fix src tests
# or
make format
```

### Linting

```bash
ruff check src tests
mypy src
# or
make lint
```

### Building Documentation

```bash
cd docs && make html
# or
make docs
```

## Project Structure

```
dhm-hydro-qc/
├── src/
│   └── dhm_hydro_qc/         # Main package code
│       ├── __init__.py
│       └── py.typed          # PEP 561 marker for type hints
├── tests/                     # Test files
├── docs/                      # Documentation
├── notebooks/                 # Jupyter notebooks for analysis
├── scripts/                   # Utility scripts
├── environment.yml            # Conda environment (production)
├── environment-dev.yml        # Conda environment (development)
├── pyproject.toml            # Project configuration
├── .pre-commit-config.yaml   # Pre-commit hooks
├── .gitignore                # Git ignore rules
└── Makefile                  # Convenience commands
```

## License

See LICENSE file for details.
