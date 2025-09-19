"""
CAMELS dataset loading and preprocessing utilities.

This module handles loading and formatting CAMELS data for hydrological modeling.
"""

import numpy as np
import pandas as pd
import xarray as xr
from typing import Dict, Tuple, Optional


class CAMELSDataLoader:
    """Data loader for CAMELS dataset."""
    
    def __init__(self, data_path: str = 'camels_subset.nc'):
        """
        Initialize CAMELS data loader.
        
        Parameters
        ----------
        data_path : str
            Path to CAMELS NetCDF file
        """
        self.data_path = data_path
        self.ds = None
        self.basin_info = None
        
    def load_dataset(self):
        """Load the CAMELS dataset."""
        if self.ds is None:
            self.ds = xr.open_dataset(self.data_path)
            self._extract_basin_info()
    
    def _extract_basin_info(self):
        """Extract basic basin information."""
        self.basin_info = {
            'basin_ids': self.ds.hru.values,
            'datasets': self.ds.dataset.values,
            'time_period': (
                str(self.ds.time.values[0])[:10],
                str(self.ds.time.values[-1])[:10]
            ),
            'n_basins': len(self.ds.hru),
            'n_days': len(self.ds.time)
        }
    
    def get_basin_list(self) -> np.ndarray:
        """Get list of available basin IDs."""
        self.load_dataset()
        return self.basin_info['basin_ids']
    
    def get_basin_index(self, basin_id: int) -> int:
        """Get array index for a basin ID."""
        self.load_dataset()
        basin_idx = np.where(self.ds.hru.values == basin_id)[0]
        if len(basin_idx) == 0:
            raise ValueError(f"Basin {basin_id} not found in dataset")
        return basin_idx[0]
    
    def load_basin_data(self, 
                       basin_id: int = 1557500,
                       start_date: str = '1980-01-01',
                       end_date: str = '2014-12-31',
                       dataset: str = 'daymet') -> Dict[str, np.ndarray]:
        """
        Load data for a specific basin.
        
        Parameters
        ----------
        basin_id : int
            CAMELS basin ID
        start_date : str
            Start date for data period
        end_date : str
            End date for data period  
        dataset : str
            Meteorological dataset ('daymet', 'maurer', 'nldas')
            
        Returns
        -------
        dict
            Dictionary with time, meteorological, and streamflow data
        """
        self.load_dataset()
        
        # Get basin index
        basin_idx = self.get_basin_index(basin_id)
        
        # Select dataset and basin
        met_data = self.ds.sel(dataset=dataset).isel(hru=basin_idx)
        flow_data = self.ds.streamflow.isel(hru=basin_idx)
        
        # Create time index
        time_index = pd.to_datetime(self.ds.time.values)
        
        # Create DataFrame for filtering
        data = pd.DataFrame({
            'time': time_index,
            'precipitation': met_data.prcp.values,
            'temperature_max': met_data.Tmax.values,
            'temperature_min': met_data.Tmin.values,
            'solar_radiation': met_data.srad.values,
            'vapor_pressure': met_data.vp.values,
            'day_length': met_data.dayl.values,
            'snow_water_equiv': met_data.swe.values,
            'streamflow': flow_data.values
        })
        
        # Filter by date range
        mask = (data['time'] >= start_date) & (data['time'] <= end_date)
        data = data[mask].copy().reset_index(drop=True)
        
        # Convert to dictionary of arrays
        return {
            'time': data['time'].values,
            'precipitation': data['precipitation'].values,
            'temperature_max': data['temperature_max'].values,
            'temperature_min': data['temperature_min'].values,
            'solar_radiation': data['solar_radiation'].values,
            'vapor_pressure': data['vapor_pressure'].values,
            'day_length': data['day_length'].values,
            'snow_water_equiv': data['snow_water_equiv'].values,
            'streamflow': data['streamflow'].values,
            'basin_id': basin_id,
            'dataset': dataset
        }
    
    def split_data(self, 
                   data: Dict[str, np.ndarray],
                   cal_start: str = '1980-01-01',
                   cal_end: str = '2000-12-31',
                   val_start: str = '2001-01-01', 
                   val_end: str = '2014-12-31') -> Tuple[Dict, Dict]:
        """
        Split data into calibration and validation periods.
        
        Parameters
        ----------
        data : dict
            Full dataset from load_basin_data
        cal_start, cal_end : str
            Calibration period dates
        val_start, val_end : str  
            Validation period dates
            
        Returns
        -------
        tuple
            (calibration_data, validation_data) dictionaries
        """
        time_index = pd.to_datetime(data['time'])
        
        # Calibration mask
        cal_mask = (time_index >= cal_start) & (time_index <= cal_end)
        
        # Validation mask  
        val_mask = (time_index >= val_start) & (time_index <= val_end)
        
        # Split data
        cal_data = {key: values[cal_mask] for key, values in data.items() 
                    if isinstance(values, np.ndarray)}
        cal_data.update({key: data[key] for key in ['basin_id', 'dataset']})
        
        val_data = {key: values[val_mask] for key, values in data.items()
                    if isinstance(values, np.ndarray)}
        val_data.update({key: data[key] for key in ['basin_id', 'dataset']})
        
        return cal_data, val_data
    
    def get_data_statistics(self, data: Dict[str, np.ndarray]) -> Dict:
        """
        Calculate basic data statistics.
        
        Parameters
        ----------
        data : dict
            Data from load_basin_data
            
        Returns
        -------
        dict
            Statistics summary
        """
        stats = {}
        
        for var in ['precipitation', 'temperature_max', 'temperature_min', 'streamflow']:
            if var in data:
                values = data[var]
                stats[var] = {
                    'mean': np.mean(values),
                    'std': np.std(values),
                    'min': np.min(values),
                    'max': np.max(values),
                    'n_missing': np.sum(np.isnan(values))
                }
        
        # Additional derived statistics
        if 'precipitation' in data and 'streamflow' in data:
            # Approximate runoff ratio (needs basin area for proper calculation)
            mean_precip = np.mean(data['precipitation']) * 365  # mm/year
            mean_flow = np.mean(data['streamflow'])  # m³/s
            stats['mean_annual_precip_mm'] = mean_precip
            stats['mean_flow_m3s'] = mean_flow
        
        return stats
    
    def close(self):
        """Close the dataset."""
        if self.ds is not None:
            self.ds.close()
            self.ds = None