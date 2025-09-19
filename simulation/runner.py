"""
Model simulation and runner utilities.

This module provides high-level interfaces for running watershed model simulations,
handling data preprocessing, model execution, and results postprocessing.
"""

import numpy as np
from typing import Dict, Optional, Tuple
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.watershed_model import WatershedModel, convert_to_streamflow_m3s
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import evaluate_model_performance


class ModelRunner:
    """
    High-level interface for running watershed model simulations.
    
    Handles data loading, model initialization, simulation execution,
    and results evaluation in a consistent workflow.
    """
    
    def __init__(self, 
                 data_path: str = 'camels_subset.nc',
                 basin_id: int = 1557500,
                 basin_area_km2: float = 1800.0):
        """
        Initialize model runner.
        
        Parameters
        ----------
        data_path : str
            Path to CAMELS data file
        basin_id : int
            Target basin ID for modeling
        basin_area_km2 : float
            Basin area in km² for unit conversion
        """
        self.data_loader = CAMELSDataLoader(data_path)
        self.basin_id = basin_id
        self.basin_area_km2 = basin_area_km2
        self.model = None
        self.data = None
        self.results = None
        
    def load_data(self,
                  start_date: str = '1985-01-01',
                  end_date: str = '1989-12-31',
                  dataset: str = 'daymet') -> Dict:
        """
        Load and store basin data.
        
        Parameters
        ----------
        start_date : str
            Start date for simulation period
        end_date : str
            End date for simulation period
        dataset : str
            Meteorological dataset to use
            
        Returns
        -------
        dict
            Loaded data dictionary
        """
        self.data = self.data_loader.load_basin_data(
            basin_id=self.basin_id,
            start_date=start_date,
            end_date=end_date,
            dataset=dataset
        )
        return self.data
    
    def initialize_model(self, parameters: Optional[Dict] = None) -> WatershedModel:
        """
        Initialize watershed model with parameters.
        
        Parameters
        ----------
        parameters : dict, optional
            Model parameters. If None, uses defaults.
            
        Returns
        -------
        WatershedModel
            Initialized model instance
        """
        self.model = WatershedModel(parameters)
        return self.model
    
    def run_simulation(self, timestep: float = 1.0) -> np.ndarray:
        """
        Run model simulation with loaded data.
        
        Parameters
        ----------
        timestep : float
            Model timestep in days
            
        Returns
        -------
        np.ndarray
            Simulated streamflow in m³/s
            
        Raises
        ------
        ValueError
            If model or data not initialized
        """
        if self.model is None:
            raise ValueError("Model not initialized. Call initialize_model() first.")
        if self.data is None:
            raise ValueError("Data not loaded. Call load_data() first.")
        
        # Run model simulation (returns mm/day)
        sim_mm_day = self.model.run(
            self.data['precipitation'],
            self.data['temperature_max'],
            self.data['temperature_min'],
            timestep=timestep
        )
        
        # Convert to m³/s
        sim_m3s = convert_to_streamflow_m3s(sim_mm_day, self.basin_area_km2)
        
        return sim_m3s
    
    def evaluate_simulation(self,
                          simulated: np.ndarray,
                          save_results: bool = True,
                          output_prefix: str = 'simulation',
                          additional_info: Optional[Dict] = None) -> Dict:
        """
        Evaluate simulation performance.
        
        Parameters
        ----------
        simulated : np.ndarray
            Simulated streamflow values
        save_results : bool
            Whether to save metrics and plots
        output_prefix : str
            Prefix for output files
        additional_info : dict, optional
            Additional information for metrics file
            
        Returns
        -------
        dict
            Performance metrics
        """
        if self.data is None:
            raise ValueError("Data not loaded.")
        
        metrics = evaluate_model_performance(
            observed=self.data['streamflow'],
            simulated=simulated,
            time_array=self.data['time'],
            save_metrics=save_results,
            save_plots=save_results,
            metrics_file=f'{output_prefix}_metrics.csv',
            plots_file=f'{output_prefix}_diagnostics.png',
            title=f'Basin {self.basin_id} - {output_prefix.title()}',
            additional_info=additional_info
        )
        
        return metrics
    
    def run_complete_simulation(self,
                              parameters: Optional[Dict] = None,
                              start_date: str = '1985-01-01',
                              end_date: str = '1989-12-31',
                              dataset: str = 'daymet',
                              timestep: float = 1.0,
                              save_results: bool = True,
                              output_prefix: str = 'simulation') -> Tuple[np.ndarray, Dict]:
        """
        Run complete simulation workflow.
        
        Parameters
        ----------
        parameters : dict, optional
            Model parameters
        start_date : str
            Simulation start date
        end_date : str
            Simulation end date
        dataset : str
            Meteorological dataset
        timestep : float
            Model timestep
        save_results : bool
            Whether to save results
        output_prefix : str
            Output file prefix
            
        Returns
        -------
        tuple
            (simulated_streamflow, performance_metrics)
        """
        # Load data
        self.load_data(start_date, end_date, dataset)
        
        # Initialize model
        self.initialize_model(parameters)
        
        # Run simulation
        simulated = self.run_simulation(timestep)
        
        # Prepare additional info for metrics
        additional_info = {
            'basin_id': self.basin_id,
            'basin_area_km2': self.basin_area_km2,
            'start_date': start_date,
            'end_date': end_date,
            'dataset': dataset,
            'n_days': len(simulated)
        }
        
        # Add model parameters to info
        if self.model:
            param_info = {f'param_{k}': v for k, v in self.model.parameters.items()}
            additional_info.update(param_info)
        
        # Evaluate performance
        metrics = self.evaluate_simulation(
            simulated, save_results, output_prefix, additional_info
        )
        
        # Store results
        self.results = {
            'simulated': simulated,
            'observed': self.data['streamflow'],
            'metrics': metrics,
            'parameters': self.model.parameters if self.model else None
        }
        
        return simulated, metrics
    
    def get_data_summary(self) -> Dict:
        """Get summary of loaded data."""
        if self.data is None:
            return {}
        
        return self.data_loader.get_data_statistics(self.data)
    
    def split_calibration_validation(self,
                                   cal_start: str = '1980-01-01',
                                   cal_end: str = '2000-12-31',
                                   val_start: str = '2001-01-01',
                                   val_end: str = '2014-12-31') -> Tuple[Dict, Dict]:
        """
        Split loaded data into calibration and validation periods.
        
        Parameters
        ----------
        cal_start, cal_end : str
            Calibration period dates
        val_start, val_end : str
            Validation period dates
            
        Returns
        -------
        tuple
            (calibration_data, validation_data)
        """
        if self.data is None:
            raise ValueError("Data not loaded.")
        
        return self.data_loader.split_data(
            self.data, cal_start, cal_end, val_start, val_end
        )


def quick_simulation(basin_id: int = 1557500,
                    parameters: Optional[Dict] = None,
                    period: str = '1985-1989',
                    save_results: bool = True) -> Tuple[np.ndarray, Dict]:
    """
    Quick simulation function for testing and experimentation.
    
    Parameters
    ----------
    basin_id : int
        Basin ID to simulate
    parameters : dict, optional
        Model parameters
    period : str
        Simulation period ('1985-1989', 'calibration', 'validation')
    save_results : bool
        Whether to save results
        
    Returns
    -------
    tuple
        (simulated_streamflow, metrics)
    """
    # Define periods
    periods = {
        '1985-1989': ('1985-01-01', '1989-12-31'),
        'calibration': ('1980-01-01', '2000-12-31'),
        'validation': ('2001-01-01', '2014-12-31')
    }
    
    if period not in periods:
        raise ValueError(f"Period must be one of {list(periods.keys())}")
    
    start_date, end_date = periods[period]
    
    # Run simulation
    runner = ModelRunner(basin_id=basin_id)
    simulated, metrics = runner.run_complete_simulation(
        parameters=parameters,
        start_date=start_date,
        end_date=end_date,
        save_results=save_results,
        output_prefix=f'basin_{basin_id}_{period}'
    )
    
    return simulated, metrics