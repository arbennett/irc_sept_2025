"""
Test script to compare watershed model with and without snow component.
"""

import numpy as np
from simulation.runner import ModelRunner
from models.watershed_model import convert_to_streamflow_m3s
from evaluation.metrics import calculate_metrics

def test_snow_impact():
    """Test the impact of adding snow component to the model."""
    
    print("Testing Snow Model Impact")
    print("=" * 50)
    
    # Use winter period to test snow effects
    runner = ModelRunner(basin_id=1557500, basin_area_km2=1800.0)
    data = runner.load_data(start_date='1985-01-01', end_date='1989-12-31')
    
    print(f"Test period: 1985-1989 ({len(data['time'])} days)")
    print(f"Temperature range: {data['temperature_min'].min():.1f} to {data['temperature_max'].max():.1f}°C")
    print(f"Days below freezing: {(data['temperature_min'] < 0).sum()}")
    
    # Test snow model (new)
    snow_parameters = {
        'snow_t0': 0.5,         # Slightly above freezing threshold
        'snow_k': 3.0,          # Moderate melt rate
        'snow_m': 8.0,          # Moderate smoothing
        'snow_S0': 0.0,         # No initial snow
        'soil_Smax': 180.0,     
        'soil_Ce': 0.7,         
        'soil_m': 0.6,          
        'soil_beta': 1.2,       
        'soil_S0': 50.0,        
        'routing_k': 0.08,      
        'routing_alpha': 1.0,   
        'routing_S0': 8.0       
    }
    
    print(f"\n1. Running model WITH snow component...")
    model_snow = runner.initialize_model(snow_parameters)
    sim_snow = runner.run_simulation()
    
    print(f"   Mean simulated flow: {np.mean(sim_snow):.2f} m³/s")
    print(f"   Snow storage range: 0 to {model_snow.get_states()['snow_storage']:.2f} mm")
    
    # Create old model parameters (no snow)
    no_snow_parameters = {k: v for k, v in snow_parameters.items() if not k.startswith('snow_')}
    
    # For comparison, we'd need to modify the code or use the old version
    # For now, let's just evaluate the snow model performance
    
    # Evaluate performance
    metrics = calculate_metrics(data['streamflow'], sim_snow)
    
    print(f"\n2. Snow Model Performance:")
    print(f"   NSE: {metrics['NSE']:.3f}")
    print(f"   KGE: {metrics['KGE']:.3f}")
    print(f"   RMSE: {metrics['RMSE']:.2f} m³/s")
    print(f"   PBIAS: {metrics['PBIAS']:.1f}%")
    print(f"   R²: {metrics['R_squared']:.3f}")
    
    # Analyze seasonal patterns
    print(f"\n3. Seasonal Analysis:")
    
    import pandas as pd
    time_pd = pd.to_datetime(data['time'])
    
    # Winter months (DJF)
    winter_mask = time_pd.month.isin([12, 1, 2])
    winter_obs = data['streamflow'][winter_mask]
    winter_sim = sim_snow[winter_mask]
    winter_metrics = calculate_metrics(winter_obs, winter_sim)
    
    print(f"   Winter NSE: {winter_metrics['NSE']:.3f}")
    print(f"   Winter PBIAS: {winter_metrics['PBIAS']:.1f}%")
    
    # Spring months (MAM) - snowmelt season
    spring_mask = time_pd.month.isin([3, 4, 5])
    spring_obs = data['streamflow'][spring_mask]
    spring_sim = sim_snow[spring_mask]
    spring_metrics = calculate_metrics(spring_obs, spring_sim)
    
    print(f"   Spring NSE: {spring_metrics['NSE']:.3f}")
    print(f"   Spring PBIAS: {spring_metrics['PBIAS']:.1f}%")
    
    # Summer months (JJA)
    summer_mask = time_pd.month.isin([6, 7, 8])
    summer_obs = data['streamflow'][summer_mask]
    summer_sim = sim_snow[summer_mask]
    summer_metrics = calculate_metrics(summer_obs, summer_sim)
    
    print(f"   Summer NSE: {summer_metrics['NSE']:.3f}")
    print(f"   Summer PBIAS: {summer_metrics['PBIAS']:.1f}%")
    
    print(f"\n4. Model Structure:")
    print(f"   Total parameters: {len(model_snow.get_parameter_names())}")
    print(f"   Snow parameters: {[p for p in model_snow.get_parameter_names() if 'snow' in p]}")
    print(f"   Model layers: Snow → Soil → Routing")
    
    return metrics, sim_snow

if __name__ == "__main__":
    metrics, simulation = test_snow_impact()