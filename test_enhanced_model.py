#!/usr/bin/env python3
"""
Test script to compare original vs enhanced watershed model.

This script tests the improved model structure and compares performance
with the original single-path model.
"""

import sys
import os
import numpy as np
import matplotlib.pyplot as plt

# Add current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from models.watershed_model import WatershedModel
from models.enhanced_watershed_model import DualPathWatershedModel, convert_to_streamflow_m3s
from data.camels_loader import CAMELSDataLoader
from evaluation.metrics import calculate_metrics, create_diagnostic_plots


def test_enhanced_model():
    """Test the enhanced dual-path model against original."""
    print("="*60)
    print("ENHANCED MODEL PERFORMANCE TEST")
    print("="*60)

    # Load test data
    print("Loading test data...")
    loader = CAMELSDataLoader()
    data = loader.load_basin_data(
        basin_id=1557500,
        start_date='1985-01-01',
        end_date='1989-12-31'
    )
    print(f"Loaded {len(data['time'])} days of data")

    # Test 1: Original Model with Default Parameters
    print("\n1. TESTING ORIGINAL MODEL")
    print("-" * 30)
    try:
        original_model = WatershedModel()
        original_sim = original_model.run(
            data['precipitation'],
            data['temperature_max'],
            data['temperature_min']
        )
        original_sim_m3s = convert_to_streamflow_m3s(original_sim, 1800.0)
        original_metrics = calculate_metrics(data['streamflow'], original_sim_m3s)

        print(f"Original Model Performance:")
        print(f"  NSE: {original_metrics['NSE']:.4f}")
        print(f"  KGE: {original_metrics['KGE']:.4f}")
        print(f"  RMSE: {original_metrics['RMSE']:.2f} m³/s")
        print(f"  PBIAS: {original_metrics['PBIAS']:.1f}%")

    except Exception as e:
        print(f"Original model failed: {e}")
        original_metrics = None
        original_sim_m3s = None

    # Test 2: Enhanced Model with Default Parameters
    print("\n2. TESTING ENHANCED DUAL-PATH MODEL")
    print("-" * 40)
    try:
        enhanced_model = DualPathWatershedModel()
        enhanced_sim = enhanced_model.run(
            data['precipitation'],
            data['temperature_max'],
            data['temperature_min']
        )
        enhanced_sim_m3s = convert_to_streamflow_m3s(enhanced_sim, 1800.0)
        enhanced_metrics = calculate_metrics(data['streamflow'], enhanced_sim_m3s)

        print(f"Enhanced Model Performance:")
        print(f"  NSE: {enhanced_metrics['NSE']:.4f}")
        print(f"  KGE: {enhanced_metrics['KGE']:.4f}")
        print(f"  RMSE: {enhanced_metrics['RMSE']:.2f} m³/s")
        print(f"  PBIAS: {enhanced_metrics['PBIAS']:.1f}%")

        # Create diagnostic plots for enhanced model
        create_diagnostic_plots(
            observed=data['streamflow'],
            simulated=enhanced_sim_m3s,
            time_array=data['time'],
            save_path='enhanced_model_diagnostics.png',
            title='Enhanced Dual-Path Model - Basin 1557500'
        )
        print(f"  Diagnostic plots saved: enhanced_model_diagnostics.png")

    except Exception as e:
        print(f"Enhanced model failed: {e}")
        enhanced_metrics = None
        enhanced_sim_m3s = None

    # Test 3: Compare Performance
    if original_metrics and enhanced_metrics:
        print("\n3. PERFORMANCE COMPARISON")
        print("=" * 30)
        print(f"{'Metric':<12} {'Original':<10} {'Enhanced':<10} {'Improvement':<12}")
        print("-" * 50)

        metrics_to_compare = ['NSE', 'KGE', 'RMSE', 'PBIAS']
        for metric in metrics_to_compare:
            orig_val = original_metrics[metric]
            enh_val = enhanced_metrics[metric]

            if metric == 'RMSE':
                # Lower is better for RMSE
                improvement = ((orig_val - enh_val) / orig_val) * 100
                arrow = "↓" if enh_val < orig_val else "↑"
            elif metric == 'PBIAS':
                # Closer to 0 is better for PBIAS
                improvement = ((abs(orig_val) - abs(enh_val)) / abs(orig_val)) * 100
                arrow = "↓" if abs(enh_val) < abs(orig_val) else "↑"
            else:
                # Higher is better for NSE, KGE
                improvement = ((enh_val - orig_val) / abs(orig_val)) * 100 if orig_val != 0 else 0
                arrow = "↑" if enh_val > orig_val else "↓"

            print(f"{metric:<12} {orig_val:<10.3f} {enh_val:<10.3f} {improvement:>+7.1f}% {arrow}")

    # Test 4: Analyze Flow Components
    if enhanced_sim_m3s is not None:
        print("\n4. ENHANCED MODEL FLOW ANALYSIS")
        print("-" * 35)

        # Get flow components
        enhanced_model.reset_states()
        enhanced_sim = enhanced_model.run(
            data['precipitation'],
            data['temperature_max'],
            data['temperature_min']
        )

        # Analyze states
        states = enhanced_model.get_states()
        print(f"Final model states:")
        for state_name, state_value in states.items():
            print(f"  {state_name}: {state_value:.2f} mm")

        # Calculate flow statistics
        print(f"\nFlow characteristics:")
        print(f"  Mean simulated flow: {np.mean(enhanced_sim_m3s):.2f} m³/s")
        print(f"  Mean observed flow: {np.mean(data['streamflow']):.2f} m³/s")
        print(f"  Flow ratio (sim/obs): {np.mean(enhanced_sim_m3s)/np.mean(data['streamflow']):.3f}")

        # Peak flow analysis
        obs_q95 = np.percentile(data['streamflow'], 95)
        sim_q95 = np.percentile(enhanced_sim_m3s, 95)
        print(f"  Q95 observed: {obs_q95:.2f} m³/s")
        print(f"  Q95 simulated: {sim_q95:.2f} m³/s")
        print(f"  High flow ratio: {sim_q95/obs_q95:.3f}")

    # Test 5: Numerical Stability Assessment
    print("\n5. NUMERICAL STABILITY TEST")
    print("-" * 30)

    # Test with extreme parameters
    test_params = [
        {'split_frac': 0.9, 'fast_k': 0.1, 'slow_k': 0.01},  # Very slow
        {'split_frac': 0.1, 'fast_k': 0.8, 'slow_k': 0.2},   # Very fast
        {'soil_Smax': 400.0, 'soil_Ce': 1.5},                # High ET
        {'soil_Smax': 100.0, 'soil_Ce': 0.3},                # Low ET
    ]

    stability_count = 0
    for i, params in enumerate(test_params):
        try:
            test_model = DualPathWatershedModel()
            test_model.set_parameters(params)
            test_sim = test_model.run(
                data['precipitation'][:365],  # Test with 1 year
                data['temperature_max'][:365],
                data['temperature_min'][:365]
            )
            if not np.any(np.isnan(test_sim)) and np.all(np.isfinite(test_sim)):
                stability_count += 1
                print(f"  Test {i+1}: PASSED")
            else:
                print(f"  Test {i+1}: FAILED (NaN/Inf values)")
        except Exception as e:
            print(f"  Test {i+1}: FAILED ({str(e)[:50]}...)")

    print(f"Stability score: {stability_count}/{len(test_params)} ({100*stability_count/len(test_params):.0f}%)")

    print("\n" + "="*60)
    print("ENHANCED MODEL TEST COMPLETED")
    print("="*60)

    # Summary recommendations
    print("\nRECOMMendations based on test results:")
    if enhanced_metrics and original_metrics:
        if enhanced_metrics['NSE'] > original_metrics['NSE']:
            print("✓ Enhanced model shows improved NSE performance")
        if enhanced_metrics['KGE'] > original_metrics['KGE']:
            print("✓ Enhanced model shows improved KGE performance")
        if abs(enhanced_metrics['PBIAS']) < abs(original_metrics['PBIAS']):
            print("✓ Enhanced model shows reduced bias")

        if enhanced_metrics['NSE'] > 0.5:
            print("✓ Enhanced model reaches 'GOOD' performance threshold")
        elif enhanced_metrics['NSE'] > 0.3:
            print("~ Enhanced model reaches 'ACCEPTABLE' performance threshold")
        else:
            print("⚠ Enhanced model still needs further improvement")

    if stability_count >= 3:
        print("✓ Enhanced model shows good numerical stability")
    else:
        print("⚠ Enhanced model needs stability improvements")

    return enhanced_metrics, original_metrics


def create_comparison_plot(original_sim, enhanced_sim, observed, time_array, save_path='model_comparison.png'):
    """Create comparison plot of original vs enhanced vs observed."""

    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle('Original vs Enhanced Model Comparison', fontsize=16, fontweight='bold')

    # Plot first year only for clarity
    n_days = min(365, len(observed))
    time_plot = time_array[:n_days] if time_array is not None else np.arange(n_days)

    # Time series comparison
    axes[0, 0].plot(time_plot, observed[:n_days], 'k-', label='Observed', linewidth=2, alpha=0.8)
    if original_sim is not None:
        axes[0, 0].plot(time_plot, original_sim[:n_days], 'b-', label='Original', linewidth=1.5, alpha=0.7)
    axes[0, 0].plot(time_plot, enhanced_sim[:n_days], 'r-', label='Enhanced', linewidth=1.5, alpha=0.7)
    axes[0, 0].set_xlabel('Time')
    axes[0, 0].set_ylabel('Streamflow (m³/s)')
    axes[0, 0].set_title('Time Series (First Year)')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)

    # Scatter plots
    if original_sim is not None:
        axes[0, 1].scatter(observed, original_sim, alpha=0.5, s=3, label='Original', color='blue')
    axes[0, 1].scatter(observed, enhanced_sim, alpha=0.5, s=3, label='Enhanced', color='red')
    max_flow = max(np.max(observed), np.max(enhanced_sim))
    axes[0, 1].plot([0, max_flow], [0, max_flow], 'k--', alpha=0.8)
    axes[0, 1].set_xlabel('Observed (m³/s)')
    axes[0, 1].set_ylabel('Simulated (m³/s)')
    axes[0, 1].set_title('Observed vs Simulated')
    axes[0, 1].legend()
    axes[0, 1].grid(True, alpha=0.3)

    # Flow duration curves
    obs_sorted = np.sort(observed)[::-1]
    enh_sorted = np.sort(enhanced_sim)[::-1]
    exceedance = np.arange(1, len(obs_sorted) + 1) / len(obs_sorted) * 100

    axes[1, 0].semilogy(exceedance, obs_sorted, 'k-', label='Observed', linewidth=2)
    if original_sim is not None:
        orig_sorted = np.sort(original_sim)[::-1]
        axes[1, 0].semilogy(exceedance, orig_sorted, 'b-', label='Original', linewidth=1.5)
    axes[1, 0].semilogy(exceedance, enh_sorted, 'r-', label='Enhanced', linewidth=1.5)
    axes[1, 0].set_xlabel('Exceedance Probability (%)')
    axes[1, 0].set_ylabel('Streamflow (m³/s)')
    axes[1, 0].set_title('Flow Duration Curves')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    # Model structure diagram (text)
    axes[1, 1].text(0.05, 0.95, 'ORIGINAL MODEL:', transform=axes[1, 1].transAxes,
                    fontweight='bold', va='top')
    axes[1, 1].text(0.05, 0.85, 'Snow → Soil → Routing', transform=axes[1, 1].transAxes, va='top')
    axes[1, 1].text(0.05, 0.75, '(Single flow path)', transform=axes[1, 1].transAxes, va='top')

    axes[1, 1].text(0.05, 0.55, 'ENHANCED MODEL:', transform=axes[1, 1].transAxes,
                    fontweight='bold', va='top')
    axes[1, 1].text(0.05, 0.45, 'Snow → Soil → Split:', transform=axes[1, 1].transAxes, va='top')
    axes[1, 1].text(0.05, 0.35, '  ├ Fast path (30%)', transform=axes[1, 1].transAxes, va='top')
    axes[1, 1].text(0.05, 0.25, '  └ Slow path (70%)', transform=axes[1, 1].transAxes, va='top')
    axes[1, 1].text(0.05, 0.15, '(Dual flow paths)', transform=axes[1, 1].transAxes, va='top')

    axes[1, 1].set_xlim(0, 1)
    axes[1, 1].set_ylim(0, 1)
    axes[1, 1].axis('off')
    axes[1, 1].set_title('Model Structure')

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()


if __name__ == "__main__":
    enhanced_metrics, original_metrics = test_enhanced_model()

    print(f"\n🔧 Enhanced model implementation completed!")
    print(f"   Use DualPathWatershedModel for improved performance.")
    print(f"   Next step: Calibrate the enhanced model for optimal results.")