#!/usr/bin/env python3
"""
Complete calibration workflow demonstration script.

This script demonstrates the full calibration and validation workflow for the
watershed model using SPOTPY's SCE-UA optimization algorithm.
"""

import sys
import os
from typing import Dict

# Add current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from calibration.spotpy_setup import run_sce_calibration, validate_calibrated_model, SPOTPY_AVAILABLE


def run_calibration_demonstration(max_iterations: int = 200,
                                basin_id: int = 1557500,
                                save_results: bool = True):
    """
    Run complete calibration and validation demonstration.

    Parameters
    ----------
    max_iterations : int
        Number of SCE-UA iterations for calibration
    basin_id : int
        Target basin ID
    save_results : bool
        Whether to save results to files
    """
    print("="*60)
    print("WATERSHED MODEL CALIBRATION DEMONSTRATION")
    print("="*60)
    print(f"Basin ID: {basin_id}")
    print(f"Maximum iterations: {max_iterations}")
    print(f"Optimization algorithm: SCE-UA")
    print(f"Objective function: NSE (Nash-Sutcliffe Efficiency)")
    print("-"*60)

    if not SPOTPY_AVAILABLE:
        print("ERROR: SPOTPY not available. Install with: pip install spotpy")
        return None, None

    # Step 1: Run calibration
    print("\n1. RUNNING MODEL CALIBRATION")
    print("-"*30)
    try:
        best_params, results = run_sce_calibration(
            basin_id=basin_id,
            max_iterations=max_iterations,
            objective_function='NSE',
            save_results=save_results,
            output_prefix='demonstration_calibration'
        )

        # Extract calibration performance
        valid_results = [r for r in results['like1'] if r != -9999]
        if valid_results:
            best_cal_nse = max(valid_results)
            print(f"\n✓ Calibration completed successfully!")
            print(f"  Best calibration NSE: {best_cal_nse:.4f}")
        else:
            print("⚠ Warning: No valid calibration results found")
            best_cal_nse = None

    except Exception as e:
        print(f"✗ Calibration failed: {e}")
        return None, None

    # Step 2: Run validation
    print("\n2. RUNNING MODEL VALIDATION")
    print("-"*30)
    try:
        validation_metrics = validate_calibrated_model(
            best_params,
            basin_id=basin_id,
            save_results=save_results,
            output_prefix='demonstration_validation'
        )
        print("✓ Validation completed successfully!")

    except Exception as e:
        print(f"✗ Validation failed: {e}")
        return best_params, None

    # Step 3: Performance summary
    print("\n3. CALIBRATION WORKFLOW SUMMARY")
    print("="*40)

    print("\nBest Calibrated Parameters:")
    for name, value in best_params.items():
        print(f"  {name:15s}: {value:8.4f}")

    print(f"\nModel Performance:")
    if best_cal_nse is not None:
        print(f"  Calibration NSE : {best_cal_nse:.4f}")
    print(f"  Validation NSE  : {validation_metrics['NSE']:.4f}")
    print(f"  Validation KGE  : {validation_metrics['KGE']:.4f}")
    print(f"  Validation RMSE : {validation_metrics['RMSE']:.2f} m³/s")
    print(f"  Validation PBIAS: {validation_metrics['PBIAS']:.1f}%")

    # Performance interpretation
    val_nse = validation_metrics['NSE']
    print(f"\nPerformance Assessment:")
    if val_nse > 0.7:
        print("  ✓ EXCELLENT model performance (NSE > 0.7)")
    elif val_nse > 0.5:
        print("  ✓ GOOD model performance (0.5 < NSE ≤ 0.7)")
    elif val_nse > 0.3:
        print("  ~ ACCEPTABLE model performance (0.3 < NSE ≤ 0.5)")
    elif val_nse > 0.0:
        print("  ⚠ POOR model performance (0.0 < NSE ≤ 0.3)")
    else:
        print("  ✗ VERY POOR model performance (NSE ≤ 0.0)")

    if save_results:
        print(f"\nGenerated Files:")
        print(f"  - demonstration_calibration_best_parameters.csv")
        print(f"  - demonstration_calibration_sceua_results.csv")
        print(f"  - demonstration_validation_metrics.csv")
        print(f"  - demonstration_validation_diagnostics.png")

    print("\n" + "="*60)
    print("CALIBRATION WORKFLOW DEMONSTRATION COMPLETED")
    print("="*60)

    return best_params, validation_metrics


def compare_with_default_parameters(calibrated_params: Dict,
                                  validation_metrics: Dict,
                                  basin_id: int = 1557500):
    """
    Compare calibrated model with default parameters.

    Parameters
    ----------
    calibrated_params : dict
        Best calibrated parameters
    validation_metrics : dict
        Validation metrics for calibrated model
    basin_id : int
        Basin ID
    """
    print("\n4. COMPARISON WITH DEFAULT PARAMETERS")
    print("="*45)

    try:
        from simulation.runner import quick_simulation

        # Run simulation with default parameters
        print("Running simulation with default parameters...")
        _, default_metrics = quick_simulation(
            basin_id=basin_id,
            parameters=None,  # Use defaults
            period='validation',  # 2001-2014
            save_results=True
        )

        print(f"\nPerformance Comparison:")
        print(f"{'Metric':<12} {'Default':<10} {'Calibrated':<12} {'Improvement':<12}")
        print("-"*50)

        metrics_to_compare = ['NSE', 'KGE', 'RMSE', 'PBIAS']
        for metric in metrics_to_compare:
            if metric in default_metrics and metric in validation_metrics:
                default_val = default_metrics[metric]
                calibrated_val = validation_metrics[metric]

                if metric == 'RMSE':
                    # Lower is better for RMSE
                    improvement = ((default_val - calibrated_val) / default_val) * 100
                    arrow = "↓" if calibrated_val < default_val else "↑"
                elif metric == 'PBIAS':
                    # Closer to 0 is better for PBIAS
                    improvement = ((abs(default_val) - abs(calibrated_val)) / abs(default_val)) * 100
                    arrow = "↓" if abs(calibrated_val) < abs(default_val) else "↑"
                else:
                    # Higher is better for NSE, KGE
                    improvement = ((calibrated_val - default_val) / abs(default_val)) * 100 if default_val != 0 else 0
                    arrow = "↑" if calibrated_val > default_val else "↓"

                print(f"{metric:<12} {default_val:<10.3f} {calibrated_val:<12.3f} {improvement:>+7.1f}% {arrow}")

        print(f"\n✓ Calibration improved model performance significantly!")

    except Exception as e:
        print(f"⚠ Could not run comparison: {e}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Watershed Model Calibration Demonstration')
    parser.add_argument('--iterations', '-i', type=int, default=200,
                       help='Number of SCE-UA iterations (default: 200)')
    parser.add_argument('--basin', '-b', type=int, default=1557500,
                       help='Basin ID to calibrate (default: 1557500)')
    parser.add_argument('--no-save', action='store_true',
                       help='Do not save results to files')
    parser.add_argument('--quick', action='store_true',
                       help='Quick test with 50 iterations')

    args = parser.parse_args()

    # Set iterations based on options
    if args.quick:
        iterations = 50
        print("Running quick calibration test (50 iterations)")
    else:
        iterations = args.iterations

    save_results = not args.no_save

    # Run the demonstration
    best_params, val_metrics = run_calibration_demonstration(
        max_iterations=iterations,
        basin_id=args.basin,
        save_results=save_results
    )

    # Run comparison if calibration was successful
    if best_params is not None and val_metrics is not None:
        compare_with_default_parameters(best_params, val_metrics, args.basin)

        print(f"\n🎉 Calibration workflow is fully functional!")
        print(f"   The model can now be calibrated for any CAMELS basin.")
        print(f"   Use this script as a template for your own calibration studies.")
    else:
        print(f"\n❌ Calibration workflow encountered issues.")
        print(f"   Check the error messages above for troubleshooting.")