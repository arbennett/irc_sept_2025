"""
SuperflexPy-based watershed model for CAMELS Basin 1557500.

This module contains the core model definition using SuperflexPy framework.
Model structure: SnowReservoir (snow) → UnsaturatedReservoir (soil) → PowerReservoir (routing)
"""

import numpy as np
from superflexpy.framework.unit import Unit
from superflexpy.implementation.elements.hbv import PowerReservoir, UnsaturatedReservoir
from superflexpy.implementation.elements.thur_model_hess import SnowReservoir
from superflexpy.implementation.numerical_approximators.implicit_euler import ImplicitEulerPython
from superflexpy.implementation.root_finders.pegasus import PegasusPython


class WatershedModel:
    """
    Hydrological model for CAMELS Basin 1557500 using SuperflexPy framework.
    
    The model represents key hydrological processes:
    - Snow accumulation and temperature-based melt
    - Soil moisture dynamics with evapotranspiration  
    - Routing/baseflow generation
    
    Based on basin characteristics:
    - Moderate runoff ratio (~0.2)
    - Clear temperature seasonality (11.3°C range)
    - Flow variability (CV=1.45) indicating storage buffering
    """
    
    def __init__(self, parameters=None):
        """
        Initialize watershed model.
        
        Parameters
        ----------
        parameters : dict, optional
            Model parameters. If None, uses default parameters.
        """
        self.parameters = parameters or self._get_default_parameters()
        self._build_model()
    
    def _get_default_parameters(self):
        """Get default model parameters optimized for Basin 1557500."""
        return {
            'snow_t0': 0.0,         # Snow/rain threshold temperature (°C)
            'snow_k': 2.0,          # Degree-day melt factor (mm/°C/day)
            'snow_m': 5.0,          # Smoothing parameter for melt
            'snow_S0': 0.0,         # Initial snow storage (mm)
            'soil_Smax': 200.0,     # Soil storage capacity (mm)
            'soil_Ce': 0.7,         # ET coefficient  
            'soil_m': 0.6,          # Infiltration parameter
            'soil_beta': 1.2,       # Runoff generation exponent
            'soil_S0': 60.0,        # Initial soil storage (mm)
            'routing_k': 0.08,      # Routing coefficient (1/day)
            'routing_alpha': 1.0,   # Reservoir exponent
            'routing_S0': 10.0      # Initial routing storage
        }
    
    def _build_model(self):
        """Build SuperflexPy model structure."""
        # Initialize numerical solver
        root_finder = PegasusPython()
        approximator = ImplicitEulerPython(root_finder=root_finder)
        
        # Snow component
        self.snow = SnowReservoir(
            parameters={
                't0': self.parameters['snow_t0'],
                'k': self.parameters['snow_k'],
                'm': self.parameters['snow_m']
            },
            states={'S0': self.parameters['snow_S0']},
            approximation=approximator,
            id='snow'
        )
        
        # Soil moisture component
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
        
        # Routing component  
        self.routing = PowerReservoir(
            parameters={
                'k': self.parameters['routing_k'],
                'alpha': self.parameters['routing_alpha']
            },
            states={'S0': self.parameters['routing_S0']},
            approximation=approximator,
            id='routing'
        )
        
        # Create separate units due to input/output complexity
        # Snow unit: receives [precipitation, temperature]
        self.snow_unit = Unit(layers=[[self.snow]], id='snowunit')
        
        # Soil-routing unit: receives [rain+melt, PET] 
        self.soil_routing_unit = Unit(
            layers=[[self.soil], [self.routing]], 
            id='soilroutingunit'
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
        list
            Model inputs [precipitation, temperature] for snow reservoir
        """
        temp_mean = (temperature_max + temperature_min) / 2
        # Store temperature and PET for later use in soil layer
        self._temperature = np.array(temp_mean)
        self._pet = np.maximum(0, temp_mean * 0.08)  # Temperature-based PET
        
        # Snow reservoir needs precipitation and temperature
        return [np.array(precipitation), np.array(temp_mean)]
    
    def run(self, precipitation, temperature_max, temperature_min, timestep=1.0):
        """
        Run model simulation.
        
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
        snow_inputs = self.prepare_inputs(precipitation, temperature_max, temperature_min)
        
        # Step 1: Run snow unit
        self.snow_unit.set_input(snow_inputs)
        self.snow_unit.set_timestep(timestep)
        snow_outputs = self.snow_unit.get_output()
        
        # Extract rain + melt from snow unit
        rain_plus_melt = np.array(snow_outputs[0]) if isinstance(snow_outputs, list) else np.array(snow_outputs)
        
        # Step 2: Prepare soil inputs (rain+melt and PET)
        soil_inputs = [rain_plus_melt, self._pet]
        
        # Step 3: Run soil-routing unit
        self.soil_routing_unit.set_input(soil_inputs)
        self.soil_routing_unit.set_timestep(timestep)
        final_outputs = self.soil_routing_unit.get_output()
        
        # Extract final streamflow
        streamflow = np.array(final_outputs[0]) if isinstance(final_outputs, list) else np.array(final_outputs)
        
        return streamflow
    
    def reset_states(self):
        """Reset model to initial states."""
        self.snow.set_states({'snow_S0': self.parameters['snow_S0']})
        self.soil.set_states({'soil_S0': self.parameters['soil_S0']})
        self.routing.set_states({'routing_S0': self.parameters['routing_S0']})
    
    def get_states(self):
        """Get current model states."""
        return {
            'snow_storage': self.snow.get_states()['snow_S0'],
            'soil_storage': self.soil.get_states()['soil_S0'],
            'routing_storage': self.routing.get_states()['routing_S0']
        }
    
    def set_parameters(self, new_parameters):
        """Update model parameters and rebuild model."""
        self.parameters.update(new_parameters)
        self._build_model()
    
    def get_parameter_names(self):
        """Get list of calibratable parameter names."""
        return list(self.parameters.keys())
    
    def get_parameter_bounds(self):
        """
        Get parameter bounds for calibration.
        
        Returns
        -------
        dict
            Parameter bounds {param_name: (min, max)}
        """
        return {
            'snow_t0': (-3.0, 3.0),         # Snow/rain threshold temperature (°C)
            'snow_k': (0.5, 8.0),           # Degree-day melt factor (mm/°C/day)
            'snow_m': (1.0, 20.0),          # Smoothing parameter for melt
            'snow_S0': (0.0, 50.0),         # Initial snow storage (mm)
            'soil_Smax': (50.0, 500.0),     # Soil storage capacity
            'soil_Ce': (0.1, 2.0),          # ET coefficient
            'soil_m': (0.1, 1.0),           # Infiltration parameter
            'soil_beta': (0.5, 3.0),        # Runoff generation exponent
            'soil_S0': (1.0, 100.0),        # Initial soil storage
            'routing_k': (0.01, 0.5),       # Routing coefficient
            'routing_alpha': (0.5, 2.0),    # Reservoir exponent
            'routing_S0': (1.0, 50.0)       # Initial routing storage
        }


def convert_to_streamflow_m3s(sim_mm_day, area_km2=1800.0):
    """
    Convert model output from mm/day to m³/s.
    
    Parameters
    ----------
    sim_mm_day : array-like
        Simulated streamflow in mm/day
    area_km2 : float
        Basin area in km²
        
    Returns
    -------
    np.ndarray
        Streamflow in m³/s
    """
    return np.array(sim_mm_day) * area_km2 * 1000 / (24 * 3600)