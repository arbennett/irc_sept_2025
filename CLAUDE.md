# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Environment Setup

The project uses `uv` for package management. To set up the development environment:

```bash
# Install uv package manager
curl -LsSf https://astral.sh/uv/install.sh | sh  # macOS/Linux
# or: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"  # Windows

# Set up virtual environment and install dependencies
uv venv
source .venv/bin/activate  # Linux/macOS
# or: .venv\Scripts\activate  # Windows
uv sync

# Install SuperflexPy package in development mode
cd superflexPy
uv pip install -e .
```

## Project Structure

This repository contains a hydrological modeling project focused on CAMELS watershed analysis using the SuperflexPy framework:

### Core Components

- **Main Analysis**: `camels_watershed_analysis.ipynb` - Jupyter notebook containing complete watershed modeling analysis
- **CAMELS Data**: `camels_subset.nc` - NetCDF file with meteorological and streamflow data for 10 CAMELS basins (1980-2014)
- **SuperflexPy Package**: `superflexPy/` directory containing the hydrological modeling framework
- **Documentation**: `SuperflexPy_Hydrologic_Modelling_Guide.md` - Comprehensive guide for hydrologists

### SuperflexPy Architecture

SuperflexPy uses a modular, hierarchical architecture:

- **Elements**: Basic hydrological process components (reservoirs, lag elements, filters)
  - Located in `superflexPy/superflexpy/implementation/elements/`
  - Examples: `PowerReservoir`, `UnsaturatedReservoir`, `SnowReservoir`
- **Units**: Combine elements into process chains representing hydrological response units
  - Located in `superflexPy/superflexpy/framework/unit.py`
- **Nodes**: Aggregate multiple units with weights for spatial heterogeneity
  - Located in `superflexPy/superflexpy/framework/node.py`
- **Networks**: Connect nodes following catchment topology for distributed modeling
  - Located in `superflexPy/superflexpy/framework/network.py`

### Key Model Components

- **Numerical Solvers**: `superflexPy/superflexpy/implementation/numerical_approximators/`
- **Root Finders**: `superflexPy/superflexpy/implementation/root_finders/`
- **Pre-built Models**: `superflexPy/superflexpy/implementation/models/` (GR4J, Hymod, Thur_M2)

## Running Analysis

### Jupyter Notebook Execution

```bash
# Start Jupyter
jupyter lab
# Open camels_watershed_analysis.ipynb
```

### Testing SuperflexPy

```bash
# Run SuperflexPy unit tests
cd superflexPy
python -m pytest test/unittest/ -v
```

## Code Quality

### Formatting
The SuperflexPy package uses:
- **black** for code formatting (line length: 120)
- **isort** for import sorting

```bash
cd superflexPy
black --line-length 120 superflexpy/
isort --profile black superflexpy/
```

## Dependencies

### Main Project Dependencies
- Python ≥3.11
- NumPy 2.2 (fixed version)
- xarray ≥2025.9.0 for NetCDF data handling
- pandas ≥2.2.3 for data manipulation
- matplotlib ≥3.10.6 for visualization
- geopandas ≥1.1.1 for spatial data
- jupyter ≥1.1.1 for notebook interface

### SuperflexPy Dependencies
- numba ≥0.57.1 for performance optimization
- numpy ≥1.24.3

## Data Information

### CAMELS Dataset
- **Format**: NetCDF (.nc)
- **Spatial Coverage**: 10 selected CAMELS basins
- **Temporal Coverage**: 1980-2014 (35 years, daily data)
- **Meteorological Datasets**: Maurer, Daymet, NLDAS
- **Variables**: Precipitation, temperature (min/max), solar radiation, vapor pressure, day length, SWE, streamflow

### Basin Selection Criteria
The analysis focuses on Basin 1557500, selected for:
- Moderate size and complexity
- Complete data record
- Interesting hydrological behavior (runoff ratio ~0.2)
- Clear seasonal temperature patterns
- Suitable for demonstrating SuperflexPy capabilities

## Model Implementation Guidelines

### SuperflexPy Best Practices
1. **Start Simple**: Begin with single reservoir models before adding complexity
2. **Use Proper Imports**: Import from specific implementation modules
3. **Numerical Stability**: Use ImplicitEulerPython with PegasusPython for stable solutions
4. **Physical Meaning**: Ensure all parameters have clear hydrological interpretation
5. **Model Inspection**: Use built-in methods to examine internal states and fluxes

### Example Model Structure
```python
from superflexpy.implementation.root_finders.pegasus import PegasusPython
from superflexpy.implementation.numerical_approximators.implicit_euler import ImplicitEulerPython
from superflexpy.implementation.elements.hbv import PowerReservoir, UnsaturatedReservoir
from superflexpy.framework.unit import Unit

# Initialize solver
root_finder = PegasusPython()
approximator = ImplicitEulerPython(root_finder=root_finder)

# Create model components
soil = UnsaturatedReservoir(parameters={...}, states={...}, approximation=approximator, id='soil')
routing = PowerReservoir(parameters={...}, states={...}, approximation=approximator, id='routing')

# Combine into model
model = Unit(layers=[[soil], [routing]], id='watershed_model')
```

## Troubleshooting

### Common Issues
1. **Import Errors**: Ensure SuperflexPy is installed in development mode (`uv pip install -e .`)
2. **Numerical Issues**: Check parameter ranges and initial conditions
3. **Data Loading**: Verify NetCDF file path and xarray installation
4. **Missing Dependencies**: Run `uv sync` to install all required packages

### Performance Optimization
- Use numba-compiled functions in SuperflexPy for better performance
- Consider data chunking for large datasets
- Profile code execution for bottlenecks in model calibration