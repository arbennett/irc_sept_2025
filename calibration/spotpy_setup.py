"""
SPOTPY calibration setup for watershed model using SCE-UA algorithm.

This module provides the interface between the watershed model and SPOTPY
for formal parameter calibration and uncertainty analysis.

Requirements:
    pip install spotpy

Usage:
    from calibration.spotpy_setup import WatershedCalibration
    
    calibrator = WatershedCalibration()
    calibrator.run_calibration()
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import spotpy
    SPOTPY_AVAILABLE = True
except ImportError:
    SPOTPY_AVAILABLE = False
    print("Warning: SPOTPY not installed. Install with: pip install spotpy")

from models.watershed_model import WatershedModel, convert_to_streamflow_m3s
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import calculate_metrics


class WatershedCalibration:
    """
    SPOTPY setup class for watershed model calibration.
    
    This class implements the SPOTPY interface for calibrating the watershed model
    using the SCE-UA algorithm or other optimization methods.
    """
    
    def __init__(self,
                 basin_id: int = 1557500,
                 data_path: str = 'camels_subset.nc',
                 basin_area_km2: float = 1800.0,
                 objective_function: str = 'NSE'):
        """
        Initialize calibration setup.
        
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
        
        # Initialize model
        self.model = WatershedModel()
        
        # Set up parameter distributions for SPOTPY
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
            
        # Get parameter bounds from model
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
            spotpy.parameter.Uniform('routing_k', bounds['routing_k'][0], bounds['routing_k'][1]),
            spotpy.parameter.Uniform('routing_alpha', bounds['routing_alpha'][0], bounds['routing_alpha'][1]),
            spotpy.parameter.Uniform('routing_S0', bounds['routing_S0'][0], bounds['routing_S0'][1])
        ]
    
    def parameters(self):
        """Return parameter list for SPOTPY."""
        if SPOTPY_AVAILABLE:
            return spotpy.parameter.generate(self.params)
        else:
            return []
    
    def simulation(self, vector):
        """
        Run model simulation with given parameter vector.
        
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
                       'soil_Smax', 'soil_Ce', 'soil_m', 'soil_beta', 
                       'soil_S0', 'routing_k', 'routing_alpha', 'routing_S0']
        parameters = dict(zip(param_names, vector))
        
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
            print(f"Simulation failed: {e}")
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
        metrics = calculate_metrics(obs_clean, sim_clean)
        
        # Return objective function (SPOTPY maximizes, so return as-is for NSE/KGE)
        if self.objective_function == 'NSE':
            return metrics['NSE']
        elif self.objective_function == 'KGE':
            return metrics['KGE']
        elif self.objective_function == 'RMSE':
            return -metrics['RMSE']  # Negative because SPOTPY maximizes
        else:
            return metrics['NSE']  # Default to NSE


def run_sce_calibration(basin_id: int = 1557500,
                       max_iterations: int = 1000,
                       objective_function: str = 'NSE',
                       save_results: bool = True,
                       output_prefix: str = 'calibration') -> Tuple[Dict, pd.DataFrame]:
    """
    Run SCE-UA calibration for the watershed model.
    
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
    
    # Initialize calibration setup
    setup = WatershedCalibration(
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
    print(f"Starting SCE-UA calibration for Basin {basin_id}")
    print(f"Objective function: {objective_function}")
    print(f"Maximum iterations: {max_iterations}")
    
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
                   'soil_Smax', 'soil_Ce', 'soil_m', 'soil_beta',
                   'soil_S0', 'routing_k', 'routing_alpha', 'routing_S0']
    best_parameters = {}
    for i, name in enumerate(param_names):
        best_parameters[name] = results[f'par{name}'][best_idx]
    
    best_objective = results['like1'][best_idx]
    
    print(f"\nCalibration completed!")
    print(f"Best {objective_function}: {best_objective:.4f}")
    print("Best parameters:")
    for name, value in best_parameters.items():
        print(f"  {name}: {value:.4f}")
    
    if save_results:
        # Save best parameters
        pd.DataFrame([best_parameters]).to_csv(
            f'{output_prefix}_best_parameters.csv', index=False
        )
        print(f"Results saved to {output_prefix}_*.csv")
    
    return best_parameters, results


def validate_calibrated_model(best_parameters: Dict,
                            basin_id: int = 1557500,
                            save_results: bool = True,
                            output_prefix: str = 'validation') -> Dict:
    """
    Validate calibrated model on independent data.
    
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
    from simulation.runner import ModelRunner
    
    # Initialize runner with validation period
    runner = ModelRunner(basin_id=basin_id)
    
    # Run validation simulation
    simulated, metrics = runner.run_complete_simulation(
        parameters=best_parameters,
        start_date='2001-01-01',
        end_date='2014-12-31',
        save_results=save_results,
        output_prefix=output_prefix
    )
    
    print(f"\nValidation Results for Basin {basin_id}:")
    print(f"NSE: {metrics['NSE']:.4f}")
    print(f"KGE: {metrics['KGE']:.4f}")
    print(f"RMSE: {metrics['RMSE']:.2f} m³/s")
    print(f"PBIAS: {metrics['PBIAS']:.1f}%")
    
    return metrics


# Stub functions for future implementation
def run_uncertainty_analysis(best_parameters: Dict,
                           n_samples: int = 1000,
                           method: str = 'GLUE') -> Dict:
    """
    Run uncertainty analysis using GLUE or other methods.
    
    TODO: Implement uncertainty quantification
    - GLUE (Generalized Likelihood Uncertainty Estimation)
    - DREAM (Differential Evolution Adaptive Metropolis)
    - Parameter sensitivity analysis
    """
    print("Uncertainty analysis not yet implemented")
    return {}


def run_sensitivity_analysis(parameters: Optional[Dict] = None,
                           method: str = 'sobol') -> Dict:
    """
    Run global sensitivity analysis.
    
    TODO: Implement sensitivity analysis
    - Sobol indices
    - Morris method
    - Regional sensitivity analysis (RSA)
    """
    print("Sensitivity analysis not yet implemented")
    return {}


if __name__ == "__main__":
    # Example usage
    if SPOTPY_AVAILABLE:
        # Run calibration
        best_params, results = run_sce_calibration(
            basin_id=1557500,
            max_iterations=100,  # Reduced for testing
            objective_function='NSE'
        )
        
        # Validate results
        validation_metrics = validate_calibrated_model(best_params)
    else:
        print("SPOTPY not available. Install with: pip install spotpy")