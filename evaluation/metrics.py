"""
Model evaluation metrics and diagnostic utilities.

This module provides performance metrics, diagnostic plots, and evaluation functions
for hydrological model assessment.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from typing import Dict, Optional, Tuple


def calculate_metrics(observed: np.ndarray, simulated: np.ndarray) -> Dict[str, float]:
    """
    Calculate comprehensive model performance metrics.
    
    Parameters
    ----------
    observed : np.ndarray
        Observed streamflow values
    simulated : np.ndarray
        Simulated streamflow values
        
    Returns
    -------
    dict
        Performance metrics dictionary
    """
    obs = np.array(observed)
    sim = np.array(simulated)
    
    # Remove NaN values
    valid_mask = ~(np.isnan(obs) | np.isnan(sim))
    obs = obs[valid_mask]
    sim = sim[valid_mask]
    
    if len(obs) == 0:
        return {metric: np.nan for metric in 
                ['NSE', 'KGE', 'RMSE', 'MAE', 'PBIAS', 'R_squared', 'Correlation']}
    
    # Nash-Sutcliffe Efficiency
    nse = 1 - np.sum((obs - sim)**2) / np.sum((obs - np.mean(obs))**2)
    
    # Kling-Gupta Efficiency
    r = np.corrcoef(obs, sim)[0, 1] if len(obs) > 1 else 0.0
    alpha = np.std(sim) / np.std(obs) if np.std(obs) > 0 else 1.0
    beta = np.mean(sim) / np.mean(obs) if np.mean(obs) > 0 else 1.0
    kge = 1 - np.sqrt((r - 1)**2 + (alpha - 1)**2 + (beta - 1)**2)
    
    # Root Mean Square Error
    rmse = np.sqrt(np.mean((obs - sim)**2))
    
    # Mean Absolute Error
    mae = np.mean(np.abs(obs - sim))
    
    # Percent Bias
    pbias = 100 * np.sum(sim - obs) / np.sum(obs) if np.sum(obs) != 0 else np.nan
    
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


def calculate_flow_metrics(observed: np.ndarray, simulated: np.ndarray) -> Dict[str, float]:
    """
    Calculate flow-specific metrics (high/low flow performance).
    
    Parameters
    ----------
    observed : np.ndarray
        Observed streamflow values
    simulated : np.ndarray
        Simulated streamflow values
        
    Returns
    -------
    dict
        Flow-specific metrics
    """
    obs = np.array(observed)
    sim = np.array(simulated)
    
    # Remove NaN values
    valid_mask = ~(np.isnan(obs) | np.isnan(sim))
    obs = obs[valid_mask]
    sim = sim[valid_mask]
    
    if len(obs) == 0:
        return {}
    
    # Define flow quantiles
    q95 = np.percentile(obs, 95)  # High flows
    q5 = np.percentile(obs, 5)    # Low flows
    
    # High flow indices
    high_flow_mask = obs >= q95
    if np.sum(high_flow_mask) > 0:
        nse_high = calculate_metrics(obs[high_flow_mask], sim[high_flow_mask])['NSE']
        pbias_high = calculate_metrics(obs[high_flow_mask], sim[high_flow_mask])['PBIAS']
    else:
        nse_high = np.nan
        pbias_high = np.nan
    
    # Low flow indices
    low_flow_mask = obs <= q5
    if np.sum(low_flow_mask) > 0:
        nse_low = calculate_metrics(obs[low_flow_mask], sim[low_flow_mask])['NSE']
        pbias_low = calculate_metrics(obs[low_flow_mask], sim[low_flow_mask])['PBIAS']
    else:
        nse_low = np.nan
        pbias_low = np.nan
    
    return {
        'NSE_high_flows': nse_high,
        'PBIAS_high_flows': pbias_high,
        'NSE_low_flows': nse_low,
        'PBIAS_low_flows': pbias_low,
        'Q95_observed': q95,
        'Q5_observed': q5
    }


def create_diagnostic_plots(observed: np.ndarray, 
                          simulated: np.ndarray,
                          time_array: Optional[np.ndarray] = None,
                          save_path: str = 'model_diagnostics.png',
                          title: str = 'Model Diagnostics') -> None:
    """
    Create comprehensive diagnostic plots for model evaluation.
    
    Parameters
    ----------
    observed : np.ndarray
        Observed streamflow values
    simulated : np.ndarray
        Simulated streamflow values
    time_array : np.ndarray, optional
        Time array for time series plots
    save_path : str
        Path to save the plot
    title : str
        Main plot title
    """
    obs = np.array(observed)
    sim = np.array(simulated)
    
    # Remove NaN values for plotting
    valid_mask = ~(np.isnan(obs) | np.isnan(sim))
    obs_clean = obs[valid_mask]
    sim_clean = sim[valid_mask]
    
    fig, axes = plt.subplots(2, 3, figsize=(15, 10))
    fig.suptitle(title, fontsize=16, fontweight='bold')
    
    # 1. Time series plot
    n_days = min(365, len(obs_clean))
    if time_array is not None and len(time_array) == len(obs):
        time_clean = time_array[valid_mask]
        x_axis = time_clean[:n_days]
    else:
        x_axis = np.arange(n_days)
    
    axes[0, 0].plot(x_axis, obs_clean[:n_days], 'b-', label='Observed', alpha=0.8)
    axes[0, 0].plot(x_axis, sim_clean[:n_days], 'r-', label='Simulated', alpha=0.8)
    axes[0, 0].set_xlabel('Time')
    axes[0, 0].set_ylabel('Streamflow (m³/s)')
    axes[0, 0].set_title('Time Series (First Year)')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    # 2. Scatter plot
    axes[0, 1].scatter(obs_clean, sim_clean, alpha=0.6, s=2)
    max_flow = max(np.max(obs_clean), np.max(sim_clean))
    axes[0, 1].plot([0, max_flow], [0, max_flow], 'k--', alpha=0.8)
    axes[0, 1].set_xlabel('Observed (m³/s)')
    axes[0, 1].set_ylabel('Simulated (m³/s)')
    axes[0, 1].set_title('Observed vs Simulated')
    axes[0, 1].grid(True, alpha=0.3)
    
    # Add R² to scatter plot
    metrics = calculate_metrics(obs_clean, sim_clean)
    axes[0, 1].text(0.05, 0.95, f'R² = {metrics["R_squared"]:.3f}', 
                    transform=axes[0, 1].transAxes,
                    bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    # 3. Residuals plot
    residuals = sim_clean - obs_clean
    axes[0, 2].scatter(obs_clean, residuals, alpha=0.6, s=2)
    axes[0, 2].axhline(y=0, color='k', linestyle='--', alpha=0.8)
    axes[0, 2].set_xlabel('Observed (m³/s)')
    axes[0, 2].set_ylabel('Residuals (m³/s)')
    axes[0, 2].set_title('Residual Plot')
    axes[0, 2].grid(True, alpha=0.3)
    
    # 4. Flow duration curves
    obs_sorted = np.sort(obs_clean)[::-1]
    sim_sorted = np.sort(sim_clean)[::-1]
    exceedance = np.arange(1, len(obs_sorted) + 1) / len(obs_sorted) * 100
    axes[1, 0].semilogy(exceedance, obs_sorted, 'b-', label='Observed', linewidth=2)
    axes[1, 0].semilogy(exceedance, sim_sorted, 'r-', label='Simulated', linewidth=2)
    axes[1, 0].set_xlabel('Exceedance Probability (%)')
    axes[1, 0].set_ylabel('Streamflow (m³/s)')
    axes[1, 0].set_title('Flow Duration Curve')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)
    
    # 5. Monthly comparison (if enough data)
    if len(obs_clean) >= 365:
        monthly_obs, monthly_sim = _calculate_monthly_means(obs_clean, sim_clean)
        months = np.arange(1, 13)
        
        axes[1, 1].bar(months - 0.2, monthly_obs, 0.4, label='Observed', alpha=0.7)
        axes[1, 1].bar(months + 0.2, monthly_sim, 0.4, label='Simulated', alpha=0.7)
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


def _calculate_monthly_means(obs: np.ndarray, sim: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Calculate monthly means from daily data."""
    n_years = len(obs) // 365
    obs_monthly = np.zeros(12)
    sim_monthly = np.zeros(12)
    
    for month in range(12):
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
    
    return obs_monthly, sim_monthly


def save_metrics_to_csv(metrics: Dict[str, float], 
                       filepath: str = 'model_metrics.csv',
                       additional_info: Optional[Dict] = None) -> None:
    """
    Save performance metrics to CSV file.
    
    Parameters
    ----------
    metrics : dict
        Performance metrics dictionary
    filepath : str
        Output CSV file path
    additional_info : dict, optional
        Additional information to include (e.g., model parameters, period)
    """
    # Combine metrics with additional info
    data = metrics.copy()
    if additional_info:
        data.update(additional_info)
    
    df = pd.DataFrame([data])
    df.to_csv(filepath, index=False)


def evaluate_model_performance(observed: np.ndarray,
                             simulated: np.ndarray,
                             time_array: Optional[np.ndarray] = None,
                             save_metrics: bool = True,
                             save_plots: bool = True,
                             metrics_file: str = 'model_metrics.csv',
                             plots_file: str = 'model_diagnostics.png',
                             title: str = 'Model Performance',
                             additional_info: Optional[Dict] = None) -> Dict[str, float]:
    """
    Complete model evaluation with metrics and plots.
    
    Parameters
    ----------
    observed : np.ndarray
        Observed streamflow values
    simulated : np.ndarray
        Simulated streamflow values
    time_array : np.ndarray, optional
        Time array for plots
    save_metrics : bool
        Whether to save metrics to CSV
    save_plots : bool
        Whether to save diagnostic plots
    metrics_file : str
        Metrics CSV filename
    plots_file : str
        Plots PNG filename
    title : str
        Plot title
    additional_info : dict, optional
        Additional info for metrics file
        
    Returns
    -------
    dict
        Performance metrics
    """
    # Calculate main metrics
    metrics = calculate_metrics(observed, simulated)
    
    # Calculate flow-specific metrics
    flow_metrics = calculate_flow_metrics(observed, simulated)
    metrics.update(flow_metrics)
    
    # Save plots
    if save_plots:
        create_diagnostic_plots(observed, simulated, time_array, plots_file, title)
    
    # Save metrics
    if save_metrics:
        save_metrics_to_csv(metrics, metrics_file, additional_info)
    
    return metrics