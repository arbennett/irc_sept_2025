#!/usr/bin/env python3
"""
Test the impact of improved initial conditions on model performance.

This script compares the enhanced model with default vs optimized initial conditions
to demonstrate the importance of proper initialization.
"""

import sys
import os
import numpy as np
import matplotlib.pyplot as plt

# Add current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from models.enhanced_watershed_model import DualPathWatershedModel, convert_to_streamflow_m3s
from models.initial_conditions import InitialConditionOptimizer, optimize_initial_conditions_for_calibration
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import calculate_metrics, create_diagnostic_plots


def test_initial_conditions_impact():
    """Test impact of initial condition optimization on model performance."""
    print("="*70)
    print("INITIAL CONDITIONS IMPACT ASSESSMENT")
    print("="*70)

    # Load test data
    loader = CAMELSDataLoader()
    data = loader.load_basin_data(
        basin_id=1557500,
        start_date='1985-01-01',
        end_date='1989-12-31'
    )
    print(f"Loaded {len(data['time'])} days of data (1985-1989)")

    # Test 1: Default Initial Conditions
    print("\n1. TESTING DEFAULT INITIAL CONDITIONS")
    print("-" * 45)

    default_model = DualPathWatershedModel()
    default_ics = {k: v for k, v in default_model.parameters.items() if 'S0' in k}

    print("Default ICs:")
    for ic_name, ic_value in default_ics.items():
        print(f"  {ic_name}: {ic_value:.1f} mm")

    try:
        default_sim = default_model.run(
            data['precipitation'],
            data['temperature_max'],
            data['temperature_min']
        )
        default_sim_m3s = convert_to_streamflow_m3s(default_sim, 1800.0)
        default_metrics = calculate_metrics(data['streamflow'], default_sim_m3s)

        print(f"\nDefault IC Performance:")
        print(f"  NSE: {default_metrics['NSE']:.4f}")
        print(f"  KGE: {default_metrics['KGE']:.4f}")
        print(f"  RMSE: {default_metrics['RMSE']:.2f} m³/s")
        print(f"  PBIAS: {default_metrics['PBIAS']:.1f}%")

    except Exception as e:
        print(f"Default IC simulation failed: {e}")
        return

    # Test 2: Optimized Initial Conditions
    print("\n2. TESTING OPTIMIZED INITIAL CONDITIONS")
    print("-" * 48)

    optimizer = InitialConditionOptimizer(basin_id=1557500, warmup_years=2)
    optimal_ics, strategy = optimizer.recommend_optimal_strategy(
        simulation_start='1985-01-01',
        simulation_end='1989-12-31'
    )

    print(f"\nOptimal ICs ({strategy}):")
    for ic_name, ic_value in optimal_ics.items():
        print(f"  {ic_name}: {ic_value:.1f} mm")

    try:
        optimized_model = DualPathWatershedModel()
        optimized_model.set_parameters({**optimized_model.parameters, **optimal_ics})

        optimized_sim = optimized_model.run(
            data['precipitation'],
            data['temperature_max'],
            data['temperature_min']
        )
        optimized_sim_m3s = convert_to_streamflow_m3s(optimized_sim, 1800.0)
        optimized_metrics = calculate_metrics(data['streamflow'], optimized_sim_m3s)

        print(f"\nOptimized IC Performance:")
        print(f"  NSE: {optimized_metrics['NSE']:.4f}")
        print(f"  KGE: {optimized_metrics['KGE']:.4f}")
        print(f"  RMSE: {optimized_metrics['RMSE']:.2f} m³/s")
        print(f"  PBIAS: {optimized_metrics['PBIAS']:.1f}%")

    except Exception as e:
        print(f"Optimized IC simulation failed: {e}")
        return

    # Test 3: Performance Comparison
    print("\n3. INITIAL CONDITIONS IMPACT ANALYSIS")
    print("=" * 45)

    print(f"{'Metric':<12} {'Default':<10} {'Optimized':<10} {'Improvement':<12}")
    print("-" * 50)

    metrics_to_compare = ['NSE', 'KGE', 'RMSE', 'PBIAS']
    improvements = {}

    for metric in metrics_to_compare:
        default_val = default_metrics[metric]
        optimized_val = optimized_metrics[metric]

        if metric == 'RMSE':
            # Lower is better for RMSE
            improvement = ((default_val - optimized_val) / default_val) * 100
            arrow = "↓" if optimized_val < default_val else "↑"
        elif metric == 'PBIAS':
            # Closer to 0 is better for PBIAS
            improvement = ((abs(default_val) - abs(optimized_val)) / abs(default_val)) * 100
            arrow = "↓" if abs(optimized_val) < abs(default_val) else "↑"
        else:
            # Higher is better for NSE, KGE
            improvement = ((optimized_val - default_val) / abs(default_val)) * 100 if default_val != 0 else 0
            arrow = "↑" if optimized_val > default_val else "↓"

        improvements[metric] = improvement
        print(f"{metric:<12} {default_val:<10.3f} {optimized_val:<10.3f} {improvement:>+7.1f}% {arrow}")

    # Test 4: Temporal Analysis
    print("\n4. TEMPORAL IMPACT ANALYSIS")
    print("-" * 30)

    # Analyze first 100 days vs later period
    early_period = slice(0, 100)
    later_period = slice(100, 500)

    print("Early period (Days 1-100):")
    early_default = calculate_metrics(data['streamflow'][early_period], default_sim_m3s[early_period])
    early_optimized = calculate_metrics(data['streamflow'][early_period], optimized_sim_m3s[early_period])
    print(f"  Default NSE: {early_default['NSE']:.4f}")
    print(f"  Optimized NSE: {early_optimized['NSE']:.4f}")
    print(f"  Improvement: {((early_optimized['NSE'] - early_default['NSE'])/abs(early_default['NSE']))*100:+.1f}%")

    print("\nLater period (Days 101-500):")
    later_default = calculate_metrics(data['streamflow'][later_period], default_sim_m3s[later_period])
    later_optimized = calculate_metrics(data['streamflow'][later_period], optimized_sim_m3s[later_period])
    print(f"  Default NSE: {later_default['NSE']:.4f}")
    print(f"  Optimized NSE: {later_optimized['NSE']:.4f}")
    print(f"  Improvement: {((later_optimized['NSE'] - later_default['NSE'])/abs(later_default['NSE']))*100:+.1f}%")

    # Test 5: Create Comparison Plots
    print("\n5. GENERATING DIAGNOSTIC PLOTS")
    print("-" * 35)

    create_ic_comparison_plots(
        observed=data['streamflow'],
        default_sim=default_sim_m3s,
        optimized_sim=optimized_sim_m3s,
        time_array=data['time'],
        save_path='initial_conditions_comparison.png'
    )
    print("✓ Comparison plots saved: initial_conditions_comparison.png")

    # Test 6: Flow Component Analysis
    print("\n6. FLOW COMPONENT ANALYSIS")
    print("-" * 30)

    print("Model states at end of simulation:")
    print("Default model:")
    default_states = default_model.get_states()
    for state_name, state_value in default_states.items():
        print(f"  {state_name}: {state_value:.2f} mm")

    print("Optimized model:")
    optimized_states = optimized_model.get_states()
    for state_name, state_value in optimized_states.items():
        print(f"  {state_name}: {state_value:.2f} mm")

    # Summary
    print("\n" + "="*70)
    print("INITIAL CONDITIONS IMPACT SUMMARY")
    print("="*70)

    print(f"Best optimization strategy: {strategy}")
    print(f"Overall NSE improvement: {improvements['NSE']:+.1f}%")
    print(f"Overall RMSE improvement: {improvements['RMSE']:+.1f}%")

    if improvements['NSE'] > 5:
        print("✓ SIGNIFICANT improvement from IC optimization")
    elif improvements['NSE'] > 0:
        print("✓ MODERATE improvement from IC optimization")
    else:
        print("⚠ MINIMAL improvement from IC optimization")

    # Early vs late impact
    early_impact = ((early_optimized['NSE'] - early_default['NSE'])/abs(early_default['NSE']))*100
    late_impact = ((later_optimized['NSE'] - later_default['NSE'])/abs(later_default['NSE']))*100

    if early_impact > late_impact:
        print("📊 IC optimization has STRONGER impact in early simulation period")
    else:
        print("📊 IC optimization has CONSISTENT impact throughout simulation")

    print(f"\n🎯 Recommended for calibration:")
    print(f"   Use {strategy} initial conditions")
    print(f"   Expected NSE improvement: {improvements['NSE']:+.1f}%")

    return {
        'default_metrics': default_metrics,
        'optimized_metrics': optimized_metrics,
        'improvements': improvements,
        'optimal_ics': optimal_ics,
        'strategy': strategy
    }


def create_ic_comparison_plots(observed, default_sim, optimized_sim, time_array, save_path='ic_comparison.png'):
    """Create comparison plots for default vs optimized initial conditions."""

    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    fig.suptitle('Initial Conditions Impact: Default vs Optimized', fontsize=16, fontweight='bold')

    # Plot first 365 days for clarity
    n_days = min(365, len(observed))
    time_plot = time_array[:n_days] if time_array is not None else np.arange(n_days)

    # Time series comparison (first year)
    axes[0, 0].plot(time_plot, observed[:n_days], 'k-', label='Observed', linewidth=2, alpha=0.8)
    axes[0, 0].plot(time_plot, default_sim[:n_days], 'b-', label='Default ICs', linewidth=1.5, alpha=0.7)
    axes[0, 0].plot(time_plot, optimized_sim[:n_days], 'r-', label='Optimized ICs', linewidth=1.5, alpha=0.7)
    axes[0, 0].set_xlabel('Time')
    axes[0, 0].set_ylabel('Streamflow (m³/s)')
    axes[0, 0].set_title('Time Series (First Year)')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)

    # Zoom on first 60 days to show IC impact
    axes[0, 1].plot(time_plot[:60], observed[:60], 'k-', label='Observed', linewidth=2, alpha=0.8)
    axes[0, 1].plot(time_plot[:60], default_sim[:60], 'b-', label='Default ICs', linewidth=1.5, alpha=0.7)
    axes[0, 1].plot(time_plot[:60], optimized_sim[:60], 'r-', label='Optimized ICs', linewidth=1.5, alpha=0.7)
    axes[0, 1].set_xlabel('Time')
    axes[0, 1].set_ylabel('Streamflow (m³/s)')
    axes[0, 1].set_title('Early Period (First 60 Days)')
    axes[0, 1].legend()
    axes[0, 1].grid(True, alpha=0.3)

    # Scatter plots
    axes[0, 2].scatter(observed, default_sim, alpha=0.5, s=3, label='Default ICs', color='blue')
    axes[0, 2].scatter(observed, optimized_sim, alpha=0.5, s=3, label='Optimized ICs', color='red')
    max_flow = max(np.max(observed), np.max(optimized_sim))
    axes[0, 2].plot([0, max_flow], [0, max_flow], 'k--', alpha=0.8)
    axes[0, 2].set_xlabel('Observed (m³/s)')
    axes[0, 2].set_ylabel('Simulated (m³/s)')
    axes[0, 2].set_title('Observed vs Simulated')
    axes[0, 2].legend()
    axes[0, 2].grid(True, alpha=0.3)

    # Flow duration curves
    obs_sorted = np.sort(observed)[::-1]
    default_sorted = np.sort(default_sim)[::-1]
    optimized_sorted = np.sort(optimized_sim)[::-1]
    exceedance = np.arange(1, len(obs_sorted) + 1) / len(obs_sorted) * 100

    axes[1, 0].semilogy(exceedance, obs_sorted, 'k-', label='Observed', linewidth=2)
    axes[1, 0].semilogy(exceedance, default_sorted, 'b-', label='Default ICs', linewidth=1.5)
    axes[1, 0].semilogy(exceedance, optimized_sorted, 'r-', label='Optimized ICs', linewidth=1.5)
    axes[1, 0].set_xlabel('Exceedance Probability (%)')
    axes[1, 0].set_ylabel('Streamflow (m³/s)')
    axes[1, 0].set_title('Flow Duration Curves')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    # Residuals comparison
    default_residuals = default_sim - observed
    optimized_residuals = optimized_sim - observed

    axes[1, 1].scatter(observed, default_residuals, alpha=0.5, s=3, label='Default ICs', color='blue')
    axes[1, 1].scatter(observed, optimized_residuals, alpha=0.5, s=3, label='Optimized ICs', color='red')
    axes[1, 1].axhline(y=0, color='k', linestyle='--', alpha=0.8)
    axes[1, 1].set_xlabel('Observed (m³/s)')
    axes[1, 1].set_ylabel('Residuals (m³/s)')
    axes[1, 1].set_title('Residual Comparison')
    axes[1, 1].legend()
    axes[1, 1].grid(True, alpha=0.3)

    # Performance metrics bar chart
    default_metrics = calculate_metrics(observed, default_sim)
    optimized_metrics = calculate_metrics(observed, optimized_sim)

    metrics = ['NSE', 'KGE', 'R_squared']
    default_values = [default_metrics[m] for m in metrics]
    optimized_values = [optimized_metrics[m] for m in metrics]

    x = np.arange(len(metrics))
    width = 0.35

    axes[1, 2].bar(x - width/2, default_values, width, label='Default ICs', alpha=0.7, color='blue')
    axes[1, 2].bar(x + width/2, optimized_values, width, label='Optimized ICs', alpha=0.7, color='red')
    axes[1, 2].set_xlabel('Metrics')
    axes[1, 2].set_ylabel('Value')
    axes[1, 2].set_title('Performance Metrics')
    axes[1, 2].set_xticks(x)
    axes[1, 2].set_xticklabels(metrics)
    axes[1, 2].legend()
    axes[1, 2].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()


if __name__ == "__main__":
    results = test_initial_conditions_impact()

    print(f"\n🚀 Initial condition optimization completed!")
    print(f"   Strategy: {results['strategy']}")
    print(f"   NSE improvement: {results['improvements']['NSE']:+.1f}%")
    print(f"   Ready for enhanced calibration with optimized ICs.")