"""
Main script for watershed modeling using the modular SuperflexPy framework.

This script demonstrates the usage of the refactored modular structure for
watershed modeling, evaluation, and calibration.
"""

import sys
import os
from typing import Dict, Optional

# Add current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import modular components
from simulation.runner import ModelRunner, quick_simulation
from models.watershed_model import WatershedModel
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import evaluate_model_performance


def run_basic_simulation(basin_id: int = 1557500,
                        period: str = '1985-1989',
                        custom_parameters: Optional[Dict] = None) -> None:
    """
    Run a basic model simulation with evaluation.
    
    Parameters
    ----------
    basin_id : int
        Basin ID to simulate
    period : str
        Simulation period
    custom_parameters : dict, optional
        Custom model parameters
    """
    print(f"Running basic simulation for Basin {basin_id}")
    print(f"Period: {period}")
    print("-" * 50)
    
    # Use optimized parameters if none provided
    if custom_parameters is None:
        custom_parameters = {
            'snow_t0': 0.0,
            'snow_k': 2.0,
            'snow_m': 5.0,
            'snow_S0': 0.0,
            'soil_Smax': 200.0,
            'soil_Ce': 0.7,
            'soil_m': 0.6,
            'soil_beta': 1.2,
            'soil_S0': 60.0,
            'routing_k': 0.08,
            'routing_alpha': 1.0,
            'routing_S0': 10.0
        }
    
    # Run simulation using quick function
    simulated, metrics = quick_simulation(
        basin_id=basin_id,
        parameters=custom_parameters,
        period=period,
        save_results=True
    )
    
    # Print results
    print(f"\nSimulation Results:")
    print(f"NSE: {metrics['NSE']:.3f}")
    print(f"KGE: {metrics['KGE']:.3f}")
    print(f"RMSE: {metrics['RMSE']:.2f} m³/s")
    print(f"R²: {metrics['R_squared']:.3f}")
    print(f"PBIAS: {metrics['PBIAS']:.1f}%")
    
    if 'NSE_high_flows' in metrics:
        print(f"NSE (high flows): {metrics['NSE_high_flows']:.3f}")
        print(f"NSE (low flows): {metrics['NSE_low_flows']:.3f}")


def run_advanced_simulation(basin_id: int = 1557500) -> None:
    """
    Run advanced simulation with full ModelRunner capabilities.
    
    Parameters
    ----------
    basin_id : int
        Basin ID to simulate
    """
    print(f"Running advanced simulation for Basin {basin_id}")
    print("-" * 50)
    
    # Initialize model runner
    runner = ModelRunner(basin_id=basin_id, basin_area_km2=1800.0)
    
    # Load data
    data = runner.load_data(start_date='1985-01-01', end_date='1989-12-31')
    print(f"Loaded {len(data['time'])} days of data")
    
    # Get data summary
    stats = runner.get_data_summary()
    print(f"Mean precipitation: {stats['precipitation']['mean']:.2f} mm/day")
    print(f"Mean streamflow: {stats['streamflow']['mean']:.2f} m³/s")
    
    # Initialize model with custom parameters
    parameters = {
        'snow_t0': 0.0,
        'snow_k': 2.0,
        'snow_m': 5.0,
        'snow_S0': 0.0,
        'soil_Smax': 180.0,
        'soil_Ce': 0.75,
        'soil_m': 0.55,
        'soil_beta': 1.3,
        'soil_S0': 50.0,
        'routing_k': 0.09,
        'routing_alpha': 1.0,
        'routing_S0': 8.0
    }
    
    model = runner.initialize_model(parameters)
    print(f"Initialized model with {len(model.get_parameter_names())} parameters")
    
    # Run simulation
    simulated = runner.run_simulation()
    
    # Evaluate results
    metrics = runner.evaluate_simulation(
        simulated,
        save_results=True,
        output_prefix=f'advanced_basin_{basin_id}'
    )
    
    print(f"\nAdvanced Simulation Results:")
    print(f"NSE: {metrics['NSE']:.3f}")
    print(f"KGE: {metrics['KGE']:.3f}")
    print(f"RMSE: {metrics['RMSE']:.2f} m³/s")


def demonstrate_calibration_setup() -> None:
    """
    Demonstrate calibration setup (requires SPOTPY installation).
    """
    print("Demonstrating calibration setup")
    print("-" * 50)
    
    try:
        from calibration.spotpy_setup import WatershedCalibration, SPOTPY_AVAILABLE
        
        if not SPOTPY_AVAILABLE:
            print("SPOTPY not installed. To run calibration:")
            print("pip install spotpy")
            print("\nCalibration setup would include:")
            print("- Parameter bounds definition")
            print("- SCE-UA optimization algorithm")
            print("- Objective function calculation")
            print("- Uncertainty quantification")
            return
        
        # Initialize calibration setup (without running)
        calibrator = WatershedCalibration(basin_id=1557500)
        print(f"Calibration setup initialized for Basin {calibrator.basin_id}")
        print(f"Objective function: {calibrator.objective_function}")
        print(f"Calibration period: {len(calibrator.cal_data['time'])} days")
        print(f"Validation period: {len(calibrator.val_data['time'])} days")
        
        # Show parameter bounds
        model = WatershedModel()
        bounds = model.get_parameter_bounds()
        print("\nParameter bounds for calibration:")
        for param, (min_val, max_val) in bounds.items():
            print(f"  {param}: [{min_val:.3f}, {max_val:.3f}]")
        
        print("\nTo run full calibration:")
        print("from calibration.spotpy_setup import run_sce_calibration")
        print("best_params, results = run_sce_calibration(basin_id=1557500)")
        
    except ImportError as e:
        print(f"Calibration module import failed: {e}")


def run_data_exploration(basin_id: int = 1557500) -> None:
    """
    Explore CAMELS data for the basin.
    
    Parameters
    ----------
    basin_id : int
        Basin ID to explore
    """
    print(f"Exploring data for Basin {basin_id}")
    print("-" * 50)
    
    # Initialize data loader
    loader = CAMELSDataLoader()
    
    # Load data
    data = loader.load_basin_data(
        basin_id=basin_id,
        start_date='1980-01-01',
        end_date='2014-12-31'
    )
    
    # Get statistics
    stats = loader.get_data_statistics(data)
    
    print(f"Data period: {len(data['time'])} days")
    print(f"Basin ID: {data['basin_id']}")
    print(f"Dataset: {data['dataset']}")
    
    print("\nMeteorological variables:")
    for var in ['precipitation', 'temperature_max', 'temperature_min']:
        if var in stats:
            s = stats[var]
            print(f"  {var}: mean={s['mean']:.2f}, std={s['std']:.2f}, "
                  f"range=[{s['min']:.2f}, {s['max']:.2f}]")
    
    print(f"\nStreamflow statistics:")
    if 'streamflow' in stats:
        s = stats['streamflow']
        print(f"  Mean: {s['mean']:.2f} m³/s")
        print(f"  Standard deviation: {s['std']:.2f} m³/s")
        print(f"  Range: [{s['min']:.2f}, {s['max']:.2f}] m³/s")
        print(f"  Missing values: {s['n_missing']}")
    
    # Split data
    cal_data, val_data = loader.split_data(data)
    print(f"\nData split:")
    print(f"  Calibration: {len(cal_data['time'])} days")
    print(f"  Validation: {len(val_data['time'])} days")


def main():
    """Main function demonstrating the modular watershed modeling framework."""
    print("Modular Watershed Modeling Framework")
    print("====================================")
    print()
    
    # 1. Data exploration
    print("1. Data Exploration")
    run_data_exploration()
    print()
    
    # 2. Basic simulation
    print("2. Basic Simulation")
    run_basic_simulation()
    print()
    
    # 3. Advanced simulation
    print("3. Advanced Simulation")
    run_advanced_simulation()
    print()
    
    # 4. Calibration setup demonstration
    print("4. Calibration Setup")
    demonstrate_calibration_setup()
    print()
    
    print("Framework demonstration completed!")
    print("\nGenerated files:")
    print("- simulation_*.csv (metrics)")
    print("- simulation_*.png (diagnostic plots)")
    print("- advanced_basin_*.csv (advanced simulation metrics)")
    print("- advanced_basin_*.png (advanced simulation plots)")


if __name__ == "__main__":
    main()