#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jun  4 09:16:27 2024
GLOBAL MOBILTIY INFRASTRUCTURE STOCKS (GLOMIS)
@author: andrebaumgart
"""

#%% Notes

# General

## Why is uncertainty in stocks decreasing over time for ScP2 but not for ScP1 and ScP3? >> low and high not correctly calculatedi n decent stock scenario

## Why are stocks for HI and UMI reduced in the Sc2 scenario compared to Sc1? Stocks shouldn't decrease
### stocks_forecast_Sc2 - stocks_forecast_Sc1, then check where negative values

# Scenarios

## Background: Replace transport energy-coupled forecast with indexed vkm-coupled forecast (see Scenario_new.xlsx): OECD-ITF Current ambition scenario (more like a WEM than BAU, but more realistic prediction of future)

## Sc2: Replace transport energy-coupled with vkm-coupled (MESSAGEix-Transport) forecasts at country level (interim use )
## Sc2: Create two variants of decent stock level scenarios with different threshold (75 vs. 150 t/cap, currently 125 t/cap) to account for range? Alternatively, use 75 to 150 as part of uncertainty (low, high?)

## Sc3: Have one additional scenario where demolition occurs and one where it doesn't? (e.g., premature removal of road stocks due to modal shift)
## Sc3: Replace with new calculation (modal split shift-based)
## Sc3: Change scenario so that low income countries still have growth for low-income roads, otherwise unrealistic?
    
## Sc4: Currently, prospective stocks in 2050 are set (If set to zero, we would have active demolition) - check
## Sc4/5: Add delay to stagnation/demolition of fuel stations/parking surfaces?

## Sc6: Improve road maintenance data: more technical aspects? Addition of new materials (polymers?)
## Sc6: When adding MI factors check input_para: Add rule that MI factors are placed in C4 (LT extension) with ones that facilitate LT extension (region-specific?)
## Sc6: Gradual increase of LT from 2026 to 2035 (ideally or coupled with new MI: only for cumulative expansion flows in asphalt: implement in expansion calculation: change material composition of annual additions based on literature on life-extending construction)  

#%% Packages

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.special import expit

#%% Input 

main_path = os.getcwd()

#%%% Inventory data 

input_invent_OSM = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_invent_OSM.xlsx'), sheet_name='data') # OpenStreetMaps (OSM) inventory data
input_invent_runways = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='runways') # OurAirports inventory data 
input_invent_other = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_invent_other.xlsx'), sheet_name='data') # Additional inventory data

#%%% Main model parameters 

input_para = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_parameters.xlsx'), sheet_name='data').drop(columns=['Parameter_name']) # Material intensity factors: t/m2 

input_MI_mean = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_MI.xlsx'), sheet_name='values') # Material intensity factors: t/m2 
input_MI_mean = input_MI_mean[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'MI'}).rename(columns={'Region': 'Region_MI'})
input_MI_low = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_MI.xlsx'), sheet_name='values_min') # Material intensity factors: t/m2 
input_MI_low = input_MI_low[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'MI_low'}).rename(columns={'Region': 'Region_MI'})
input_MI_high = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_MI.xlsx'), sheet_name='values_max') # Material intensity factors: t/m2 
input_MI_high = input_MI_high[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'MI_high'}).rename(columns={'Region': 'Region_MI'})
input_MI = pd.merge(pd.merge(input_MI_mean, input_MI_low, on=['Region_MI', 'Material', 'Type'], how='inner'), input_MI_high, on=['Region_MI', 'Material', 'Type'], how='inner')

input_LT = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_LT.xlsx'), sheet_name='values') # Lifetime assumptions
input_LT = input_LT[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'LT'}).rename(columns={'Region': 'Region_LT'})

input_widths = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_widths.xlsx'), sheet_name='values') # Width assumptions (until areas are calculated in GIS)
input_widths = input_widths[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'Width'}).rename(columns={'Region': 'Region_widths'}).drop(columns=['Material'])
input_widths_low = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_widths.xlsx'), sheet_name='values_min') # Width assumptions (until areas are calculated in GIS)
input_widths_low = input_widths_low[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'Width_low'}).rename(columns={'Region': 'Region_widths'}).drop(columns=['Material'])
input_widths_high = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_widths.xlsx'), sheet_name='values_max') # Width assumptions (until areas are calculated in GIS)
input_widths_high = input_widths_high[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'Width_high'}).rename(columns={'Region': 'Region_widths'}).drop(columns=['Material'])
input_widths = pd.merge(pd.merge(input_widths, input_widths_low, on=['Region_widths', 'Type'], how='inner'), input_widths_high, on=['Region_widths', 'Type'], how='inner')

#%%% Additional inputs 
   
corresp_types = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='types') # Correspondence table for types 
corresp_regions = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='regions') # Correspondence table for regions 
    
input_runways_codes = pd.read_csv(os.path.join(main_path, 'input/GLOMIS_runways/input/airport-codes.csv'), sep=';', usecols=['ident', 'iso_country']).rename(columns={'ident':'airport_ident'}).rename(columns={'iso_country':'ISO2'}).merge(corresp_regions[['ISO2', 'ISO3_CODE']], on=['ISO2'], how='inner').drop(columns=['ISO2'])
input_runways_surface = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='pavement_types')

input_pop_imp = pd.read_excel(os.path.join(main_path, 'input/additional/ssp_snapshot_1720708483.xlsx'), sheet_name='data') # SSP2 population forecast
input_pop_imp = input_pop_imp.drop(columns = ['Model', 'Scenario', 'Region', 'Variable', 'Unit'])

input_pop_imp = pd.melt(input_pop_imp, id_vars=['ISO3_CODE'], var_name='Year', value_name='Population')
input_pop_imp['Year'] = input_pop_imp['Year'].astype(int)

full_years = np.arange(input_pop_imp['Year'].min(), input_pop_imp['Year'].max() + 1)

input_pop = pd.DataFrame()

for code in input_pop_imp['ISO3_CODE'].unique():
    country_data = input_pop_imp[input_pop_imp['ISO3_CODE'] == code]
    country_data = country_data.set_index('Year').reindex(full_years).interpolate(method='linear').reset_index()
    country_data['ISO3_CODE'] = code
    input_pop = pd.concat([input_pop, country_data])

input_pop = input_pop.rename(columns={'index': 'Year', 'Population': 'POP'})
input_pop['POP'] = input_pop['POP'] * 1000000
input_pop = input_pop[input_pop['Year'] >= 2023]

input_energy = pd.read_excel(os.path.join(main_path, 'input/additional/NGFS/transport_energy_interpolated_extrapolated.xlsx'), sheet_name='data') # Downscaled IEA transport energy data
input_energy = pd.melt(input_energy, id_vars=['ISO3_CODE'], var_name='Year', value_name='Energy') # Unit = EJ/yr
input_energy = input_energy[input_energy['Year'] <= 2060] # REMOVE ONCE FULLY REPLACED BY VKM

#%% Model

#%%% Material stocks (baseline)

#%%%% OSM data

invent_OSM_trans = pd.melt(input_invent_OSM, id_vars=['ISO3_CODE'], value_vars=input_invent_OSM.columns[3:], var_name='osm_class', value_name='FU') # Length (FU) unit = m
invent_OSM_trans = pd.merge(invent_OSM_trans, corresp_types[['osm_class', 'Type']], on=['osm_class'], how='inner')
invent_OSM_trans = invent_OSM_trans[['ISO3_CODE', 'Type', 'FU']]
invent_OSM_trans = pd.merge(invent_OSM_trans, corresp_regions[['ISO3_CODE', 'Region_widths', 'Region_MI']], on=['ISO3_CODE'], how='inner')
invent_OSM_trans = invent_OSM_trans.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI', 'FU']).sum().reset_index()

invent_OSM_trans = pd.merge(invent_OSM_trans, input_widths, on=['Region_widths', 'Type'], how='inner')
invent_OSM_trans['Area'] =      invent_OSM_trans['FU'] * invent_OSM_trans['Width'] # Calculate areas by multiplying lengths (FU) and widths; area unit = m2 (redundant with OSM update)
invent_OSM_trans['Area_low'] =  invent_OSM_trans['FU'] * invent_OSM_trans['Width_low'] # Calculate areas by multiplying lengths (FU) and widths; area unit = m2 (redundant with OSM update)
invent_OSM_trans['Area_high'] = invent_OSM_trans['FU'] * invent_OSM_trans['Width_high'] # Calculate areas by multiplying lengths (FU) and widths; area unit = m2 (redundant with OSM update)

invent_OSM_stocks = pd.merge(invent_OSM_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_OSM_stocks['Stocks'] =       invent_OSM_stocks['Area']       * invent_OSM_stocks['MI'] # Calculate material stocks per infrastructure type; stocks unit = kg
invent_OSM_stocks['Stocks_low'] =   invent_OSM_stocks['Area_low']   * invent_OSM_stocks['MI_low'] # Low-estimate stocks
invent_OSM_stocks['Stocks_high'] =  invent_OSM_stocks['Area_high']  * invent_OSM_stocks['MI_high'] # High-estimate stocks
invent_OSM_stocks = invent_OSM_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Width_low', 'Width_high', 'Region_widths', 'Region_MI'])

#%%%% OA runways

invent_runways_trans = pd.merge(input_invent_runways, input_runways_codes, on=['airport_ident'], how='inner')
invent_runways_trans = pd.merge(invent_runways_trans, input_runways_surface, on=['surface'], how='inner')
invent_runways_trans['surface_type'] = invent_runways_trans['surface_type'].replace({'Asphalt': 'other_runways_asphalt', 
                                                                                      'Concrete': 'other_runways_concrete', 
                                                                                      'Unpaved': 'other_runways_unpaved'})
invent_runways_trans = invent_runways_trans.rename(columns={'surface_type': 'Type'})

invent_runways_trans['FU'] =    invent_runways_trans['length_ft'] * 0.3048 # Convert to feet
invent_runways_trans['Width'] = invent_runways_trans['width_ft'] * 0.3048 # Convert to feet 
invent_runways_trans = invent_runways_trans[['ISO3_CODE', 'Type', 'FU', 'Width']]
invent_runways_trans['Area'] =  invent_runways_trans['FU'] * invent_runways_trans['Width'] # Calculate area per airport
invent_runways_trans = invent_runways_trans.groupby(['ISO3_CODE', 'Type']).sum().reset_index()

invent_runways_trans = pd.merge(invent_runways_trans, corresp_regions[['ISO3_CODE', 'Region_widths', 'Region_MI']], on=['ISO3_CODE'], how='inner')
invent_runways_stocks = pd.merge(invent_runways_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_runways_stocks['Stocks'] =       invent_runways_stocks['Area'] * invent_runways_stocks['MI'] # Calculate material stocks; stocks unit = kg
invent_runways_stocks['Stocks_low'] =   invent_runways_stocks['Area'] * invent_runways_stocks['MI_low'] # Low-estimate stocks
invent_runways_stocks['Stocks_high'] =  invent_runways_stocks['Area'] * invent_runways_stocks['MI_high'] # High-estimate stocks
invent_runways_stocks = invent_runways_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Region_widths', 'Region_MI'])
invent_runways_stocks['Area_low'] =     invent_runways_stocks['Area'] # Dummy column
invent_runways_stocks['Area_high'] =    invent_runways_stocks['Area'] # Dummy column

invent_runways_stocks = invent_runways_stocks[invent_runways_stocks['ISO3_CODE'].isin(invent_OSM_stocks['ISO3_CODE'])] # Remove countries not found in OSM data

#%%%% Additional stocks

# Define for which road types additional stocks (guardrails, road signs, road markings) are present

typ_other_gr = {'road_motorway':            'other_guardrails', 
                'road_primary':             'other_guardrails', 
                'road_secondary':           'other_guardrails', 
                'road_tertiary':            'other_guardrails', 
                'road_motorway_bridge':     'other_guardrails', 
                'road_primary_bridge':      'other_guardrails', 
                'road_secondary_bridge':    'other_guardrails',
                'road_tertiary_bridge':     'other_guardrails'}

typ_other_rm = {'road_motorway':            'other_road_markings', 
                'road_primary':             'other_road_markings', 
                'road_secondary':           'other_road_markings', 
                'road_tertiary':            'other_road_markings',  
                'road_motorway_bridge':     'other_road_markings', 
                'road_primary_bridge':      'other_road_markings', 
                'road_secondary_bridge':    'other_road_markings',
                'road_tertiary_bridge':     'other_road_markings',
                'road_motorway_tunnel':     'other_road_markings', 
                'road_primary_tunnel':      'other_road_markings', 
                'road_secondary_tunnel':    'other_road_markings',
                'road_tertiary_tunnel':     'other_road_markings'}

typ_other_rs = {'road_motorway':            'other_road_signs', 
                'road_primary':             'other_road_signs', 
                'road_secondary':           'other_road_signs', 
                'road_tertiary':            'other_road_signs', 
                'road_local':               'other_road_signs', 
                'road_motorway_bridge':     'other_road_signs', 
                'road_primary_bridge':      'other_road_signs', 
                'road_secondary_bridge':    'other_road_signs',
                'road_tertiary_bridge':     'other_road_signs',
                'road_local_bridge':        'other_road_signs',
                'road_motorway_tunnel':     'other_road_signs', 
                'road_primary_tunnel':      'other_road_signs', 
                'road_secondary_tunnel':    'other_road_signs',
                'road_tertiary_tunnel':     'other_road_signs',
                'road_local_tunnel':        'other_road_signs'}

invent_other_trans_gr = invent_OSM_trans.copy()
invent_other_trans_gr = invent_other_trans_gr[invent_other_trans_gr['Type'].isin(typ_other_gr.keys())]
invent_other_trans_gr['Type'] = 'other_guardrails'
invent_other_trans_gr = invent_other_trans_gr.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI']).sum().reset_index()

invent_other_trans_rm = invent_OSM_trans.copy()
invent_other_trans_rm = invent_other_trans_rm[invent_other_trans_rm['Type'].isin(typ_other_rm.keys())]
invent_other_trans_rm['Type'] = 'other_road_markings'
invent_other_trans_rm = invent_other_trans_rm.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI']).sum().reset_index()

invent_other_trans_rs = invent_OSM_trans.copy()
invent_other_trans_rs = invent_other_trans_rs[invent_other_trans_rs['Type'].isin(typ_other_rs.keys())]
invent_other_trans_rs['Type'] = 'other_road_signs'
invent_other_trans_rs = invent_other_trans_rs.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI']).sum().reset_index()

invent_other_trans = pd.concat([invent_other_trans_gr, invent_other_trans_rm, invent_other_trans_rs], ignore_index=True)
invent_other_trans['Width'] =     0
invent_other_trans['Area'] =      0
invent_other_trans['Area_low'] =  0
invent_other_trans['Area_high'] = 0
invent_other_trans = pd.merge(invent_other_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_other_trans['Stocks'] =      invent_other_trans['FU'] * invent_other_trans['MI'] # Calculate material stocks per infrastructure type; stocks unit = kg
invent_other_trans['Stocks_low'] =  invent_other_trans['FU'] * invent_other_trans['MI_low'] # Low-estimate stocks
invent_other_trans['Stocks_high'] = invent_other_trans['FU'] * invent_other_trans['MI_high'] # High-estimate stocks
invent_other_trans = invent_other_trans.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Width_low', 'Width_high', 'Region_widths', 'Region_MI'])

#%%%% Total stocks

stocks_base = pd.concat([invent_OSM_stocks, invent_runways_stocks, invent_other_trans], ignore_index=True) # Merge all infrastructure types for total baseline stock estimate

print(f"Total stocks in roads (2024): {invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks'].sum() / 10**9:.0f} [{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks_low'].sum() / 10**9:.0f}-{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in railway (2024): {invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks'].sum() / 10**9:.0f} [{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks_low'].sum() / 10**9:.0f}-{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in runways (2024): {invent_runways_stocks['Stocks'].sum() / 10**9:.2f} [{invent_runways_stocks['Stocks_low'].sum() / 10**9:.2f}-{invent_runways_stocks['Stocks_high'].sum() / 10**9:.2f}] Gt")
print(f"Total stocks in other infra (2024): {invent_other_trans['Stocks'].sum() / 10**9:.2f} [{invent_other_trans['Stocks_low'].sum() / 10**9:.2f}-{invent_other_trans['Stocks_high'].sum() / 10**9:.2f}] Gt")

#%%% Scenarios

#%%%% Background scenario

missing_iso = corresp_regions[~corresp_regions['ISO3_CODE'].isin(input_energy['ISO3_CODE'])]['ISO3_CODE']
row_energy = input_energy[input_energy['ISO3_CODE'] == 'ROW']
new_rows = []

for iso3 in missing_iso:
    for year in row_energy['Year'].unique():
        energy_value = row_energy[row_energy['Year'] == year]['Energy'].values[0]
        new_rows.append([iso3, year, energy_value])
        
new_rows_df = pd.DataFrame(new_rows, columns=['ISO3_CODE', 'Year', 'Energy'])
input_energy_expanded = pd.concat([input_energy, new_rows_df], ignore_index=True)
input_energy_mod = input_energy_expanded.sort_values(by=['ISO3_CODE', 'Year']).reset_index(drop=True)

input_energy_base = input_energy_mod[input_energy_mod['Year'] == 2023][['ISO3_CODE', 'Energy']]
stocks_base_year = stocks_base.merge(input_energy_base, on='ISO3_CODE', how='left')
stocks_base_year.rename(columns={'Energy': 'Energy_2023'}, inplace=True)

columns_to_update = ['FU', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']

for column in columns_to_update:
    stocks_base_year[f'{column}_energ'] = stocks_base_year[column] / stocks_base_year['Energy_2023']

stocks_forecast_calc = input_energy_mod.merge(stocks_base_year[['ISO3_CODE', 'Type', 'Material', 'FU_energ', 'Area_energ', 'Area_low_energ', 'Area_high_energ', 'Stocks_energ', 'Stocks_low_energ', 'Stocks_high_energ']], on='ISO3_CODE', how='left') # Transport energy-driven forecast
stocks_forecast_calc = stocks_forecast_calc.dropna(subset=['Type', 'Material'])

columns_to_update = ['FU', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']

for column in columns_to_update:
    stocks_forecast_calc[column] = stocks_forecast_calc['Energy'] * stocks_forecast_calc[f'{column}_energ'] # Couple baseline stocks with energy to forecast future stocks

stocks_forecast_calc = stocks_forecast_calc.dropna(subset=['Year'])

stocks_forecast_mean = stocks_forecast_calc[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area', 'Stocks']].assign(Sensit='mean').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_forecast_low = stocks_forecast_calc[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_low', 'Stocks_low']].rename(columns=lambda x: x.replace('_low', '')).assign(Sensit='low').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_forecast_high = stocks_forecast_calc[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_high', 'Stocks_high']].rename(columns=lambda x: x.replace('_high', '')).assign(Sensit='high').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')

stocks_forecast = pd.concat([stocks_forecast_mean, stocks_forecast_low, stocks_forecast_high], axis=0).reset_index()
stocks_forecast.rename(columns={col: str(col) for col in range(2022, 2061)}, inplace=True)

columns_to_drop = [2020, 2021]
stocks_forecast = stocks_forecast.drop(columns=columns_to_drop, errors='ignore')
    
stocks_forecast_dict = {f'stocks_forecast_ScP{i}': stocks_forecast.copy() for i in range(1, 7)} # Change last value depending on number of scenarios

for name, df in stocks_forecast_dict.items():
    globals()[name] = df

#%%%% Stock-based scenarios

#%%%%% Check 1: Forecast / convergence

# Check for each dataframe columns in table in GLOMIS_parameters, sheet="data": 
    # if 'Convergence' = P1: use ScP1
    # if 'Convergence' = P2, P3: use specific replace target year stocks and interpolate

#%%%%%% Decent stock level convergence
# Global convergence to decent stock levels
# Note: Current stock composition continued 

stocks_ScP2_calc = stocks_forecast_calc.copy()
stocks_ScP2_calc = stocks_ScP2_calc.loc[:, ['ISO3_CODE', 'Year', 'Type', 'Material', 'FU', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']]
stocks_ScP2_calc = stocks_ScP2_calc.merge(input_pop, on=['ISO3_CODE', 'Year'], how='inner')

columns = ['FU', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']
for column in columns:
    stocks_ScP2_calc[f'{column}_cap'] = stocks_ScP2_calc[column] / stocks_ScP2_calc['POP']

stocks_ScP2_calc_total = stocks_ScP2_calc.groupby(['ISO3_CODE', 'Year', 'POP']).agg(
    FU_cap_total=           ('FU_cap',          'sum'),
    Area_cap_total=         ('Area_cap',        'sum'),
    Area_low_cap_total=     ('Area_low_cap',    'sum'),
    Area_high_cap_total=    ('Area_high_cap',   'sum'),
    Stocks_cap_total=       ('Stocks_cap',      'sum'),
    Stocks_low_cap_total=   ('Stocks_low_cap',  'sum'),
    Stocks_high_cap_total=  ('Stocks_high_cap', 'sum')).reset_index()

mat_no = 10 # Number of materials

stocks_ScP2_calc_total[['FU_cap_total', 'Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'POP']] /= mat_no

stocks_ScP2_calc_total = stocks_ScP2_calc_total[stocks_ScP2_calc_total['Year'] == 2025]

stocks_ScP2_calc_shares = stocks_ScP2_calc.copy()
stocks_ScP2_calc_shares = stocks_ScP2_calc_shares[stocks_ScP2_calc_shares['Year'] == 2025]
stocks_ScP2_calc_shares[['FU_cap', 'Area_cap', 'Area_low_cap', 'Area_high_cap', 'POP']] /= mat_no

stocks_ScP2_calc_shares_t = stocks_ScP2_calc_shares.groupby('ISO3_CODE')[['FU_cap', 'Area_cap', 'Stocks_cap']].sum().reset_index()
stocks_ScP2_calc_shares_t = stocks_ScP2_calc_shares_t.rename(columns={'FU_cap':     'FU_cap_total'})
stocks_ScP2_calc_shares_t = stocks_ScP2_calc_shares_t.rename(columns={'Area_cap':   'Area_cap_total'})
stocks_ScP2_calc_shares_t = stocks_ScP2_calc_shares_t.rename(columns={'Stocks_cap': 'Stocks_cap_total'})

stocks_ScP2_calc_shares = pd.merge(stocks_ScP2_calc_shares, stocks_ScP2_calc_shares_t, on=['ISO3_CODE'], how='inner')

stocks_ScP2_calc_shares['FU_cap_share'] =       stocks_ScP2_calc_shares['FU_cap']       / stocks_ScP2_calc_shares['FU_cap_total']
stocks_ScP2_calc_shares['Area_cap_share'] =     stocks_ScP2_calc_shares['Area_cap']     / stocks_ScP2_calc_shares['Area_cap_total']
stocks_ScP2_calc_shares['Stocks_cap_share'] =   stocks_ScP2_calc_shares['Stocks_cap']   / stocks_ScP2_calc_shares['Stocks_cap_total']

stocks_ScP2_calc_shares = stocks_ScP2_calc_shares.loc[:, ['ISO3_CODE', 'Year', 'POP', 'Type', 'Material', 'FU_cap_share', 'Area_cap_share', 'Stocks_cap_share']]
stocks_ScP2_calc_shares = stocks_ScP2_calc_shares

stocks_ScP2_calc_ty = stocks_ScP2_calc_total.copy()

ScP2_stocks_threshold = 100 # Set decent stock level threshold (based on Virág et al. 2022)

stocks_ScP2_calc_ty.loc[stocks_ScP2_calc_ty['Stocks_cap_total'] <= ScP2_stocks_threshold, 'Stocks_cap_total'] = ScP2_stocks_threshold # Setting Stocks_cap to treshold

stocks_ScP2_calc_ty['FU_cap_total'] =   (stocks_ScP2_calc_total['FU_cap_total']     / stocks_ScP2_calc_total['Stocks_cap_total'])   * stocks_ScP2_calc_ty['Stocks_cap_total'] # Scaling FU_cap and Area_cap in relation to the new Stocks_cap_total
stocks_ScP2_calc_ty['Area_cap_total'] = (stocks_ScP2_calc_total['Area_cap_total']   / stocks_ScP2_calc_total['Stocks_cap_total'])   * stocks_ScP2_calc_ty['Stocks_cap_total']

stocks_ScP2_calc_ty_disaggr = pd.merge(stocks_ScP2_calc_shares, stocks_ScP2_calc_ty, on=['ISO3_CODE', 'Year', 'POP'], how='left')
stocks_ScP2_calc_ty_disaggr['FU_cap'] =     stocks_ScP2_calc_ty_disaggr['FU_cap_total']     * stocks_ScP2_calc_ty_disaggr['FU_cap_share']
stocks_ScP2_calc_ty_disaggr['Area_cap'] =   stocks_ScP2_calc_ty_disaggr['Area_cap_total']   * stocks_ScP2_calc_ty_disaggr['Area_cap_share']
stocks_ScP2_calc_ty_disaggr['Stocks_cap'] = stocks_ScP2_calc_ty_disaggr['Stocks_cap_total'] * stocks_ScP2_calc_ty_disaggr['Stocks_cap_share']
stocks_ScP2_calc_ty_disaggr = stocks_ScP2_calc_ty_disaggr.loc[:, ['ISO3_CODE', 'Year', 'POP', 'Type', 'Material', 'FU_cap', 'Area_cap', 'Stocks_cap']]

input_POP_2060 = input_pop[input_pop['Year'] == 2060]
input_POP_2060 = input_POP_2060.rename(columns={'POP': 'POP_2060'})

stocks_ScP2_disaggr_pop = pd.merge(stocks_ScP2_calc_ty_disaggr, input_POP_2060, on=['ISO3_CODE'], how='inner')
stocks_ScP2_disaggr_pop['POP'] = stocks_ScP2_disaggr_pop['POP_2060']
stocks_ScP2_disaggr_pop = stocks_ScP2_disaggr_pop.drop(['Year_x', 'Year_y','POP_2060'], axis=1)
stocks_ScP2_disaggr_pop = pd.melt(stocks_ScP2_disaggr_pop, id_vars=['ISO3_CODE', 'Type', 'Material', 'POP'], value_vars=['FU_cap', 'Area_cap', 'Stocks_cap'], var_name='Variable', value_name='2060_sc')
stocks_ScP2_disaggr_pop['2060_sc'] = stocks_ScP2_disaggr_pop['2060_sc'] * stocks_ScP2_disaggr_pop['POP']
stocks_ScP2_disaggr_pop = stocks_ScP2_disaggr_pop.drop(['POP'], axis=1)
stocks_ScP2_disaggr_pop['Variable'] = stocks_ScP2_disaggr_pop['Variable'].str.replace('_cap', '')

stocks_ScP2_disaggr_mean = stocks_ScP2_disaggr_pop.copy()
stocks_ScP2_disaggr_mean['Sensit'] = 'mean'
 
stocks_ScP2_disaggr_low = stocks_ScP2_disaggr_pop.copy()
stocks_ScP2_disaggr_low['Sensit'] = 'low'

stocks_ScP2_disaggr_high = stocks_ScP2_disaggr_pop.copy()
stocks_ScP2_disaggr_high['Sensit'] = 'high'

stocks_ScP2_target = pd.concat([stocks_ScP2_disaggr_mean, stocks_ScP2_disaggr_low, stocks_ScP2_disaggr_high], axis=0)
stocks_ScP2_target = stocks_ScP2_target.dropna(subset=['2060_sc'])

#%%%%%% Rail-based infrastructure
# Global shift towards a rail-dominated modal split

## Calculate aggregated totals for road- and rail-based infrastructure stocks per country for 2024.

stocks_ScP3_other = stocks_forecast_ScP3[stocks_forecast_ScP3['Type'].isin(['other_runways_asphalt', 'other_runways_concrete', 'other_runways_unpaved'])]
stocks_ScP3_other = stocks_ScP3_other[['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable', '2060']]

stocks_ScP3_edit = stocks_forecast_ScP3[~stocks_forecast_ScP3['Type'].isin(['other_runways_asphalt', 'other_runways_concrete', 'other_runways_unpaved'])]
stocks_ScP3_edit['Type_main'] = stocks_ScP3_edit['Type'].apply(lambda x: 'rail' if x.startswith('rail_') else 'road')

stocks_ScP3_type_sum = stocks_ScP3_edit.drop(['Type', 'Material'], axis=1).groupby(['ISO3_CODE', 'Type_main', 'Sensit', 'Variable']).sum()
stocks_ScP3_type_sum.reset_index(inplace=True)

stocks_ScP3_total = stocks_ScP3_type_sum.groupby(['ISO3_CODE', 'Sensit', 'Variable']).sum().reset_index()
stocks_ScP3_total = stocks_ScP3_total.drop('Type_main', axis=1)
stocks_ScP3_total['Type_main'] = 'total'

# Calculate shares of materials per FU, Sensit and Type in total road and total rail

stocks_ScP3_edit_rail = stocks_ScP3_edit[stocks_ScP3_edit['Type'].str.startswith('rail_')]
stocks_ScP3_edit_rail_melt = stocks_ScP3_edit_rail.drop(columns=['Type_main']).melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], var_name='Year', value_name='Value')

stocks_ScP3_type_sum_rail = stocks_ScP3_type_sum[stocks_ScP3_type_sum['Type_main'] == 'rail']
stocks_ScP3_type_sum_rail_melt = stocks_ScP3_type_sum_rail.melt(id_vars=['ISO3_CODE', 'Type_main', 'Sensit', 'Variable'], var_name='Year', value_name='Total_Value')

stocks_ScP3_shares_rail = pd.merge(stocks_ScP3_edit_rail_melt, stocks_ScP3_type_sum_rail_melt, on=['ISO3_CODE', 'Sensit', 'Variable', 'Year'], how='left')
stocks_ScP3_shares_rail['Share'] = stocks_ScP3_shares_rail['Value'] / stocks_ScP3_shares_rail['Total_Value']
stocks_ScP3_shares_rail['Share'] = stocks_ScP3_shares_rail['Share'].fillna(0)
stocks_ScP3_shares_rail = stocks_ScP3_shares_rail.pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Share').reset_index()
stocks_ScP3_shares_rail.rename(columns={'2060': '2060_share'}, inplace=True)
stocks_ScP3_shares_rail = stocks_ScP3_shares_rail[['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable', '2060_share']]

# Calculate shares of total road and total rail in totals overall, per Sensit and FU

stocks_ScP3_type_sum_melt = stocks_ScP3_type_sum.melt(id_vars=['ISO3_CODE', 'Type_main', 'Sensit', 'Variable'], var_name='Year', value_name='Value')
stocks_ScP3_total_melt = stocks_ScP3_total.melt(id_vars=['ISO3_CODE', 'Type_main', 'Sensit', 'Variable'], var_name='Year', value_name='Total_Value')
stocks_ScP3_total_melt = stocks_ScP3_total_melt.drop(columns=['Type_main'])

stocks_ScP3_shares_rr = pd.merge(stocks_ScP3_type_sum_melt, stocks_ScP3_total_melt, on=['ISO3_CODE', 'Sensit', 'Variable', 'Year'], how='left')
stocks_ScP3_shares_rr['Share'] = stocks_ScP3_shares_rr['Value'] / stocks_ScP3_shares_rr['Total_Value']

stocks_ScP3_shares_rr = stocks_ScP3_shares_rr.pivot_table(index=['ISO3_CODE', 'Type_main', 'Sensit', 'Variable'], columns='Year', values='Share').reset_index()

# Research countries which high share of rail in modal split (e.g. Denmark, Sweden, Japan, Switzerland, etc.) 
# Assuming that shares in total FU/Area/Stocks correspond to modal splits, define average best-pratice shares of road and rail in overall total FU in 2024

stocks_ScP3_target_shares = stocks_ScP3_shares_rr[stocks_ScP3_shares_rr['ISO3_CODE'].isin(['JPN', 'CHN', 'RUS', 'CHE', 'IND', 'AUT', 'NLD', 'SWE', 'FRA', 'SVK', 'CZE'])] # Select country as proxy for road to rail ratio target
stocks_ScP3_target_shares.rename(columns={'2024': 'Share_target'}, inplace=True)
stocks_ScP3_target_shares = stocks_ScP3_target_shares.groupby(['Type_main', 'Sensit', 'Variable'])['Share_target'].mean().reset_index()

# Identify countries where rail-based infrastructure values are lower in target year reference scenario than in target shares

stocks_ScP3_iso = stocks_ScP3_shares_rr.merge(stocks_ScP3_target_shares, on=['Type_main', 'Sensit', 'Variable'])
stocks_ScP3_iso = stocks_ScP3_iso[(stocks_ScP3_iso['Type_main'] == 'rail') & 
                                  (stocks_ScP3_iso['Variable'] == 'Stocks') & 
                                  (stocks_ScP3_iso['Sensit'] == 'mean') & 
                                  (stocks_ScP3_iso['2060'] < stocks_ScP3_iso['Share_target'])]['ISO3_CODE'].tolist()

# Modify target year shares based on rail-based infrastructure future
## Overwrite rail shares of countries whose target year rail shares are lower than best-practice shares

stocks_ScP3_shares_rr_rail = stocks_ScP3_shares_rr[stocks_ScP3_shares_rr['Type_main'] == 'rail']
stocks_ScP3_shares_rr_rail_mod = pd.merge(stocks_ScP3_shares_rr_rail, stocks_ScP3_target_shares, on=['Type_main', 'Sensit', 'Variable'], how='left')
condition = stocks_ScP3_shares_rr_rail_mod['Variable'] == 'Stocks'
condition &= stocks_ScP3_shares_rr_rail_mod['2060'] < stocks_ScP3_shares_rr_rail_mod['Share_target']
stocks_ScP3_shares_rr_rail_mod.loc[condition, '2060'] = stocks_ScP3_shares_rr_rail_mod.loc[condition, 'Share_target']
stocks_ScP3_shares_rr_rail_mod.drop(columns=['Share_target'], inplace=True)

# Shares to disaggregated values
## Rails

stocks_ScP3_total = stocks_ScP3_total[['ISO3_CODE', 'Type_main', 'Sensit', 'Variable', '2060']]

stocks_ScP3_total_rail = pd.merge(stocks_ScP3_total, stocks_ScP3_shares_rr_rail_mod, on=['ISO3_CODE', 'Sensit', 'Variable'], how='left')
stocks_ScP3_total_rail.rename(columns={'Type_main_y': 'Type_main'}, inplace=True)
stocks_ScP3_total_rail['2060'] = stocks_ScP3_total_rail['2060_x'] * stocks_ScP3_total_rail['2060_y']
stocks_ScP3_total_rail = stocks_ScP3_total_rail[['ISO3_CODE', 'Type_main', 'Sensit', 'Variable', '2060']]

stocks_ScP3_total_rail_disag = pd.merge(stocks_ScP3_total_rail, stocks_ScP3_shares_rail, on=['ISO3_CODE', 'Sensit', 'Variable'], how='left')
stocks_ScP3_total_rail_disag['2060'] = stocks_ScP3_total_rail_disag['2060'] * stocks_ScP3_total_rail_disag['2060_share']
stocks_ScP3_total_rail_disag = stocks_ScP3_total_rail_disag.drop(['2060_share', 'Type_main'], axis=1)
stocks_ScP3_total_rail_disag = stocks_ScP3_total_rail_disag.dropna(subset=['2060'])

## Roads
### For countries that are included in stocks_ScP3_iso, replace target year values with 2030 values from stocks_forecast_ScP3 (assumes that no further expansion beyond 2030 will occur)
### For countries that are not included, take stocks_forecast_ScP3 target year values  

stocks_ScP3_total_road_disag = stocks_forecast_ScP3.copy()
stocks_ScP3_total_road_disag = pd.merge(stocks_ScP3_total_road_disag, corresp_regions[['ISO3_CODE', 'region_code']], on=['ISO3_CODE'], how='left')

def overwrite_value_change(row):
    iso_code = row['ISO3_CODE']
    if iso_code in stocks_ScP3_iso:
        return row['2060'] # Set year of values where road stocks stagnate (overwriting 2060 values) for countries/types whose road stocks do not stagnate (if '2060' = continued growth)
    else:
        return row['2060']  
    
stocks_ScP3_total_road_disag_change = stocks_ScP3_total_road_disag[stocks_ScP3_total_road_disag['region_code'].isin(['LMI', 'LI'])] # Filter for which countries a slowing/stop of road construction is to occur
stocks_ScP3_total_road_disag_change = stocks_ScP3_total_road_disag_change[stocks_ScP3_total_road_disag_change['Type'].isin(['road_local', 'road_rural'])]

stocks_ScP3_total_road_disag_change = stocks_ScP3_total_road_disag_change[~stocks_ScP3_total_road_disag_change['Type'].str.startswith('rail_') & ~stocks_ScP3_total_road_disag_change['Type'].isin(['other_runways_asphalt', 'other_runways_concrete', 'other_runways_unpaved'])]
stocks_ScP3_total_road_disag_change['2060'] = stocks_ScP3_total_road_disag_change.apply(overwrite_value_change, axis=1)
stocks_ScP3_total_road_disag_change.drop(columns=[str(year) for year in range(2022, 2060)], inplace=True)
    
def overwrite_value_no_change(row):
    iso_code = row['ISO3_CODE']
    if iso_code in stocks_ScP3_iso:
        return row['2030'] # Set year of values where road stocks stagnate (overwriting 2060 values) for countries/types whose road stocks do stagnate
    else:
        return row['2060']

stocks_ScP3_total_road_disag_no_change = stocks_ScP3_total_road_disag[~((stocks_ScP3_total_road_disag['region_code'].isin(['LMI', 'LI']) & stocks_ScP3_total_road_disag['Type'].isin(['road_local', 'road_rural'])))]

stocks_ScP3_total_road_disag_no_change = stocks_ScP3_total_road_disag_no_change[~stocks_ScP3_total_road_disag_no_change['Type'].str.startswith('rail_') & ~stocks_ScP3_total_road_disag_no_change['Type'].isin(['other_runways_asphalt', 'other_runways_concrete', 'other_runways_unpaved'])]
stocks_ScP3_total_road_disag_no_change['2060'] = stocks_ScP3_total_road_disag_no_change.apply(overwrite_value_no_change, axis=1)
stocks_ScP3_total_road_disag_no_change.drop(columns=[str(year) for year in range(2022, 2060)], inplace=True)

stocks_ScP3_total_road_disag_merge =  pd.concat([stocks_ScP3_total_road_disag_change, stocks_ScP3_total_road_disag_no_change], axis=0, ignore_index=True)

# Final scenario target

stocks_ScP3_target = pd.concat([stocks_ScP3_total_road_disag_merge, stocks_ScP3_total_rail_disag, stocks_ScP3_other], axis=0, ignore_index=True)
stocks_ScP3_target.rename(columns={'2060': '2060_sc'}, inplace=True)

#%%%%%% Calculation of convergence scenarios

stocks_Sc_target_list = [stocks_ScP2_target, stocks_ScP3_target]

for i, scenario_col in enumerate(['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']):
    parameter_value = input_para.loc[input_para['Parameter_no'] == 'C1', scenario_col].iloc[0]
    
    if parameter_value == 'P1': 
        locals()[f'stocks_forecast_ScP{i+1}'] = stocks_forecast.copy()
        
    elif parameter_value in ['P2', 'P3']:
        stocks_Sc_target_list = globals()[f'stocks_ScP{int(parameter_value[-1])}_target']
        merged_df = pd.merge(stocks_forecast,
                              stocks_Sc_target_list[['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable', '2060_sc']],
                              on=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'],
                              how='left')
        merged_df['2060'] = merged_df['2060_sc']
        merged_df.drop(columns=['2060_sc'], inplace=True)
        locals()[f'stocks_forecast_ScP{i+1}'] = merged_df
        
        for year in range(2026, 2060):
            alpha = (year - 2025) / (2060 - 2025)
            merged_df[str(year)] = merged_df['2025'] + (merged_df['2060'] - merged_df['2025']) * (np.exp(alpha) - 1) / (np.exp(1) - 1) # Exponential interpolation
            # merged_df[str(year)] = merged_df['2025'] + (merged_df['2060'] - merged_df['2025']) * expit(9 * (alpha - 0.5)) # Sigmoid interpolation (logarithmic)
        
    else:
        continue

stocks_forecast_dict = {name: df for name, df in globals().items() if name.startswith('stocks_forecast_ScP') and isinstance(df, pd.DataFrame)}

for key, df in stocks_forecast_dict.items():
    globals()[key] = df

#%%%%% Check 2: Car sharing

# Check for each dataframe columns in table in GLOMIS_parameters, sheet="data": 
    # if 'Car_sharing' = P1: do nothing, take ScP as before
    # if 'Car_sharing' = P5: half parking in 2060 (minimum = baseline year value to avoid demolition requirements) and linearlly interpolate

def scenario_process_P4 (stocks_forecast_df, param_value):
    
    if param_value == 'P4':
        for type_name in ['road_parking_building', 'road_parking_surface']:
            halved_2060 = stocks_forecast_df.loc[stocks_forecast_df['Type'] == type_name, '2060'] * 0.5
            min_2060 = stocks_forecast_df.loc[stocks_forecast_df['Type'] == type_name, '2025']
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == type_name, '2060'] = np.maximum(halved_2060, min_2060)

        for year in range(2026, 2060):
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_building', str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_surface', str(year)] = np.nan
            
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_building', '2025':'2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_building', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_surface', '2025':'2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_surface', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050
        
    return stocks_forecast_df    
    
for scenario in ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']:
    param_value = input_para.loc[input_para['Parameter_no'] == 'C2', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_P4(stocks_forecast_dict[df_name], param_value)    

#%%%%% Check 3: Fossil-fuel phase out

# Check for each dataframe columns in table in GLOMIS_parameters, sheet="data": 
    # if 'Fossil_phase_out' = P1: do nothing, take ScP as before
    # if 'Fossil_phase_out' = P6: halt expansion of fuel stations and intensify expansion of charging stations 

def scenario_process_P5(stocks_forecast_df, param_value):
    
    if param_value == 'P5':
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_fuel_station', '2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_fuel_station', '2025'] # Set 2060 values to 2024 values for 'other_fuel_station' (assumes to further increase)
        
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_charging_station', '2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_charging_station', '2060'] * 10 # Multiply 2060 values by facto 10 for 'other_charging_station'
        
        for year in range(2026, 2060):
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_fuel_station', str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_charging_station', str(year)] = np.nan
            
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_fuel_station', '2025':'2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_fuel_station', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2060

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_charging_station', '2025':'2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'other_charging_station', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2060
        
    return stocks_forecast_df

for scenario in ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']:
    param_value = input_para.loc[input_para['Parameter_no'] == 'C3', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_P5(stocks_forecast_dict[df_name], param_value)
    
#%%%% Expansion flows

def transform_df(df):
    
    df_melted = df.melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], var_name='Year', value_name='Value')
    df_pivoted = df_melted.pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], columns='Variable', values='Value').reset_index()
    df_pivoted.columns.name = None
    return df_pivoted

stocks_forecast_dict = {key: transform_df(df) for key, df in stocks_forecast_dict.items()} # Pivot year/variables

def calc_flows_exp(df_dict): 
    
    for key, df in df_dict.items():
        df = df.sort_values(by=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'])
        df = df.reset_index(drop=True)
        
        df['Flows_exp'] = df.groupby(['ISO3_CODE', 'Type', 'Material', 'Sensit'])['Stocks'].diff() # Calculate expansion flows
        condition = df['Flows_exp'].isnull()
        next_year_values = df['Flows_exp'].shift(-1)
        df.loc[condition, 'Flows_exp'] = next_year_values[condition]
        
        df['Flows_exp'] = df['Flows_exp'].apply(lambda x: max(0, x)) # Suppress negative expansion flows
        
        df = df.reset_index(drop=True)
        df_dict[key] = df
    
    return df_dict

stocks_forecast_dict = calc_flows_exp(stocks_forecast_dict)
stocks_forecast_dict = {f"stocks_forecast_ScP{i+1}": df for i, (key, df) in enumerate(stocks_forecast_dict.items())}

for key, df in stocks_forecast_dict.items():
    globals()[key] = df    

#%%%% Maintenance flows 

# Lifetime specifications
wc_ratio =  0.2 # Ratio of asphalt wearing course to full road thickness
wc_LT_lc = 12 # 'Standard' wearing course lifetime based on average maintenance derived from Miatto et al. 2017 (lower-class roads)
wc_LT_hc =  8 # Reduced wearing course lifetime: -30% in expected years (high-class roads) (see Svenson 2014 for traffic differences)

# Road markings (Source: Burghardt & Pashkevich 2020)
# rm_LT_plast = 2 # Initial cold plastic layer has LT of 2 years 
# rm_LT_paint = 1 # 0.5 kg/m2 paint is added after 1 year to renew
# rm_LT_glass = 1 # Glass beads are replaced after one year (0.4 kg/m2 applied afer one year with an original 0.35 kg/m2 of glass beads)

# gr_repl =     0.0055 # Guardrails (Source: Guerrieri et al. 2015); replacement factor: 0.55% (11% per LT of 20 years to be replaced)

def gradual_increase(year, start_year=2026, end_year=2030, max_increase=1.5): # Set year (end_year) for when increase in lifetimes is to be reached
    if year < start_year:
        return 1
    elif year > end_year:
        return max_increase
    else:
        return 1 + (max_increase - 1) * (year - start_year) / (end_year - start_year)

wc_ratio = 0.2  # Ratio of asphalt wearing course to full road thickness
wc_LT_lc = 12  # 'Standard' wearing course lifetime based on average maintenance derived from Miatto et al. 2017 (lower-class roads)
wc_LT_hc = 8  # Reduced wearing course lifetime: -30% in expected years (high-class roads) (see Svenson 2014 for traffic differences)

list_lc = ['road_local', 'road_rural', 'road_local_bridge', 'road_rural_bridge', 'road_local_tunnel', 'road_rural_tunnel']
list_hc = ['road_motorway', 'road_primary', 'road_secondary', 'road_tertiary', 'road_motorway_bridge', 'road_primary_bridge', 'road_secondary_bridge', 'road_tertiary_bridge', 'road_motorway_tunnel', 'road_primary_tunnel', 'road_secondary_tunnel', 'road_tertiary_tunnel', 'other_runways_asphalt', 'road_parking_surface']

def calc_flows_maint(df, wc_ratio, wc_LT_lc, wc_LT_hc, input_LT): # Calculation of maintenance flows
    df['Year'] = df['Year'].astype(int)
    
    # Local class
    stocks_forecast_asph_lc = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph_lc = stocks_forecast_asph_lc[stocks_forecast_asph_lc['Material'] == 'asphalt']
    stocks_forecast_asph_lc = stocks_forecast_asph_lc[stocks_forecast_asph_lc['Type'].isin(list_lc)]
    stocks_forecast_asph_lc = pd.merge(stocks_forecast_asph_lc, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    stocks_forecast_asph_lc['Flows_maint'] = (((stocks_forecast_asph_lc['Stocks'] - stocks_forecast_asph_lc['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph_lc['LT'])) + (((stocks_forecast_asph_lc['Stocks'] - stocks_forecast_asph_lc['Flows_exp']) * (wc_ratio)) * (1 / wc_LT_lc))
    stocks_forecast_asph_lc = stocks_forecast_asph_lc.drop(columns=['LT'])
    
    # High class
    stocks_forecast_asph_hc = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph_hc = stocks_forecast_asph_hc[stocks_forecast_asph_hc['Material'] == 'asphalt']
    stocks_forecast_asph_hc = stocks_forecast_asph_hc[stocks_forecast_asph_hc['Type'].isin(list_hc)]
    stocks_forecast_asph_hc = pd.merge(stocks_forecast_asph_hc, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    stocks_forecast_asph_hc['Flows_maint'] = (((stocks_forecast_asph_hc['Stocks'] - stocks_forecast_asph_hc['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph_hc['LT'])) + (((stocks_forecast_asph_hc['Stocks'] - stocks_forecast_asph_hc['Flows_exp']) * (wc_ratio)) * (1 / wc_LT_hc))
    stocks_forecast_asph_hc = stocks_forecast_asph_hc.drop(columns=['LT'])
    
    # Other materials
    stocks_forecast_oth_mat = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_oth_mat = stocks_forecast_oth_mat[stocks_forecast_oth_mat['Material'] != 'asphalt']
    stocks_forecast_oth_mat = pd.merge(stocks_forecast_oth_mat, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    stocks_forecast_oth_mat['Flows_maint'] = (stocks_forecast_oth_mat['Stocks'] - stocks_forecast_oth_mat['Flows_exp']) * (1 / stocks_forecast_oth_mat['LT'])
    stocks_forecast_oth_mat = stocks_forecast_oth_mat.drop(columns=['LT'])
    
    df_result = pd.concat([stocks_forecast_asph_lc, stocks_forecast_asph_hc, stocks_forecast_oth_mat], ignore_index=True)
    df_result['Flows_maint'] = df_result['Flows_maint'].fillna(0)
    df_result['Flows_total'] = df_result['Flows_exp'] + df_result['Flows_maint']
    
    return df_result

for key in stocks_forecast_dict: # Adapt function depending on Parameter_no in input_para
    
    scenario_suffix = key.split('_')[-1]
    scenario_column = f'{scenario_suffix}'
    
    stocks_forecast_dict[key]['Year'] = stocks_forecast_dict[key]['Year'].astype(int)
    
    df_before_2026 = stocks_forecast_dict[key][stocks_forecast_dict[key]['Year'] <= 2025]
    df_after_2026 = stocks_forecast_dict[key][stocks_forecast_dict[key]['Year'] > 2025]
    
    if input_para.loc[input_para['Parameter_no'] == 'C4', scenario_column].values[0] == 'P1':
        input_lt_to_use_before = input_LT
        wc_LT_lc_to_use_before = wc_LT_lc
        wc_LT_hc_to_use_before = wc_LT_hc

        result_before_2026 = calc_flows_maint(df_before_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        result_after_2026 = calc_flows_maint(df_after_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
    else:
        input_lt_to_use_before = input_LT.copy()
        wc_LT_lc_to_use_before = wc_LT_lc
        wc_LT_hc_to_use_before = wc_LT_hc

        result_before_2026 = calc_flows_maint(df_before_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        
        result_after_2026_list = []
        for year, group in df_after_2026.groupby('Year'):
            increase_factor = gradual_increase(year)
            input_lt_to_use_year = input_LT.copy()
            input_lt_to_use_year.loc[input_lt_to_use_year['Material'] == 'asphalt', 'LT'] *= increase_factor
            wc_LT_lc_to_use_year = wc_LT_lc * increase_factor
            wc_LT_hc_to_use_year = wc_LT_hc * increase_factor
            result_year = calc_flows_maint(group, wc_ratio, wc_LT_lc_to_use_year, wc_LT_hc_to_use_year, input_lt_to_use_year)
            result_after_2026_list.append(result_year)

        result_after_2026 = pd.concat(result_after_2026_list, ignore_index=True)

    stocks_forecast_dict[key] = pd.concat([result_before_2026, result_after_2026], ignore_index=True)

for key in stocks_forecast_dict:
    globals()[f"{key}"] = stocks_forecast_dict[key]

df_list = [stocks_forecast_dict[key] for key in stocks_forecast_dict]

#%%% Dataframe merging and aggregation

corresp_types_pub = corresp_types[['Type', 'Type_pub']]
corresp_types_pub = corresp_types_pub.drop_duplicates()

dfs_merged = []

for key, df in stocks_forecast_dict.items():
    merged_df = pd.merge(df, corresp_types_pub[['Type', 'Type_pub']], on='Type', how='left') # Merge with Type_pub
    
    agg_columns = { # Aggregation (area and FU not aggregated, otherwise double-counting)
        'Stocks': 'sum',
        'Flows_exp': 'sum',
        'Flows_maint': 'sum',
        'Flows_total': 'sum'}
    merged_df = merged_df.groupby(['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year']).agg(agg_columns).reset_index()
    
    scenario_name = key.split('_')[-1]  # Add scenario column
    merged_df['Scenario'] = scenario_name
    
    dfs_merged.append(merged_df)

stocks_forecast_comb = pd.concat(dfs_merged, ignore_index=True) # Combined dataframe for all scenarios

#%% Analysis

#%%% Data filter

# filt = aggr_stocks_forecast_ScP1[aggr_stocks_forecast_ScP1['Type_pub'] == 'Motorways']
# filt = filt[filt['ISO3_CODE'] == 'USA']
# filt = filt[filt['Material'] == 'aggregates']
# filt = filt[filt['Scenario'] == 'ScP1']
# filt = filt[filt['Sensit'] == 'mean']

# filt = stocks_forecast_comb[stocks_forecast_comb['Type'] == 'road_motorway']
# filt = filt[filt['ISO3_CODE'] == 'USA']
# filt = filt[filt['Material'] == 'aggregates']
# filt = filt[filt['Scenario'] == 'ScP1']
# filt = filt[filt['Sensit'] == 'mean']

#%%% Visualisation settings

# Materials
col_mat = {
            'aggregates':               '#2B2B2B',
            'asphalt':                  '#454545', 
            'concrete':                 '#717171',
            'glass':                    '#B3B3B3',
            
            'iron_steel':               '#882725',
            'aluminum':                 '#9E463F',
            'copper':                   '#C36E59',
            'other_metals':             '#BA826B',
    
            'timber':                   '#668738',
            'paint':                    '#ECAA1A'}

ord_mat = [
            'aggregates', 
            'asphalt', 
            'concrete', 
            'glass', 
            
            'iron_steel', 
            'aluminum', 
            'copper', 
            'other_metals', 
            
            'timber', 
            'paint']

# Types
col_typ = {
            'road_motorway':            '#9D0000',
            'road_primary':             '#C60303',
            'road_secondary':           '#E21212',
            'road_tertiary':            '#E64F3F',
            'road_local':               '#E65B3F', 
            'road_rural':               '#E97355',
            
            'road_motorway_bridge':     '#A18B26',
            'road_primary_bridge':      '#A18B26',
            'road_secondary_bridge':    '#A18B26',
            'road_tertiary_bridge':     '#A18B26',
            'road_local_bridge':        '#A18B26',
            'road_rural_bridge':        '#A18B26',
            
            'road_motorway_tunnel':     '#B2C51A',
            'road_primary_tunnel':      '#B2C51A',
            'road_secondary_tunnel':    '#B2C51A',
            'road_tertiary_tunnel':     '#B2C51A',
            'road_local_tunnel':        '#B2C51A',
            'road_rural_tunnel':        '#B2C51A',
            
            'road_parking_surface':     '#202020',
            'road_parking_building':    '#474747',
            
            'rail_railway':             '#1788EA', 
            'rail_railway_bridge':      '#55A8F1', 
            'rail_railway_tunnel':      '#83C0F5', 
            
            'rail_subway_ground':       '#1D5D95', 
            'rail_subway_elevated':     '#1D5D95', 
            'rail_subway_underground':  '#1D5D95', 
            'rail_tram':                '#16407C', 
            'rail_other':               '#16407C', 
            
            'rail_railway_building':    '#00C2C3',
            'rail_subway_building':     '#48FEFF',
            
            'other_runways_asphalt':    '#1D7C16', 
            'other_runways_concrete':   '#5CD154',
            'other_runways_unpaved':    '#7FDB79',
            
            'other_fuel_station':       '#A548FF',
            'other_charging_station':   '#8304FF',
            
            'other_guardrails':         '#CF00A5',
            'other_road_signs':         '#FC00C9',
            'other_road_markings':      '#FF77E4'}

col_typ_aggr = {
            'Motorways':                '#000000',
            'Primary roads':            '#555555',
            'Secondary roads':          '#000000',
            'Tertiary roads':           '#555555',
            'Local roads':              '#000000',
            'Rural roads':              '#555555',
            'Road bridges':             '#000000',
            'Road tunnels':             '#555555',
            'Railway':                  '#000000',
            'Railway bridges':          '#555555',
            'Railway tunnels':          '#000000',
            'Subway':                   '#555555',
            'Trams and other':          '#000000',
            'Train stations':           '#555555',
            'Parking':                  '#000000',
            'Fuel stations':            '#555555',
            'Charging stations':        '#000000',
            'Associated infrastructure':'#555555'}


ord_typ = [
            'road_motorway', 
            'road_primary', 
            'road_secondary', 
            'road_tertiary', 
            'road_local',
            'road_rural',
            
            'road_motorway_bridge',
            'road_primary_bridge',
            'road_secondary_bridge',
            'road_tertiary_bridge',
            'road_local_bridge',
            'road_rural_bridge',
            
            'road_motorway_tunnel',
            'road_primary_tunnel',
            'road_secondary_tunnel',
            'road_tertiary_tunnel',
            'road_local_tunnel',
            'road_rural_tunnel',
            
            'road_parking_surface', 
            'road_parking_building',
            
            'rail_railway', 
            'rail_railway_bridge', 
            'rail_railway_tunnel', 
            
            'rail_subway_ground', 
            'rail_subway_elevated',
            'rail_subway_underground', 
            'rail_tram',
            'rail_other',
            
            'rail_railway_building', 
            'rail_subway_building',
            
            'other_runways_asphalt', 
            'other_runways_concrete', 
            'other_runways_unpaved', 
            
            'other_fuel_station', 
            'other_charging_station', 
            
            'other_guardrails', 
            'other_road_signs', 
            'other_road_markings']
   
ord_typ_aggr = [
            'Motorways',
            'Primary roads',
            'Secondary roads',
            'Tertiary roads',
            'Local roads',
            'Rural roads',
            'Road bridges',
            'Road tunnels',
            'Railway',
            'Railway bridges',
            'Railway tunnels',
            'Subway',
            'Trams and other',
            'Train stations',
            'Parking',
            'Fuel stations',
            'Charging stations',
            'Associated infrastructure']
    
# Income level regions (World Bank)
col_inc = {
            'HI':       '#4369AF',
            'UMI':      '#368D57',
            'LMI':      '#B6A922',
            'LI':       '#8A4642'}

ord_inc = ['HI', 'UMI', 'LMI', 'LI']

# Geographical regions (SSP)
col_ssp = {
            'R12_NAM':  '#000000',
            'R12_WEU':  '#737373',
            'R12_LAM':  '#664DE0',
            'R12_CHN':  '#652790',
            'R12_AFR':  '#9B319B',
            'R12_SAS':  '#C24C60',
            'R12_PAS':  '#E67754',
            'R12_MEA':  '#FFC966',
            'R12_FSU':  '#DFE859',
            'R12_EEU':  '#91C954',
            'R12_PAO':  '#5BC27C',
            'R12_RCPA': '#62AEBC'}

ord_ssp = [ 'R12_NAM', 
            'R12_WEU',
            'R12_LAM', 
            'R12_CHN', 
            'R12_AFR', 
            'R12_SAS', 
            'R12_PAS', 
            'R12_MEA', 
            'R12_FSU', 
            'R12_EEU', 
            'R12_PAO', 
            'R12_RCPA']

#%%% Material stocks

select_sensit = 'low' # Select sensitivity: low, mean, high

#%%%% Total stocks (scenario comparison)

scenarios_overview_stocks = stocks_forecast_comb.copy()
scenarios_overview_stocks = scenarios_overview_stocks[scenarios_overview_stocks['Sensit'] == select_sensit] 
scenarios_overview_stocks = scenarios_overview_stocks.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
scenarios_overview_stocks = scenarios_overview_stocks.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()

scenarios_overview_stocks_low = stocks_forecast_comb.copy()
scenarios_overview_stocks_low = scenarios_overview_stocks_low[scenarios_overview_stocks_low['Sensit'] == "low"] 
scenarios_overview_stocks_low = scenarios_overview_stocks_low.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
scenarios_overview_stocks_low = scenarios_overview_stocks_low.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()

pivot_df = scenarios_overview_stocks.copy()
pivot_df = pivot_df[~pivot_df['Year'].isin(['2022', '2023'])]
pivot_df['Year'] = pivot_df['Year'].astype(int)
pivot_df = pd.melt(pivot_df, id_vars=['Sensit', 'Year'], value_vars=['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6'], var_name='Scenario', value_name='Stocks')
pivot_df['Stocks'] = pivot_df['Stocks'] / 1e9

for scenario in pivot_df['Scenario'].unique():
    scenario_data = pivot_df[pivot_df['Scenario'] == scenario]
    plt.plot(scenario_data['Year'], scenario_data['Stocks'], label=scenario)

plt.xlabel('Year')
plt.ylabel('Material stocks (Gt)')
plt.title('Global mobility infrastructure stocks')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)
plt.ylim(0, 1100) 
    
output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Total stocks (scenario comparison, with uncertainty)

sensit_levels = ['low', 'mean', 'high']
df_dict = {}

for sensit in sensit_levels:
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin(['2022', '2023'])]

merged_df = df_dict['mean'].copy()
for scenario in ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']:
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(10, 6))

for scenario in ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']:
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data = merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low'] /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario)
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year')
plt.ylabel('Material stocks (Gt)')
plt.title('Global mobility infrastructure stocks')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)
plt.ylim(0, 2000)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total_error.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Total road-based stocks (scenario comparison)

scenarios_overview_stocks_roads = stocks_forecast_comb.copy()
scenarios_overview_stocks_roads = scenarios_overview_stocks_roads[scenarios_overview_stocks_roads['Sensit'] == select_sensit] 
scenarios_overview_stocks_roads = scenarios_overview_stocks_roads[scenarios_overview_stocks_roads['Type'].str.startswith('road_') | scenarios_overview_stocks_roads['Type'].isin(['other_fuel_station', 'other_charging_station', 'other_guardrails', 'other_road_signs', 'other_road_markings'])]
scenarios_overview_stocks_roads = scenarios_overview_stocks_roads.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
scenarios_overview_stocks_roads = scenarios_overview_stocks_roads.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()

pivot_df = scenarios_overview_stocks_roads.copy()
pivot_df = pivot_df[~pivot_df['Year'].isin(['2022', '2023'])]
pivot_df['Year'] = pivot_df['Year'].astype(int)
pivot_df = pd.melt(pivot_df, id_vars=['Sensit', 'Year'], value_vars=['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6'], var_name='Scenario', value_name='Stocks')
pivot_df['Stocks'] = pivot_df['Stocks'] / 1e9

for scenario in pivot_df['Scenario'].unique():
    scenario_data = pivot_df[pivot_df['Scenario'] == scenario]
    plt.plot(scenario_data['Year'], scenario_data['Stocks'], label=scenario)

plt.xlabel('Year')
plt.ylabel('Material stocks (Gt)')
plt.title('Global road-based infrastructure stocks')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_road.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Total rail-based stocks (scenario comparison)

scenarios_overview_stocks_rail = stocks_forecast_comb.copy()
scenarios_overview_stocks_rail = scenarios_overview_stocks_rail[scenarios_overview_stocks_rail['Sensit'] == select_sensit] 
scenarios_overview_stocks_rail = scenarios_overview_stocks_rail[scenarios_overview_stocks_rail['Type'].str.startswith('rail_')]
scenarios_overview_stocks_rail = scenarios_overview_stocks_rail.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
scenarios_overview_stocks_rail = scenarios_overview_stocks_rail.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()

pivot_df = scenarios_overview_stocks_rail.copy()
pivot_df = pivot_df[~pivot_df['Year'].isin(['2022', '2023'])]
pivot_df['Year'] = pivot_df['Year'].astype(int)
pivot_df = pd.melt(pivot_df, id_vars=['Sensit', 'Year'], value_vars=['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6'], var_name='Scenario', value_name='Stocks')
pivot_df['Stocks'] = pivot_df['Stocks'] / 1e9

for scenario in pivot_df['Scenario'].unique():
    scenario_data = pivot_df[pivot_df['Scenario'] == scenario]
    plt.plot(scenario_data['Year'], scenario_data['Stocks'], label=scenario)

plt.xlabel('Year')
plt.ylabel('Material stocks (Gt)')
plt.title('Global rail-based infrastructure stocks')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_rail.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Total flows (scenario comparison)

scenarios_overview_flows = stocks_forecast_comb.copy()
scenarios_overview_flows = scenarios_overview_flows[scenarios_overview_flows['Sensit'] == select_sensit] 
scenarios_overview_flows = scenarios_overview_flows.groupby(['Scenario', 'Sensit', 'Year'])['Flows_total'].sum().reset_index()
scenarios_overview_flows = scenarios_overview_flows.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_total').reset_index()

pivot_df = scenarios_overview_flows.copy()
pivot_df = pivot_df[~pivot_df['Year'].isin(['2022', '2023'])]
pivot_df['Year'] = pivot_df['Year'].astype(int)
pivot_df = pd.melt(pivot_df, id_vars=['Sensit', 'Year'], value_vars=['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6'], var_name='Scenario', value_name='Flows_total')
pivot_df['Flows_total'] = pivot_df['Flows_total'] / 1e9

for scenario in pivot_df['Scenario'].unique():
    scenario_data = pivot_df[pivot_df['Scenario'] == scenario]
    plt.plot(scenario_data['Year'], scenario_data['Flows_total'], label=scenario)

plt.xlabel('Year')
plt.ylabel('Material flows (Gt/a)')
plt.title('Global mobility infrastructure total flows')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/scenarios_overview_flows_total.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Expansion flows (scenario comparison)

scenarios_overview_flows_exp = stocks_forecast_comb.copy()
scenarios_overview_flows_exp = scenarios_overview_flows_exp[scenarios_overview_flows_exp['Sensit'] == select_sensit] 
scenarios_overview_flows_exp = scenarios_overview_flows_exp.groupby(['Scenario', 'Sensit', 'Year'])['Flows_exp'].sum().reset_index()
scenarios_overview_flows_exp = scenarios_overview_flows_exp.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_exp').reset_index()

pivot_df = scenarios_overview_flows_exp.copy()
pivot_df = pivot_df[~pivot_df['Year'].isin(['2022', '2023'])]
pivot_df['Year'] = pivot_df['Year'].astype(int)
pivot_df = pd.melt(pivot_df, id_vars=['Sensit', 'Year'], value_vars=['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6'], var_name='Scenario', value_name='Flows_total')
pivot_df['Flows_total'] = pivot_df['Flows_total'] / 1e9

for scenario in pivot_df['Scenario'].unique():
    scenario_data = pivot_df[pivot_df['Scenario'] == scenario]
    plt.plot(scenario_data['Year'], scenario_data['Flows_total'], label=scenario)

plt.xlabel('Year')
plt.ylabel('Material flows (Gt/a)')
plt.title('Global mobility infrastructure expansion flows')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/scenarios_overview_flows_exp.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Maintenance/replacement flows (scenario comparison)

scenarios_overview_flows_maint = stocks_forecast_comb.copy()
scenarios_overview_flows_maint = scenarios_overview_flows_maint[scenarios_overview_flows_maint['Sensit'] == select_sensit] 
scenarios_overview_flows_maint = scenarios_overview_flows_maint.groupby(['Scenario', 'Sensit', 'Year'])['Flows_maint'].sum().reset_index()
scenarios_overview_flows_maint = scenarios_overview_flows_maint.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_maint').reset_index()

pivot_df = scenarios_overview_flows_maint.copy()
pivot_df = pivot_df[~pivot_df['Year'].isin(['2022', '2023'])]
pivot_df['Year'] = pivot_df['Year'].astype(int)
pivot_df = pd.melt(pivot_df, id_vars=['Sensit', 'Year'], value_vars=['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6'], var_name='Scenario', value_name='Flows_total')
pivot_df['Flows_total'] = pivot_df['Flows_total'] / 1e9

for scenario in pivot_df['Scenario'].unique():
    scenario_data = pivot_df[pivot_df['Scenario'] == scenario]
    plt.plot(scenario_data['Year'], scenario_data['Flows_total'], label=scenario)

plt.xlabel('Year')
plt.ylabel('Material flows (Gt/a)')
plt.title('Global mobility infrastructure maintenance/replacement flows')
plt.legend(title='Scenario', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/scenarios_overview_flows_maint.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Stocks by material

def aggr_stocks_global_mat(df):
    global_mat_stocks = df[df['Year'] != '2023']
    global_mat_stocks = global_mat_stocks[global_mat_stocks['Sensit'] == 'mean']
    global_mat_stocks = global_mat_stocks.groupby(['Year', 'Material'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Material', aggfunc='sum', fill_value=0)
    global_mat_stocks = global_mat_stocks.reindex(columns=ord_mat)
    return global_mat_stocks

def plot_stocks_global_mat(global_mat_stocks, df_name, output_folder='output/figures/stocks_mat'):
    years = global_mat_stocks.index
    materials = global_mat_stocks.columns
    by_material = global_mat_stocks.T.values / 1e9  # Convert to Gt

    col_mat_list = [col_mat[material] for material in materials]

    plt.figure(figsize=(12, 8))
    plt.stackplot(years, by_material, labels=materials, colors=col_mat_list, alpha=0.8)

    plt.title('Global mobility infrastructure', fontsize=14)
    plt.suptitle(df_name, fontsize=12, y=0.93)
    plt.xlabel('Year', fontsize=14)
    plt.ylabel('Material stocks (Gt)', fontsize=14)  
    plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=12)
    plt.xticks(ticks=years[::2], labels=years[::2], fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True)
    plt.ylim(0, 800) 

    filename = os.path.join(output_folder, f"{df_name}_mat.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for i in range(1, 7):
    stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
    if stocks_forecast_p is not None:
        global_mat_stocks_p = aggr_stocks_global_mat(stocks_forecast_p)
        plot_stocks_global_mat(global_mat_stocks_p, f'stocks_forecast_ScP{i}')
        
#%%%% Stocks by infrastructure type            

# Disaggregated    
        
def aggr_stocks_global_typ(df):
    global_typ_stocks = df[df['Year'] != '2023']
    global_typ_stocks = global_typ_stocks[global_typ_stocks['Sensit'] == 'mean']
    global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type', aggfunc='sum', fill_value=0)
    global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ) / 1e9  # Convert to Gt
    return global_typ_stocks

def plot_stocks_global_typ(global_typ_stocks, df_name, output_folder='output/figures/stocks_typ'):
    years = global_typ_stocks.index
    types = global_typ_stocks.columns
    by_type = global_typ_stocks.T.values

    col_typ_list = [col_typ[type_] for type_ in types]

    plt.figure(figsize=(12, 8))
    plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

    plt.title('Global mobility infrastructure', fontsize=14)
    plt.suptitle(df_name, fontsize=12, y=0.93)
    plt.xlabel('Year', fontsize=14)
    plt.ylabel('Material stocks (Gt)', fontsize=14) 
    plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=12)
    plt.xticks(ticks=years[::2], labels=years[::2], fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True)
    plt.ylim(0, 800)

    filename = os.path.join(output_folder, f"{df_name}_typ.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for i in range(1, 7):
    stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
    if stocks_forecast_p is not None:
        global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
        plot_stocks_global_typ(global_typ_stocks_p, f'stocks_forecast_ScP{i}') 
        
# Aggregated (Error: values are doubled; quick-fixed with *0.5, however, not exactly doubled)
        
def aggr_stocks_global_typ(df):
    global_typ_stocks = df[df['Year'] != '2023']
    global_typ_stocks = global_typ_stocks[global_typ_stocks['Sensit'] == 'mean']
    global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type_pub'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type_pub', aggfunc='sum', fill_value=0)
    global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ_aggr)
    return global_typ_stocks

def plot_stocks_global_typ(global_typ_stocks, df_name, output_folder='output/figures/stocks_typ'):
    years = global_typ_stocks.index
    types = global_typ_stocks.columns
    by_type = global_typ_stocks.T.values / 1e9  # Convert to Gt

    col_typ_list = [col_typ_aggr[type_] for type_ in types]

    plt.figure(figsize=(12, 8))
    plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

    plt.title('Global mobility infrastructure')
    plt.suptitle(df_name, fontsize=12, y=0.93)
    plt.xlabel('Year', fontsize=14)
    plt.ylabel('Material stocks (Gt)', fontsize=14)  
    plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=12)
    plt.xticks(ticks=years[::2], labels=years[::2], fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True)
    plt.ylim(0, 800) 

    filename = os.path.join(output_folder, f"{df_name}_mat.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for i in range(1, 7):
    stocks_forecast_p = globals().get(f'aggr_stocks_forecast_ScP{i}', None)
    
    if stocks_forecast_p is not None:
        global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
        plot_stocks_global_typ(global_typ_stocks_p, f'aggr_stocks_forecast_ScP{i}')
        

#%%%% Stocks by income region

def aggr_stocks_global_inc(df):
    global_inc_stocks = df[df['Year'] != '2023']
    global_inc_stocks = global_inc_stocks[global_inc_stocks['Sensit'] == 'mean']
    global_inc_stocks = pd.merge(global_inc_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
    global_inc_stocks = global_inc_stocks[['Year', 'Stocks', 'region_code']]
    global_inc_stocks = global_inc_stocks.groupby(['Year', 'region_code'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='region_code', aggfunc='sum', fill_value=0)
    global_inc_stocks = global_inc_stocks.reindex(columns=ord_inc) / 1e9  # Convert to Gt
    return global_inc_stocks

def plot_stocks_global_inc(global_inc_stocks, df_name, output_folder='output/figures/stocks_inc'):
    years = global_inc_stocks.index
    income = global_inc_stocks.columns
    by_income = global_inc_stocks.T.values

    col_inc_list = [col_inc[region_code] for region_code in income]

    plt.figure(figsize=(12, 8))
    plt.stackplot(years, by_income, labels=income, colors=col_inc_list, alpha=0.8)

    plt.title('Global mobility infrastructure', fontsize=14)
    plt.suptitle(df_name, fontsize=12, y=0.93)
    plt.xlabel('Year', fontsize=14)
    plt.ylabel('Material stocks (Gt)', fontsize=14)
    plt.legend(title='Income level', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=12)
    plt.xticks(ticks=years[::2], labels=years[::2], fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True)
    plt.ylim(0, 800)

    filename = os.path.join(output_folder, f"{df_name}_inc.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for i in range(1, 7):
    stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
    if stocks_forecast_p is not None:
        global_inc_stocks_p = aggr_stocks_global_inc(stocks_forecast_p)
        plot_stocks_global_inc(global_inc_stocks_p, f'stocks_forecast_ScP{i}')
        
#%%%% Stocks by geographical region

def aggr_stocks_global_ssp(df):
    global_ssp_stocks = df[df['Year'] != '2023']
    global_ssp_stocks = global_ssp_stocks[global_ssp_stocks['Sensit'] == 'mean']
    global_ssp_stocks = pd.merge(global_ssp_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
    global_ssp_stocks = global_ssp_stocks[['Year', 'Stocks', 'SSP_R12']]
    global_ssp_stocks = global_ssp_stocks.groupby(['Year', 'SSP_R12'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='SSP_R12', aggfunc='sum', fill_value=0)
    global_ssp_stocks = global_ssp_stocks.reindex(columns=ord_ssp) / 1e9  # Convert to Gt
    return global_ssp_stocks

def plot_stocks_global_ssp(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp'):
    years = global_ssp_stocks.index
    ssp = global_ssp_stocks.columns
    by_ssp = global_ssp_stocks.T.values

    col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

    plt.figure(figsize=(12, 8))
    plt.stackplot(years, by_ssp, labels=ssp, colors=col_ssp_list, alpha=0.8)

    plt.title('Global mobility infrastructure', fontsize=14)
    plt.suptitle(df_name, fontsize=12, y=0.93)
    plt.xlabel('Year', fontsize=14)
    plt.ylabel('Material stocks (Gt)', fontsize=14)
    plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=12)
    plt.xticks(ticks=years[::2], labels=years[::2], fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True)
    plt.ylim(0, 800)

    filename = os.path.join(output_folder, f"{df_name}_inc.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for i in range(1, 7):
    stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
    if stocks_forecast_p is not None:
        global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
        plot_stocks_global_ssp(global_ssp_stocks_p, f'stocks_forecast_ScP{i}')
          
# Line chart

def plot_stocks_global_ssp_line(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp_line'):
    years = global_ssp_stocks.index
    ssp = global_ssp_stocks.columns
    by_ssp = global_ssp_stocks.T.values

    col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

    plt.figure(figsize=(12, 8))
    
    for i, ssp_region in enumerate(ssp):
        plt.plot(years, by_ssp[i], label=ssp_region, color=col_ssp_list[i], linewidth=2)  # Bolder lines
        plt.scatter(years, by_ssp[i], color=col_ssp_list[i], s=20)  # Dots for yearly values

    plt.title('Global mobility infrastructure', fontsize=14)
    plt.suptitle(df_name, fontsize=12, y=0.93)
    plt.xlabel('Year', fontsize=14)
    plt.ylabel('Material stocks (Gt)', fontsize=14)
    plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=12)
    plt.xticks(ticks=years[::2], labels=years[::2], fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True)
    plt.ylim(0, 200)

    filename = os.path.join(output_folder, f"{df_name}_inc_line.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for i in range(1, 7):
    stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
    if stocks_forecast_p is not None:
        global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
        plot_stocks_global_ssp_line(global_ssp_stocks_p, f'stocks_forecast_ScP{i}')
             
                
#%% Clean-up
# Delete redundant intermediate variables
# del stocks_forecast_dict, stocks_Sc_target_list, stocks_ScP2_target, stocks_ScP3_target, merged_df, corresp_types_pub, i, parameter_value, scenario_col, input_invent_OSM, input_invent_other, input_invent_runways, invent_runways_trans, invent_OSM_trans, invent_OSM_stocks, invent_runways_stocks, invent_other_trans, input_runways_codes, input_runways_surface, input_widths, input_widths_low, input_widths_high, input_MI, input_MI_mean, input_MI_low, input_MI_high, invent_other_trans_gr, invent_other_trans_rm, invent_other_trans_rs, typ_other_gr, typ_other_rm, typ_other_rs, iso3, missing_iso, row_energy, new_rows, new_rows_df,input_energy_expanded, year, energy_value, input_energy_base, stocks_base_year, stocks_forecast_mean, stocks_forecast_low, stocks_forecast_high, name, columns_to_drop, stocks_ScP2_calc, stocks_ScP2_calc_ty, stocks_ScP2_calc_ty_disaggr, stocks_ScP2_calc_shares, stocks_ScP2_calc_shares_t, stocks_ScP2_calc_total, stocks_ScP2_disaggr_mean, stocks_ScP2_disaggr_low, stocks_ScP2_disaggr_high, stocks_ScP2_disaggr_pop, input_POP_2060, cols_to_nan, mat_no, key, input_LT, years_drop, scenario_column, scenario_suffix, scenario_value, wc_LT_lc, wc_LT_hc, list_lc, list_hc, wc_ratio, columns_order, column, columns, columns_to_update, df_after_2025, df_before_2025, df, df_list, df_name, filt, global_inc_stocks_p, global_mat_stocks_p, global_typ_stocks_p, input_energy_mod, input_lt_to_use_after, input_lt_to_use_before, scenario_data, select_sensit, stocks_forecast_calc, stocks_forecast_p, wc_LT_hc_to_use_after, wc_LT_hc_to_use_before, wc_LT_lc_to_use_after, wc_LT_lc_to_use_before, specific_materials, ScP2_stocks_threshold, scenario, result_after_2025, result_before_2025, pivot_df, param_value, condition, stocks_ScP3_edit, stocks_ScP3_edit_rail, stocks_ScP3_edit_road, stocks_ScP3_edit_rail_melt, stocks_ScP3_edit_road_melt, stocks_ScP3_other, stocks_ScP3_shares_rail, stocks_ScP3_shares_road, stocks_ScP3_shares_rr, stocks_ScP3_shares_rr_rail, stocks_ScP3_shares_rr_road, stocks_ScP3_shares_rr_rail_mod, stocks_ScP3_shares_rr_road_mod, stocks_ScP3_target_shares, stocks_ScP3_total, stocks_ScP3_total_melt, stocks_ScP3_total_rail, stocks_ScP3_total_rail, stocks_ScP3_total_rail_disag, stocks_ScP3_total_road, stocks_ScP3_total_road_disag, stocks_ScP3_type_sum, stocks_ScP3_type_sum_melt, stocks_ScP3_type_sum_rail, stocks_ScP3_type_sum_rail_melt, stocks_ScP3_type_sum_road, stocks_ScP3_type_sum_road_melt, full_years, input_pop_imp 
# del filt1, filt2
