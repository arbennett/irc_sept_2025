"""
Watershed model implementation using SuperflexPy for CAMELS Basin 1557500.

This module implements a hydrological model based on the basin characteristics analysis:
- Moderate runoff ratio (~0.2) indicating significant ET and storage
- Clear seasonal temperature patterns suggesting snow/rain dynamics
- Temperature range of 11.3°C requiring temperature-based processes

Model structure: UnsaturatedReservoir (soil) → PowerReservoir (routing)
"""

import numpy as np
import pandas as pd
import xarray as xr
import matplotlib.pyplot as plt
from superflexpy.framework.unit import Unit
from superflexpy.implementation.elements.hbv import PowerReservoir, UnsaturatedReservoir
from superflexpy.implementation.numerical_approximators.implicit_euler import ImplicitEulerPython
from superflexpy.implementation.root_finders.pegasus import PegasusPython


class WatershedModel:
    """Hydrological model for CAMELS Basin 1557500 using SuperflexPy framework."""
    
    def __init__(self, parameters=None):
        """
        Initialize watershed model with default or custom parameters.
        
        Parameters
        ----------
        parameters : dict, optional
            Model parameters. If None, uses default parameters optimized for Basin 1557500.
        """
        # Set default parameters based on basin characteristics
        if parameters is None:
            parameters = {
                'soil_Smax': 150.0,     # Maximum soil storage (mm)
                'soil_Ce': 1.2,         # ET coefficient
                'soil_m': 0.3,          # Infiltration smoothing
                'soil_beta': 1.8,       # Runoff generation exponent
                'soil_S0': 30.0,        # Initial soil storage (mm)
                'routing_k': 0.08,      # Routing coefficient (1/day)
                'routing_alpha': 1.0,   # Linear reservoir (alpha=1)
                'routing_S0': 5.0       # Initial routing storage
            }
        
        self.parameters = parameters
        self._build_model()
    
    def _build_model(self):
        """Build SuperflexPy model structure."""
        # Initialize numerical solver
        root_finder = PegasusPython()
        approximator = ImplicitEulerPython(root_finder=root_finder)
        
        # Soil moisture component (unsaturated reservoir)
        self.soil = UnsaturatedReservoir(
            parameters={
                'Smax': self.parameters['soil_Smax'],
                'Ce': self.parameters['soil_Ce'],
                'm': self.parameters['soil_m'],
                'beta': self.parameters['soil_beta']
            },
            states={'S0': self.parameters['soil_S0']},
            approximation=approximator,
            id='soil'
        )
        
        # Routing component (power reservoir for baseflow/quickflow)
        self.routing = PowerReservoir(
            parameters={
                'k': self.parameters['routing_k'],
                'alpha': self.parameters['routing_alpha']
            },
            states={'S0': self.parameters['routing_S0']},
            approximation=approximator,
            id='routing'
        )
        
        # Create model unit with layered structure
        self.model = Unit(
            layers=[[self.soil], [self.routing]],
            id='watershed'
        )
    
    def prepare_inputs(self, precipitation, temperature_max, temperature_min):
        """
        Prepare model inputs from meteorological data.
        
        Parameters
        ----------
        precipitation : array-like
            Daily precipitation (mm/day)
        temperature_max : array-like
            Daily maximum temperature (°C)
        temperature_min : array-like
            Daily minimum temperature (°C)
            
        Returns
        -------
        dict
            Model inputs formatted for SuperflexPy
        """
        # Calculate mean temperature
        temp_mean = (temperature_max + temperature_min) / 2
        
        # Temperature-based PET calculation adjusted for basin climate
        pet = np.maximum(0, temp_mean * 0.08)  # Reduced PET for better water balance
        
        # Format inputs for SuperflexPy (soil layer needs precipitation and PET)
        return [np.array(precipitation), np.array(pet)]
    
    def run(self, precipitation, temperature_max, temperature_min, timestep=1.0):
        """
        Run watershed model simulation.
        
        Parameters
        ----------
        precipitation : array-like
            Daily precipitation (mm/day)
        temperature_max : array-like
            Daily maximum temperature (°C)
        temperature_min : array-like
            Daily minimum temperature (°C)
        timestep : float, optional
            Model timestep in days (default: 1.0)
            
        Returns
        -------
        np.ndarray
            Simulated streamflow (mm/day equivalent)
        """
        # Prepare inputs
        inputs = self.prepare_inputs(precipitation, temperature_max, temperature_min)
        
        # Set model inputs and timestep
        self.model.set_input(inputs)
        self.model.set_timestep(timestep)
        
        # Run simulation
        outputs = self.model.get_output()
        
        # Extract streamflow (Unit returns list from last layer)
        streamflow = np.array(outputs[0]) if isinstance(outputs, list) else np.array(outputs)
        
        return streamflow
    
    def reset_states(self):
        """Reset model to initial states."""
        self.soil.set_states({'S0': self.parameters['soil_S0']})
        self.routing.set_states({'S0': self.parameters['routing_S0']})
    
    def get_states(self):
        """Get current model states."""
        return {
            'soil_storage': self.soil.get_states()['soil_S0'],
            'routing_storage': self.routing.get_states()['routing_S0']
        }
    
    def set_parameters(self, new_parameters):
        """Update model parameters and rebuild model."""
        self.parameters.update(new_parameters)
        self._build_model()


class CAMELSDataLoader:
    """Data loader for CAMELS dataset."""
    
    def __init__(self, data_path='camels_subset.nc'):
        """
        Initialize data loader.
        
        Parameters
        ----------
        data_path : str
            Path to CAMELS NetCDF file
        """
        self.ds = xr.open_dataset(data_path)
        self.basin_id = 1557500  # Target basin from analysis
        self.basin_idx = np.where(self.ds.hru.values == self.basin_id)[0][0]
    
    def load_data(self, start_date='1980-01-01', end_date='2014-12-31', dataset='daymet'):
        """
        Load and format data for model simulation.
        
        Parameters
        ----------
        start_date : str
            Start date for simulation period
        end_date : str
            End date for simulation period
        dataset : str
            Meteorological dataset to use ('daymet', 'maurer', 'nldas')
            
        Returns
        -------
        dict
            Dictionary containing meteorological and streamflow data
        """
        # Select dataset and basin
        met_data = self.ds.sel(dataset=dataset).isel(hru=self.basin_idx)
        flow_data = self.ds.streamflow.isel(hru=self.basin_idx)
        
        # Create time index
        time_index = pd.to_datetime(self.ds.time.values)
        
        # Create DataFrame
        data = pd.DataFrame({
            'time': time_index,
            'precipitation': met_data.prcp.values,
            'temperature_max': met_data.Tmax.values,
            'temperature_min': met_data.Tmin.values,
            'streamflow': flow_data.values
        })
        
        # Filter by date range
        mask = (data['time'] >= start_date) & (data['time'] <= end_date)
        data = data[mask].copy().reset_index(drop=True)
        
        return {
            'time': data['time'].values,
            'precipitation': data['precipitation'].values,
            'temperature_max': data['temperature_max'].values,
            'temperature_min': data['temperature_min'].values,
            'streamflow': data['streamflow'].values
        }


def calculate_metrics(observed, simulated):
    """
    Calculate model performance metrics.
    
    Parameters
    ----------
    observed : array-like
        Observed streamflow
    simulated : array-like
        Simulated streamflow
        
    Returns
    -------
    dict
        Performance metrics (NSE, KGE, RMSE, MAE, PBIAS, R²)
    """
    obs = np.array(observed)
    sim = np.array(simulated)
    
    # Nash-Sutcliffe Efficiency
    nse = 1 - np.sum((obs - sim)**2) / np.sum((obs - np.mean(obs))**2)
    
    # Kling-Gupta Efficiency
    r = np.corrcoef(obs, sim)[0, 1]
    alpha = np.std(sim) / np.std(obs)
    beta = np.mean(sim) / np.mean(obs)
    kge = 1 - np.sqrt((r - 1)**2 + (alpha - 1)**2 + (beta - 1)**2)
    
    # Root Mean Square Error
    rmse = np.sqrt(np.mean((obs - sim)**2))
    
    # Mean Absolute Error
    mae = np.mean(np.abs(obs - sim))
    
    # Percent Bias
    pbias = 100 * np.sum(sim - obs) / np.sum(obs)
    
    # Coefficient of Determination
    r_squared = r**2
    
    return {
        'NSE': nse, 
        'KGE': kge, 
        'RMSE': rmse, 
        'MAE': mae, 
        'PBIAS': pbias, 
        'R_squared': r_squared,
        'Correlation': r
    }


def save_metrics_to_csv(metrics, filepath='model_metrics.csv'):
    """
    Save performance metrics to CSV file.
    
    Parameters
    ----------
    metrics : dict
        Performance metrics dictionary
    filepath : str
        Output CSV file path
    """
    df = pd.DataFrame([metrics])
    df.to_csv(filepath, index=False)


def create_diagnostic_plots(observed, simulated, time_array=None, save_path='model_diagnostics.png'):
    """
    Create comprehensive diagnostic plots for model evaluation.
    
    Parameters
    ----------
    observed : array-like
        Observed streamflow
    simulated : array-like  
        Simulated streamflow
    time_array : array-like, optional
        Time array for time series plots
    save_path : str
        Path to save the plot
    """
    obs = np.array(observed)
    sim = np.array(simulated)
    
    fig, axes = plt.subplots(2, 3, figsize=(15, 10))
    fig.suptitle('Model Diagnostic Plots - Basin 1557500', fontsize=16, fontweight='bold')
    
    # 1. Time series plot (first year or first 365 days)
    n_days = min(365, len(obs))
    if time_array is not None:
        x_axis = time_array[:n_days]
        axes[0, 0].plot(x_axis, obs[:n_days], 'b-', label='Observed', alpha=0.8)
        axes[0, 0].plot(x_axis, sim[:n_days], 'r-', label='Simulated', alpha=0.8)
    else:
        axes[0, 0].plot(obs[:n_days], 'b-', label='Observed', alpha=0.8)
        axes[0, 0].plot(sim[:n_days], 'r-', label='Simulated', alpha=0.8)
    axes[0, 0].set_xlabel('Time')
    axes[0, 0].set_ylabel('Streamflow (m³/s)')
    axes[0, 0].set_title('Time Series (First Year)')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    # 2. Scatter plot
    axes[0, 1].scatter(obs, sim, alpha=0.6, s=2)
    max_flow = max(np.max(obs), np.max(sim))
    axes[0, 1].plot([0, max_flow], [0, max_flow], 'k--', alpha=0.8)
    axes[0, 1].set_xlabel('Observed (m³/s)')
    axes[0, 1].set_ylabel('Simulated (m³/s)')
    axes[0, 1].set_title('Observed vs Simulated')
    axes[0, 1].grid(True, alpha=0.3)
    
    # Add R² to scatter plot
    r_squared = np.corrcoef(obs, sim)[0, 1]**2
    axes[0, 1].text(0.05, 0.95, f'R² = {r_squared:.3f}', transform=axes[0, 1].transAxes,
                    bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    # 3. Residuals plot
    residuals = sim - obs
    axes[0, 2].scatter(obs, residuals, alpha=0.6, s=2)
    axes[0, 2].axhline(y=0, color='k', linestyle='--', alpha=0.8)
    axes[0, 2].set_xlabel('Observed (m³/s)')
    axes[0, 2].set_ylabel('Residuals (m³/s)')
    axes[0, 2].set_title('Residual Plot')
    axes[0, 2].grid(True, alpha=0.3)
    
    # 4. Flow duration curves
    obs_sorted = np.sort(obs)[::-1]
    sim_sorted = np.sort(sim)[::-1]
    exceedance = np.arange(1, len(obs_sorted) + 1) / len(obs_sorted) * 100
    axes[1, 0].semilogy(exceedance, obs_sorted, 'b-', label='Observed', linewidth=2)
    axes[1, 0].semilogy(exceedance, sim_sorted, 'r-', label='Simulated', linewidth=2)
    axes[1, 0].set_xlabel('Exceedance Probability (%)')
    axes[1, 0].set_ylabel('Streamflow (m³/s)')
    axes[1, 0].set_title('Flow Duration Curve')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)
    
    # 5. Monthly comparison (if enough data)
    if len(obs) >= 365:
        months = np.arange(1, 13)
        n_years = len(obs) // 365
        obs_monthly = np.zeros(12)
        sim_monthly = np.zeros(12)
        
        for month in range(12):
            # Simple monthly aggregation (every 30 days approximately)
            month_indices = []
            for year in range(n_years):
                start_idx = year * 365 + month * 30
                end_idx = min(start_idx + 30, (year + 1) * 365)
                month_indices.extend(range(start_idx, end_idx))
            
            if month_indices:
                valid_indices = [i for i in month_indices if i < len(obs)]
                if valid_indices:
                    obs_monthly[month] = np.mean(obs[valid_indices])
                    sim_monthly[month] = np.mean(sim[valid_indices])
        
        axes[1, 1].bar(months - 0.2, obs_monthly, 0.4, label='Observed', alpha=0.7)
        axes[1, 1].bar(months + 0.2, sim_monthly, 0.4, label='Simulated', alpha=0.7)
        axes[1, 1].set_xlabel('Month')
        axes[1, 1].set_ylabel('Mean Streamflow (m³/s)')
        axes[1, 1].set_title('Monthly Averages')
        axes[1, 1].set_xticks(months)
        axes[1, 1].legend()
        axes[1, 1].grid(True, alpha=0.3)
    else:
        axes[1, 1].text(0.5, 0.5, 'Insufficient data\nfor monthly analysis', 
                        ha='center', va='center', transform=axes[1, 1].transAxes)
        axes[1, 1].set_title('Monthly Averages')
    
    # 6. Histogram of residuals
    axes[1, 2].hist(residuals, bins=30, alpha=0.7, color='skyblue', edgecolor='black')
    axes[1, 2].axvline(x=0, color='k', linestyle='--', alpha=0.8)
    axes[1, 2].set_xlabel('Residuals (m³/s)')
    axes[1, 2].set_ylabel('Frequency')
    axes[1, 2].set_title('Residual Distribution')
    axes[1, 2].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()


def evaluate_model_performance(observed, simulated, time_array=None, 
                             save_metrics=True, save_plots=True,
                             metrics_file='model_metrics.csv',
                             plots_file='model_diagnostics.png'):
    """
    Complete model evaluation with metrics and plots.
    
    Parameters
    ----------
    observed : array-like
        Observed streamflow
    simulated : array-like
        Simulated streamflow  
    time_array : array-like, optional
        Time array for plots
    save_metrics : bool
        Whether to save metrics to CSV
    save_plots : bool
        Whether to save diagnostic plots
    metrics_file : str
        Metrics CSV filename
    plots_file : str
        Plots PNG filename
        
    Returns
    -------
    dict
        Performance metrics
    """
    metrics = calculate_metrics(observed, simulated)
    
    if save_plots:
        create_diagnostic_plots(observed, simulated, time_array, plots_file)
        
    if save_metrics:
        save_metrics_to_csv(metrics, metrics_file)
    
    return metrics


if __name__ == "__main__":
    # Example usage with comprehensive evaluation
    loader = CAMELSDataLoader()
    data = loader.load_data(start_date='1985-01-01', end_date='1989-12-31')
    
    # Final optimized parameters for Basin 1557500:
    # - Basin characteristics: moderate runoff ratio, temperature seasonality
    # - Target: improve NSE > 0, reduce PBIAS, maintain numerical stability
    parameters = {
        'soil_Smax': 200.0,     # Soil storage capacity
        'soil_Ce': 0.7,         # ET coefficient  
        'soil_m': 0.6,          # Infiltration parameter (avoid numerical issues)
        'soil_beta': 1.2,       # Runoff generation (>1 for numerical stability)
        'soil_S0': 60.0,        # Initial soil storage
        'routing_k': 0.08,      # Routing speed
        'routing_alpha': 1.0,   # Linear reservoir (numerical stability)
        'routing_S0': 10.0      # Initial routing storage
    }
    
    model = WatershedModel(parameters)
    streamflow_sim = model.run(
        data['precipitation'],
        data['temperature_max'], 
        data['temperature_min']
    )
    
    # Convert simulated streamflow from mm/day to m³/s
    # Basin area estimation from mean annual flow and precipitation balance
    # Mean annual precip ~1129mm, mean flow ~73 m³/s suggests area ~1800 km²
    area_km2 = 1800.0  # Increased area estimate based on water balance
    streamflow_m3s = streamflow_sim * area_km2 * 1000 / (24 * 3600)
    
    # Comprehensive model evaluation
    metrics = evaluate_model_performance(
        observed=data['streamflow'],
        simulated=streamflow_m3s, 
        time_array=data['time'],
        save_metrics=True,
        save_plots=True,
        metrics_file='basin_1557500_metrics.csv',
        plots_file='basin_1557500_diagnostics.png'
    )
    
    # Print summary results
    print(f"Basin 1557500 Model Performance Summary:")
    print(f"Simulation period: 1985-1989 ({len(data['streamflow'])} days)")
    print(f"NSE: {metrics['NSE']:.3f}")
    print(f"KGE: {metrics['KGE']:.3f}")  
    print(f"RMSE: {metrics['RMSE']:.2f} m³/s")
    print(f"R²: {metrics['R_squared']:.3f}")
    print(f"PBIAS: {metrics['PBIAS']:.1f}%")
    print(f"Mean observed flow: {np.mean(data['streamflow']):.2f} m³/s")
    print(f"Mean simulated flow: {np.mean(streamflow_m3s):.2f} m³/s")
    print(f"Metrics saved to: basin_1557500_metrics.csv")
    print(f"Diagnostic plots saved to: basin_1557500_diagnostics.png")