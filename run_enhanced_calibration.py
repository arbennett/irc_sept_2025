#!/usr/bin/env python3
"""
Enhanced calibration workflow with optimized initial conditions.

This script combines:
1. Enhanced dual-path watershed model
2. Optimized initial conditions
3. SPOTPY calibration framework
4. Comprehensive validation

Expected improvements:
- Better numerical stability
- Improved flow extremes representation
- Reduced initial condition bias
- Enhanced overall performance
"""

import sys
import os
import numpy as np
from typing import Dict, Optional

# Add current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from models.enhanced_watershed_model import DualPathWatershedModel, convert_to_streamflow_m3s
from models.initial_conditions import optimize_initial_conditions_for_calibration
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import evaluate_model_performance

try:
    import spotpy
    from calibration.spotpy_setup import SPOTPY_AVAILABLE
    SPOTPY_AVAILABLE = SPOTPY_AVAILABLE and True
except ImportError:
    SPOTPY_AVAILABLE = False


class EnhancedWatershedCalibration:
    """
    Enhanced calibration setup with optimized initial conditions.

    Improvements over original calibration:
    1. Uses dual-path watershed model
    2. Optimizes initial conditions
    3. Better parameter bounds
    4. Enhanced numerical stability
    """

    def __init__(self,
                 basin_id: int = 1557500,
                 data_path: str = 'camels_subset.nc',
                 basin_area_km2: float = 1800.0,
                 objective_function: str = 'NSE'):
        """
        Initialize enhanced calibration setup.

        Parameters
        ----------
        basin_id : int
            Target basin ID
        data_path : str
            Path to CAMELS data file
        basin_area_km2 : float
            Basin area for unit conversion
        objective_function : str
            Objective function ('NSE', 'KGE', 'RMSE')
        """
        self.basin_id = basin_id
        self.basin_area_km2 = basin_area_km2
        self.objective_function = objective_function

        # Load calibration data
        self.data_loader = CAMELSDataLoader(data_path)
        self.cal_data = None
        self.val_data = None
        self._load_calibration_data()

        # Initialize enhanced model
        self.model = DualPathWatershedModel()

        # Optimize initial conditions for calibration period
        print("Optimizing initial conditions for calibration...")
        self.optimal_ics = optimize_initial_conditions_for_calibration(
            basin_id=basin_id,
            cal_start='1980-01-01',
            cal_end='2000-12-31'
        )

        # Set up parameter distributions for SPOTPY
        if SPOTPY_AVAILABLE:
            self._setup_parameters()

    def _load_calibration_data(self):
        """Load and split calibration/validation data."""
        # Load full dataset
        full_data = self.data_loader.load_basin_data(
            basin_id=self.basin_id,
            start_date='1980-01-01',
            end_date='2014-12-31'
        )

        # Split into calibration and validation
        self.cal_data, self.val_data = self.data_loader.split_data(
            full_data,
            cal_start='1980-01-01',
            cal_end='2000-12-31',
            val_start='2001-01-01',
            val_end='2014-12-31'
        )

    def _setup_parameters(self):
        """Set up parameter distributions for calibration."""
        if not SPOTPY_AVAILABLE:
            return

        # Get parameter bounds from enhanced model
        bounds = self.model.get_parameter_bounds()

        # Define parameter distributions (uniform for simplicity)
        self.params = [
            spotpy.parameter.Uniform('snow_t0', bounds['snow_t0'][0], bounds['snow_t0'][1]),
            spotpy.parameter.Uniform('snow_k', bounds['snow_k'][0], bounds['snow_k'][1]),
            spotpy.parameter.Uniform('snow_m', bounds['snow_m'][0], bounds['snow_m'][1]),
            spotpy.parameter.Uniform('snow_S0', bounds['snow_S0'][0], bounds['snow_S0'][1]),
            spotpy.parameter.Uniform('soil_Smax', bounds['soil_Smax'][0], bounds['soil_Smax'][1]),
            spotpy.parameter.Uniform('soil_Ce', bounds['soil_Ce'][0], bounds['soil_Ce'][1]),
            spotpy.parameter.Uniform('soil_m', bounds['soil_m'][0], bounds['soil_m'][1]),
            spotpy.parameter.Uniform('soil_beta', bounds['soil_beta'][0], bounds['soil_beta'][1]),
            spotpy.parameter.Uniform('soil_S0', bounds['soil_S0'][0], bounds['soil_S0'][1]),
            spotpy.parameter.Uniform('fast_k', bounds['fast_k'][0], bounds['fast_k'][1]),
            spotpy.parameter.Uniform('fast_alpha', bounds['fast_alpha'][0], bounds['fast_alpha'][1]),
            spotpy.parameter.Uniform('fast_S0', bounds['fast_S0'][0], bounds['fast_S0'][1]),
            spotpy.parameter.Uniform('slow_k', bounds['slow_k'][0], bounds['slow_k'][1]),
            spotpy.parameter.Uniform('slow_alpha', bounds['slow_alpha'][0], bounds['slow_alpha'][1]),
            spotpy.parameter.Uniform('slow_S0', bounds['slow_S0'][0], bounds['slow_S0'][1]),
            spotpy.parameter.Uniform('split_frac', bounds['split_frac'][0], bounds['split_frac'][1])
        ]

    def parameters(self):
        """Return parameter list for SPOTPY."""
        if SPOTPY_AVAILABLE:
            return spotpy.parameter.generate(self.params)
        else:
            return []

    def simulation(self, vector):
        """
        Run enhanced model simulation with given parameter vector.

        Parameters
        ----------
        vector : list
            Parameter values from SPOTPY

        Returns
        -------
        np.ndarray
            Simulated streamflow
        """
        # Extract parameters from vector
        param_names = ['snow_t0', 'snow_k', 'snow_m', 'snow_S0',
                       'soil_Smax', 'soil_Ce', 'soil_m', 'soil_beta', 'soil_S0',
                       'fast_k', 'fast_alpha', 'fast_S0',
                       'slow_k', 'slow_alpha', 'slow_S0', 'split_frac']
        parameters = dict(zip(param_names, vector))

        # Use optimized initial conditions (override S0 parameters)
        parameters.update(self.optimal_ics)

        # Update model parameters
        self.model.set_parameters(parameters)
        self.model.reset_states()

        # Run simulation
        try:
            sim_mm_day = self.model.run(
                self.cal_data['precipitation'],
                self.cal_data['temperature_max'],
                self.cal_data['temperature_min']
            )

            # Convert to m³/s
            sim_m3s = convert_to_streamflow_m3s(sim_mm_day, self.basin_area_km2)

            return sim_m3s

        except Exception as e:
            print(f"Enhanced simulation failed: {e}")
            # Return array of NaNs if simulation fails
            return np.full(len(self.cal_data['streamflow']), np.nan)

    def evaluation(self):
        """Return observed data for evaluation."""
        return self.cal_data['streamflow']

    def objectivefunction(self, simulation, evaluation):
        """
        Calculate objective function value.

        Parameters
        ----------
        simulation : np.ndarray
            Simulated values
        evaluation : np.ndarray
            Observed values

        Returns
        -------
        float
            Objective function value
        """
        # Remove NaN values
        valid_mask = ~(np.isnan(simulation) | np.isnan(evaluation))
        if np.sum(valid_mask) == 0:
            return -9999  # Very poor performance indicator

        sim_clean = simulation[valid_mask]
        obs_clean = evaluation[valid_mask]

        # Calculate metrics
        from evaluation.metrics import calculate_metrics
        metrics = calculate_metrics(obs_clean, sim_clean)

        # Return objective function (SPOTPY maximizes)
        if self.objective_function == 'NSE':
            return metrics['NSE']
        elif self.objective_function == 'KGE':
            return metrics['KGE']
        elif self.objective_function == 'RMSE':
            return -metrics['RMSE']  # Negative because SPOTPY maximizes
        else:
            return metrics['NSE']  # Default to NSE


def run_enhanced_calibration(basin_id: int = 1557500,
                           max_iterations: int = 300,
                           objective_function: str = 'NSE',
                           save_results: bool = True,
                           output_prefix: str = 'enhanced_calibration'):
    """
    Run enhanced calibration with optimized initial conditions.

    Parameters
    ----------
    basin_id : int
        Basin ID to calibrate
    max_iterations : int
        Maximum number of SCE-UA iterations
    objective_function : str
        Objective function ('NSE', 'KGE', 'RMSE')
    save_results : bool
        Whether to save calibration results
    output_prefix : str
        Prefix for output files

    Returns
    -------
    tuple
        (best_parameters, results_dataframe)
    """
    if not SPOTPY_AVAILABLE:
        raise ImportError("SPOTPY not available. Install with: pip install spotpy")

    print("="*70)
    print("ENHANCED WATERSHED MODEL CALIBRATION")
    print("="*70)
    print(f"Basin ID: {basin_id}")
    print(f"Model: Dual-path enhanced watershed model")
    print(f"Initial conditions: Optimized using steady-state approximation")
    print(f"Maximum iterations: {max_iterations}")
    print(f"Objective function: {objective_function}")
    print("-"*70)

    # Initialize enhanced calibration setup
    setup = EnhancedWatershedCalibration(
        basin_id=basin_id,
        objective_function=objective_function
    )

    # Create SCE-UA sampler
    sampler = spotpy.algorithms.sceua(
        setup,
        dbname=f'{output_prefix}_sceua_results',
        dbformat='csv',
        save_sim=True
    )

    # Run calibration
    print(f"\nStarting enhanced SCE-UA calibration...")
    sampler.sample(max_iterations)

    # Get results
    results = sampler.getdata()

    # Find best parameter set
    if objective_function in ['NSE', 'KGE']:
        best_idx = np.argmax(results['like1'])  # SPOTPY stores objective in 'like1'
    else:  # RMSE (minimization)
        best_idx = np.argmin(-results['like1'])  # We returned negative RMSE

    # Extract best parameters
    param_names = ['snow_t0', 'snow_k', 'snow_m', 'snow_S0',
                   'soil_Smax', 'soil_Ce', 'soil_m', 'soil_beta', 'soil_S0',
                   'fast_k', 'fast_alpha', 'fast_S0',
                   'slow_k', 'slow_alpha', 'slow_S0', 'split_frac']
    best_parameters = {}
    for i, name in enumerate(param_names):
        best_parameters[name] = results[f'par{name}'][best_idx]

    # Add optimized initial conditions
    best_parameters.update(setup.optimal_ics)

    best_objective = results['like1'][best_idx]

    print(f"\n✓ Enhanced calibration completed!")
    print(f"Best {objective_function}: {best_objective:.4f}")

    print("\nBest parameters:")
    for name, value in best_parameters.items():
        print(f"  {name}: {value:.4f}")

    if save_results:
        # Save best parameters
        import pandas as pd
        pd.DataFrame([best_parameters]).to_csv(
            f'{output_prefix}_best_parameters.csv', index=False
        )
        print(f"Results saved to {output_prefix}_*.csv")

    return best_parameters, results


def validate_enhanced_model(best_parameters: Dict,
                          basin_id: int = 1557500,
                          save_results: bool = True,
                          output_prefix: str = 'enhanced_validation'):
    """
    Validate enhanced calibrated model on independent data.

    Parameters
    ----------
    best_parameters : dict
        Calibrated model parameters
    basin_id : int
        Basin ID
    save_results : bool
        Whether to save validation results
    output_prefix : str
        Prefix for output files

    Returns
    -------
    dict
        Validation metrics
    """
    print(f"\nValidating enhanced model on independent data...")

    # Load validation data
    loader = CAMELSDataLoader()
    val_data = loader.load_basin_data(
        basin_id=basin_id,
        start_date='2001-01-01',
        end_date='2014-12-31'
    )

    # Initialize enhanced model with calibrated parameters
    model = DualPathWatershedModel(best_parameters)

    # Run validation simulation
    sim_mm_day = model.run(
        val_data['precipitation'],
        val_data['temperature_max'],
        val_data['temperature_min']
    )

    # Convert to m³/s
    sim_m3s = convert_to_streamflow_m3s(sim_mm_day, 1800.0)

    # Evaluate performance
    metrics = evaluate_model_performance(
        observed=val_data['streamflow'],
        simulated=sim_m3s,
        time_array=val_data['time'],
        save_metrics=save_results,
        save_plots=save_results,
        metrics_file=f'{output_prefix}_metrics.csv',
        plots_file=f'{output_prefix}_diagnostics.png',
        title=f'Enhanced Model Validation - Basin {basin_id}',
        additional_info={
            'basin_id': basin_id,
            'model_type': 'Enhanced Dual-Path',
            'initial_conditions': 'Optimized',
            'calibration_method': 'SCE-UA Enhanced'
        }
    )

    print(f"\nEnhanced Model Validation Results:")
    print(f"NSE: {metrics['NSE']:.4f}")
    print(f"KGE: {metrics['KGE']:.4f}")
    print(f"RMSE: {metrics['RMSE']:.2f} m³/s")
    print(f"PBIAS: {metrics['PBIAS']:.1f}%")

    return metrics


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Enhanced Watershed Model Calibration')
    parser.add_argument('--iterations', '-i', type=int, default=300,
                       help='Number of SCE-UA iterations (default: 300)')
    parser.add_argument('--basin', '-b', type=int, default=1557500,
                       help='Basin ID to calibrate (default: 1557500)')
    parser.add_argument('--objective', '-o', type=str, default='NSE',
                       choices=['NSE', 'KGE', 'RMSE'],
                       help='Objective function (default: NSE)')
    parser.add_argument('--no-save', action='store_true',
                       help='Do not save results to files')
    parser.add_argument('--quick', action='store_true',
                       help='Quick test with 100 iterations')

    args = parser.parse_args()

    # Set iterations based on options
    if args.quick:
        iterations = 100
        print("Running quick enhanced calibration test (100 iterations)")
    else:
        iterations = args.iterations

    save_results = not args.no_save

    try:
        # Run enhanced calibration
        best_params, results = run_enhanced_calibration(
            basin_id=args.basin,
            max_iterations=iterations,
            objective_function=args.objective,
            save_results=save_results,
            output_prefix='enhanced_calibration'
        )

        # Run validation
        val_metrics = validate_enhanced_model(
            best_params,
            basin_id=args.basin,
            save_results=save_results,
            output_prefix='enhanced_validation'
        )

        print(f"\n🎉 Enhanced calibration workflow completed successfully!")
        print(f"   Final validation NSE: {val_metrics['NSE']:.4f}")
        print(f"   Expected significant improvement over original model.")

    except Exception as e:
        print(f"\n❌ Enhanced calibration failed: {e}")
        print(f"   Check SPOTPY installation and data availability.")