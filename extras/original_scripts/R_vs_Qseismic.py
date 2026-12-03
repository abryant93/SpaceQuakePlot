#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Apr 27 14:42:45 2026

@author: abryan12
"""
import pandas as pd
import matplotlib.pyplot as plt

#file_path = '/Users/abryan12/Desktop/BROWN/Postdoc Projects/Titan River Project/Figures/TitanProfile_Clathrates_MgSO4_10WtPct_Zb99km_Zclath20km_anelastic.bm'

def plot_titan_q_top_1km(file_path):
    # Column names for the .bm format
    column_names = ['radius', 'rho', 'vp', 'vs', 'qka', 'qmu']
    
    # Load data
    df = pd.read_csv(file_path, sep=r'\s+', skiprows=4, names=column_names)
    
    # Calculate surface radius and the 1km depth threshold (1000 meters)
    r_max = df['radius'].max()
    r_min_plot = r_max - 1000.0

    # Filter the data for the top 1000 meters
    df_top = df[df['radius'] >= r_min_plot].copy()
    
    # Convert radius to km for the axis display
    df_top['radius_km'] = df_top['radius'] / 1000.0

    plt.figure(figsize=(7, 9))

    # Plotting Q values with markers to show data resolution
    plt.semilogx(df_top['qka'], df_top['radius_km'], 'o-', label='$Q_{\kappa}$ (Bulk)', color='blue', lw=2)
    plt.semilogx(df_top['qmu'], df_top['radius_km'], 's--', label='$Q_{\mu}$ (Shear)', color='red', lw=2)

    # Set axis limits
    plt.ylim(r_min_plot / 1000.0, (r_max / 1000.0) + 0.05)
    
    plt.xlabel('Seismic Quality Factor ($Q_{seismic}$)', fontsize=12)
    plt.ylabel('Radius $R$ (km)', fontsize=12)
    plt.title(f'Titan Seismic $Q$: Top 1 km\n({file_path})', fontsize=13)
    
    plt.grid(True, which="both", linestyle=':', alpha=0.6)
    plt.legend(loc='best')
    
    plt.tight_layout()
    plt.show()

# Example usage:
# plot_titan_q_top_1km('TitanProfile_Clathrates_MgSO4_10WtPct_Zb99km_Zclath10km_anelastic.bm')
# using just the shear attenuation 