# Watershed Model Calibration Guide

This guide explains how to use the calibration workflow for the SuperflexPy-based watershed model.

## Prerequisites

1. **Install SPOTPY**: `uv pip install spotpy`
2. **Ensure data is available**: `camels_subset.nc` in the project root
3. **Activate virtual environment**: `source .venv/bin/activate`

## Quick Start

### 1. Run Complete Calibration Demo

```bash
# Quick test (50 iterations)
python run_calibration_demo.py --quick

# Full calibration (200 iterations)
python run_calibration_demo.py

# Custom number of iterations
python run_calibration_demo.py --iterations 500
```

### 2. Use Calibration in Your Scripts

```python
from calibration.spotpy_setup import run_sce_calibration, validate_calibrated_model

# Run calibration
best_params, results = run_sce_calibration(
    basin_id=1557500,
    max_iterations=200,
    objective_function='NSE'
)

# Validate on independent period
validation_metrics = validate_calibrated_model(best_params)
```

## Calibration Process

### 1. Parameter Optimization
- **Algorithm**: SCE-UA (Shuffled Complex Evolution)
- **Objective Function**: NSE (Nash-Sutcliffe Efficiency)
- **Calibration Period**: 1980-2000 (20 years)
- **Parameters**: 12 model parameters with physical bounds

### 2. Model Validation
- **Validation Period**: 2001-2014 (14 years)
- **Metrics**: NSE, KGE, RMSE, PBIAS
- **Diagnostic Plots**: Time series, scatter, residuals, flow duration curves

### 3. Performance Assessment
- **Excellent**: NSE > 0.7
- **Good**: 0.5 < NSE ≤ 0.7
- **Acceptable**: 0.3 < NSE ≤ 0.5
- **Poor**: 0.0 < NSE ≤ 0.3
- **Very Poor**: NSE ≤ 0.0

## Model Parameters

| Parameter | Description | Units | Range |
|-----------|-------------|-------|-------|
| snow_t0 | Snow/rain threshold temperature | °C | [-3, 3] |
| snow_k | Degree-day melt factor | mm/°C/day | [0.5, 8] |
| snow_m | Melt smoothing parameter | - | [1, 20] |
| snow_S0 | Initial snow storage | mm | [0, 50] |
| soil_Smax | Maximum soil storage | mm | [50, 500] |
| soil_Ce | Evapotranspiration coefficient | - | [0.1, 2] |
| soil_m | Infiltration parameter | - | [0.1, 1] |
| soil_beta | Runoff generation exponent | - | [0.5, 3] |
| soil_S0 | Initial soil storage | mm | [1, 100] |
| routing_k | Routing coefficient | 1/day | [0.01, 0.5] |
| routing_alpha | Reservoir exponent | - | [0.5, 2] |
| routing_S0 | Initial routing storage | mm | [1, 50] |

## Output Files

### Calibration Results
- `{prefix}_best_parameters.csv`: Optimized parameter values
- `{prefix}_sceua_results.csv`: Complete optimization history

### Validation Results
- `{prefix}_metrics.csv`: Performance metrics
- `{prefix}_diagnostics.png`: Diagnostic plots

## Example Results

Based on Basin 1557500 calibration:

```
Calibration NSE: 0.446
Validation NSE:  0.431
Validation KGE:  0.353
Validation RMSE: 84.0 m³/s

Performance: ACCEPTABLE (NSE > 0.3)
```

Significant improvement over default parameters:
- NSE: +135% improvement
- KGE: +267% improvement
- RMSE: +17% improvement

## Troubleshooting

### Common Issues

1. **Numerical Failures**: Some parameter combinations cause solver convergence issues
   - Solution: SPOTPY handles this automatically by trying new parameters
   - Failed simulations return -9999 objective value

2. **Poor Performance**: NSE < 0.3 after calibration
   - Increase maximum iterations (try 500-1000)
   - Check data quality and period selection
   - Consider different objective function (KGE, RMSE)

3. **SPOTPY Import Error**
   - Install with: `uv pip install spotpy`
   - Verify installation: `python -c "import spotpy; print(spotpy.__version__)"`

### Advanced Options

```python
# Different objective functions
run_sce_calibration(objective_function='KGE')  # Kling-Gupta Efficiency
run_sce_calibration(objective_function='RMSE') # Root Mean Square Error

# Different basins
run_sce_calibration(basin_id=8324000)  # Try other CAMELS basins

# Custom calibration period
# Modify dates in spotpy_setup.py _load_calibration_data()
```

## Integration with Main Workflow

The calibration workflow integrates seamlessly with the main modeling framework:

```python
# Use calibrated parameters in simulations
from simulation.runner import quick_simulation

simulated, metrics = quick_simulation(
    parameters=best_calibrated_params,
    period='validation'
)
```

## Future Extensions

The framework is designed for easy extension:

1. **Uncertainty Analysis**: GLUE, DREAM algorithms
2. **Sensitivity Analysis**: Sobol indices, Morris method
3. **Multi-objective Optimization**: Pareto fronts
4. **Spatial Calibration**: Multiple basins simultaneously

See `calibration/spotpy_setup.py` for stub functions ready for implementation.