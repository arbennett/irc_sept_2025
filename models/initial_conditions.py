"""
Initial condition optimization for the enhanced watershed model.

This module provides methods to estimate optimal initial conditions based on:
1. Warm-up period simulations
2. Steady-state approximations
3. Observational data analysis
4. Seasonal adjustments
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.enhanced_watershed_model import DualPathWatershedModel, convert_to_streamflow_m3s
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import calculate_metrics


class InitialConditionOptimizer:
    """
    Optimizer for initial conditions in the enhanced watershed model.

    Provides multiple strategies for estimating optimal initial conditions:
    - Warm-up period simulation
    - Steady-state approximation
    - Seasonal adjustment
    - Observational data analysis
    """

    def __init__(self, basin_id: int = 1557500, warmup_years: int = 2):
        """
        Initialize IC optimizer.

        Parameters
        ----------
        basin_id : int
            Target basin ID
        warmup_years : int
            Number of years for warm-up period
        """
        self.basin_id = basin_id
        self.warmup_years = warmup_years
        self.data_loader = CAMELSDataLoader()

    def estimate_seasonal_initial_conditions(self,
                                           start_date: str,
                                           parameters: Optional[Dict] = None) -> Dict[str, float]:
        """
        Estimate initial conditions based on seasonal patterns.

        Parameters
        ----------
        start_date : str
            Simulation start date (determines season)
        parameters : dict, optional
            Model parameters

        Returns
        -------
        dict
            Optimized initial conditions
        """
        start_month = pd.to_datetime(start_date).month

        # Load historical data for seasonal analysis
        historical_data = self.data_loader.load_basin_data(
            basin_id=self.basin_id,
            start_date='1980-01-01',
            end_date='2014-12-31'
        )

        dates = pd.to_datetime(historical_data['time'])
        months = dates.month

        # Calculate seasonal characteristics
        season_mask = (months == start_month)
        seasonal_precip = np.mean(historical_data['precipitation'][season_mask])
        seasonal_flow = np.mean(historical_data['streamflow'][season_mask])

        # Initialize model with default parameters
        model = DualPathWatershedModel(parameters)
        default_params = model.parameters

        # Estimate initial conditions based on seasonal patterns
        initial_conditions = {}

        # Snow storage - based on season and temperature
        if start_month in [12, 1, 2, 3]:  # Winter/early spring
            # Higher snow storage in winter months
            initial_conditions['snow_S0'] = min(25.0, seasonal_precip * 5)
        else:
            # Minimal snow storage in warm months
            initial_conditions['snow_S0'] = 0.0

        # Soil storage - based on seasonal moisture patterns
        if start_month in [3, 4, 5]:  # Spring - high moisture
            soil_factor = 1.2
        elif start_month in [6, 7, 8]:  # Summer - low moisture
            soil_factor = 0.6
        elif start_month in [9, 10, 11]:  # Fall - moderate moisture
            soil_factor = 0.8
        else:  # Winter - high moisture from snow
            soil_factor = 1.1

        initial_conditions['soil_S0'] = min(
            default_params['soil_Smax'] * 0.8,  # Max 80% of capacity
            default_params['soil_S0'] * soil_factor
        )

        # Routing storages - based on observed flow patterns
        flow_factor = seasonal_flow / np.mean(historical_data['streamflow'])

        initial_conditions['fast_S0'] = max(0.5, default_params['fast_S0'] * flow_factor)
        initial_conditions['slow_S0'] = max(5.0, default_params['slow_S0'] * flow_factor)

        return initial_conditions

    def optimize_with_warmup(self,
                           simulation_start: str,
                           simulation_end: str,
                           parameters: Optional[Dict] = None) -> Dict[str, float]:
        """
        Optimize initial conditions using warm-up period simulation.

        Parameters
        ----------
        simulation_start : str
            Main simulation start date
        simulation_end : str
            Main simulation end date
        parameters : dict, optional
            Model parameters

        Returns
        -------
        dict
            Optimized initial conditions from warm-up
        """
        # Calculate warm-up start date
        sim_start_date = pd.to_datetime(simulation_start)
        warmup_start_date = sim_start_date - pd.DateOffset(years=self.warmup_years)
        warmup_start_str = warmup_start_date.strftime('%Y-%m-%d')

        print(f"Running warm-up simulation: {warmup_start_str} to {simulation_start}")

        # Load warm-up data
        warmup_data = self.data_loader.load_basin_data(
            basin_id=self.basin_id,
            start_date=warmup_start_str,
            end_date=simulation_start
        )

        # Initialize model with seasonal initial conditions
        seasonal_ics = self.estimate_seasonal_initial_conditions(warmup_start_str, parameters)

        model = DualPathWatershedModel(parameters)
        model.set_parameters({**model.parameters, **seasonal_ics})

        # Run warm-up simulation
        try:
            warmup_sim = model.run(
                warmup_data['precipitation'],
                warmup_data['temperature_max'],
                warmup_data['temperature_min']
            )

            # Extract final states as optimized initial conditions
            final_states = model.get_states()

            optimized_ics = {
                'snow_S0': final_states['snow_storage'],
                'soil_S0': final_states['soil_storage'],
                'fast_S0': final_states['fast_storage'],
                'slow_S0': final_states['slow_storage']
            }

            print(f"✓ Warm-up completed successfully")
            print(f"Optimized ICs: Snow={optimized_ics['snow_S0']:.1f}, Soil={optimized_ics['soil_S0']:.1f}, "
                  f"Fast={optimized_ics['fast_S0']:.1f}, Slow={optimized_ics['slow_S0']:.1f}")

            return optimized_ics

        except Exception as e:
            print(f"⚠ Warm-up simulation failed: {e}")
            print("Falling back to seasonal initial conditions")
            return seasonal_ics

    def estimate_steady_state_conditions(self,
                                       avg_precip: float,
                                       avg_temp: float,
                                       parameters: Optional[Dict] = None) -> Dict[str, float]:
        """
        Estimate steady-state initial conditions.

        Parameters
        ----------
        avg_precip : float
            Average precipitation (mm/day)
        avg_temp : float
            Average temperature (°C)
        parameters : dict, optional
            Model parameters

        Returns
        -------
        dict
            Steady-state initial conditions
        """
        model = DualPathWatershedModel(parameters)
        params = model.parameters

        # Simple steady-state approximations

        # Snow storage - temperature dependent
        if avg_temp < 0:
            snow_steady = avg_precip * 10  # Accumulation
        else:
            snow_steady = 0.0  # No accumulation

        # Soil storage - balance between input and ET
        pet_approx = max(0, avg_temp * 0.08)
        net_input = avg_precip - pet_approx

        if net_input > 0:
            soil_steady = params['soil_Smax'] * 0.7  # High moisture
        else:
            soil_steady = params['soil_Smax'] * 0.3  # Low moisture

        # Routing storages - proportional to average flow generation
        flow_generation = max(0, net_input * 0.5)

        fast_steady = flow_generation / (params['fast_k'] * 30)  # Approximate residence time
        slow_steady = flow_generation / (params['slow_k'] * 30)

        return {
            'snow_S0': max(0, min(50, snow_steady)),
            'soil_S0': max(10, min(params['soil_Smax'], soil_steady)),
            'fast_S0': max(0.5, min(20, fast_steady)),
            'slow_S0': max(5, min(100, slow_steady))
        }

    def analyze_ic_sensitivity(self,
                             data: Dict,
                             parameters: Optional[Dict] = None,
                             ic_variations: int = 5) -> Dict[str, Dict]:
        """
        Analyze sensitivity to initial conditions.

        Parameters
        ----------
        data : dict
            Simulation data
        parameters : dict, optional
            Model parameters
        ic_variations : int
            Number of IC variations to test

        Returns
        -------
        dict
            Sensitivity analysis results
        """
        print("Analyzing initial condition sensitivity...")

        base_model = DualPathWatershedModel(parameters)
        base_params = base_model.parameters

        # Define IC variations
        ic_multipliers = np.linspace(0.2, 2.0, ic_variations)

        results = {}

        for ic_type in ['snow_S0', 'soil_S0', 'fast_S0', 'slow_S0']:
            results[ic_type] = {'multipliers': [], 'nse_values': [], 'rmse_values': []}

            for multiplier in ic_multipliers:
                # Create modified ICs
                modified_params = base_params.copy()
                modified_params[ic_type] = base_params[ic_type] * multiplier

                # Run simulation
                try:
                    test_model = DualPathWatershedModel(modified_params)
                    sim = test_model.run(
                        data['precipitation'],
                        data['temperature_max'],
                        data['temperature_min']
                    )
                    sim_m3s = convert_to_streamflow_m3s(sim, 1800.0)

                    # Calculate metrics
                    metrics = calculate_metrics(data['streamflow'], sim_m3s)

                    results[ic_type]['multipliers'].append(multiplier)
                    results[ic_type]['nse_values'].append(metrics['NSE'])
                    results[ic_type]['rmse_values'].append(metrics['RMSE'])

                except Exception as e:
                    print(f"  Failed for {ic_type} x{multiplier:.1f}: {e}")
                    continue

        return results

    def recommend_optimal_strategy(self,
                                 simulation_start: str,
                                 simulation_end: str,
                                 parameters: Optional[Dict] = None) -> Tuple[Dict, str]:
        """
        Recommend optimal initial condition strategy.

        Parameters
        ----------
        simulation_start : str
            Simulation start date
        simulation_end : str
            Simulation end date
        parameters : dict, optional
            Model parameters

        Returns
        -------
        tuple
            (optimal_initial_conditions, strategy_used)
        """
        print("Determining optimal initial condition strategy...")

        # Load simulation data for testing
        sim_data = self.data_loader.load_basin_data(
            basin_id=self.basin_id,
            start_date=simulation_start,
            end_date=simulation_end
        )

        strategies = {}

        # Strategy 1: Default (current)
        default_model = DualPathWatershedModel(parameters)
        strategies['default'] = {
            'ics': {k: v for k, v in default_model.parameters.items() if 'S0' in k},
            'description': 'Default fixed values'
        }

        # Strategy 2: Seasonal adjustment
        seasonal_ics = self.estimate_seasonal_initial_conditions(simulation_start, parameters)
        strategies['seasonal'] = {
            'ics': seasonal_ics,
            'description': 'Seasonal pattern-based'
        }

        # Strategy 3: Warm-up based (if feasible)
        sim_start_date = pd.to_datetime(simulation_start)
        earliest_date = pd.to_datetime('1980-01-01')
        warmup_possible = (sim_start_date - earliest_date).days > (self.warmup_years * 365)

        if warmup_possible:
            warmup_ics = self.optimize_with_warmup(simulation_start, simulation_end, parameters)
            strategies['warmup'] = {
                'ics': warmup_ics,
                'description': f'{self.warmup_years}-year warm-up based'
            }

        # Strategy 4: Steady-state approximation
        avg_precip = np.mean(sim_data['precipitation'])
        avg_temp = np.mean((sim_data['temperature_max'] + sim_data['temperature_min']) / 2)
        steady_ics = self.estimate_steady_state_conditions(avg_precip, avg_temp, parameters)
        strategies['steady_state'] = {
            'ics': steady_ics,
            'description': 'Steady-state approximation'
        }

        # Test each strategy (first 2 years for efficiency)
        test_length = min(730, len(sim_data['time']))  # Max 2 years
        test_data = {}
        for k, v in sim_data.items():
            if isinstance(v, np.ndarray):
                test_data[k] = v[:test_length]
            else:
                test_data[k] = v  # Keep non-array values (like basin_id)

        strategy_results = {}

        for strategy_name, strategy_info in strategies.items():
            try:
                test_model = DualPathWatershedModel(parameters)
                test_model.set_parameters({**test_model.parameters, **strategy_info['ics']})

                sim = test_model.run(
                    test_data['precipitation'],
                    test_data['temperature_max'],
                    test_data['temperature_min']
                )
                sim_m3s = convert_to_streamflow_m3s(sim, 1800.0)

                metrics = calculate_metrics(test_data['streamflow'], sim_m3s)

                strategy_results[strategy_name] = {
                    'nse': metrics['NSE'],
                    'rmse': metrics['RMSE'],
                    'ics': strategy_info['ics'],
                    'description': strategy_info['description']
                }

                print(f"  {strategy_name}: NSE={metrics['NSE']:.4f}, RMSE={metrics['RMSE']:.1f}")

            except Exception as e:
                print(f"  {strategy_name}: FAILED ({e})")
                strategy_results[strategy_name] = {'nse': -999, 'rmse': 999}

        # Select best strategy
        best_strategy = max(strategy_results.keys(),
                           key=lambda x: strategy_results[x]['nse'] if strategy_results[x]['nse'] > -999 else -999)

        best_result = strategy_results[best_strategy]

        print(f"\n✓ Best strategy: {best_strategy} ({best_result['description']})")
        print(f"  Performance: NSE={best_result['nse']:.4f}, RMSE={best_result['rmse']:.1f}")

        return best_result['ics'], best_strategy


def optimize_initial_conditions_for_calibration(basin_id: int = 1557500,
                                               cal_start: str = '1980-01-01',
                                               cal_end: str = '2000-12-31',
                                               parameters: Optional[Dict] = None) -> Dict[str, float]:
    """
    Optimize initial conditions specifically for calibration period.

    Parameters
    ----------
    basin_id : int
        Target basin ID
    cal_start : str
        Calibration start date
    cal_end : str
        Calibration end date
    parameters : dict, optional
        Model parameters

    Returns
    -------
    dict
        Optimized initial conditions for calibration
    """
    print("Optimizing initial conditions for calibration...")

    optimizer = InitialConditionOptimizer(basin_id, warmup_years=2)

    # Get optimal strategy for calibration period
    optimal_ics, strategy = optimizer.recommend_optimal_strategy(
        cal_start, cal_end, parameters
    )

    print(f"Recommended for calibration: {strategy}")
    for ic_name, ic_value in optimal_ics.items():
        print(f"  {ic_name}: {ic_value:.2f}")

    return optimal_ics


if __name__ == "__main__":
    # Test initial condition optimization
    optimizer = InitialConditionOptimizer(basin_id=1557500)

    # Test for 1985-1989 period
    optimal_ics, strategy = optimizer.recommend_optimal_strategy(
        simulation_start='1985-01-01',
        simulation_end='1989-12-31'
    )

    print(f"\nRecommended initial conditions for 1985-1989:")
    print(f"Strategy: {strategy}")
    for ic_name, ic_value in optimal_ics.items():
        print(f"  {ic_name}: {ic_value:.2f}")