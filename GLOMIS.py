#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jun  4 09:16:27 2024
GLOBAL MOBILTIY INFRASTRUCTURE STOCKS (GLOMIS)
@author: andrebaumgart
"""

#%% Notes

# Prepare vkm-coupled forecast at country level (MESSAGEix-Transport forecast)

# Add age-cohort model with survival functions from MISO2
# https://lifelines.readthedocs.io/en/latest/Quickstart.html

# When adding MI factors check input_para:
# Add rule that MI factors are placed in C4 (LT extension) with ones that facilitate LT extension (region-specific?)

# Improve road maintenance data: more technical aspects? Addition of new materials (polymers?)
# Increase the frequency of maintenance required for motorways (more freight transport) and add maintenance for gravel roads (gravel has to be added in intervals)

# Couple parameters: if population changes, pkm change, thus changing stock expansion and maintenance requirements 

#%% Packages

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import seaborn as sns
from functools import reduce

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

input_MI = reduce(lambda left, right: pd.merge(left, right, on=['Region_MI', 'Material', 'Type'], how='inner'), [input_MI_mean, input_MI_low, input_MI_high])

input_LT = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_LT.xlsx'), sheet_name='values') # Lifetime assumptions
input_LT = input_LT[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'LT'}).rename(columns={'Region': 'Region_LT'})

input_LT_ext = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_LT.xlsx'), sheet_name='values_ext') # Lifetime assumptions
input_LT_ext = input_LT_ext[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'LT'}).rename(columns={'Region': 'Region_LT'})

input_NGR = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_NGR.xlsx'), sheet_name='values') # Network growth rates (only for background scenario)
input_NGR = input_NGR[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'NGR'}).rename(columns={'Region': 'Region_NGR'}).drop(columns=['Material'])

input_widths = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_widths.xlsx'), sheet_name='values') # Width assumptions (until areas are calculated in GIS)
input_widths = input_widths[['Region', 'Material', 'Type', 2023]].rename(columns={2023: 'Width'}).rename(columns={'Region': 'Region_widths'}).drop(columns=['Material'])

#%%% Additional inputs 
   
corresp_regions = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='regions') # Correspondence table for regions 
corresp_types = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='types') # Correspondence table for regions 

input_runways_codes = pd.read_csv(os.path.join(main_path, 'input/GLOMIS_runways/input/airport-codes.csv'), sep=';', usecols=['ident', 'iso_country']).rename(columns={'ident':'airport_ident'}).rename(columns={'iso_country':'ISO2'}).merge(corresp_regions[['ISO2', 'ISO3_CODE']], on=['ISO2'], how='inner').drop(columns=['ISO2'])
input_runways_surface = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='pavement_types')

#%% Model

#%%% Material stocks (baseline)

#%%%% OSM data

invent_OSM_trans = pd.melt(input_invent_OSM, id_vars=['ISO3_CODE'], value_vars=input_invent_OSM.columns[3:], var_name='osm_class', value_name='FU') # Length (FU) unit = m
invent_OSM_trans = pd.merge(invent_OSM_trans, corresp_types[['osm_class', 'Type']], on=['osm_class'], how='inner')
invent_OSM_trans = invent_OSM_trans[['ISO3_CODE', 'Type', 'FU']]
invent_OSM_trans = pd.merge(invent_OSM_trans, corresp_regions[['ISO3_CODE', 'Region_widths', 'Region_MI', 'Region_NGR']], on=['ISO3_CODE'], how='inner')
invent_OSM_trans = invent_OSM_trans.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI', 'Region_NGR', 'FU']).sum().reset_index()

invent_OSM_trans = pd.merge(invent_OSM_trans, input_widths, on=['Region_widths', 'Type'], how='inner')
invent_OSM_trans['Area'] = invent_OSM_trans['FU'] * invent_OSM_trans['Width'] # Calculate areas by multiplying lengths (FU) and widths; area unit = m2 (redundant with OSM update)

invent_OSM_stocks = pd.merge(invent_OSM_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_OSM_stocks['Stocks'] = invent_OSM_stocks['Area'] * invent_OSM_stocks['MI'] # Calculate material stocks per infrastructure type; stocks unit = kg
invent_OSM_stocks['Stocks_low'] = invent_OSM_stocks['Area'] * invent_OSM_stocks['MI_low'] # Low-estimate stocks
invent_OSM_stocks['Stocks_high'] = invent_OSM_stocks['Area'] * invent_OSM_stocks['MI_high'] # High-estimate stocks
invent_OSM_stocks = invent_OSM_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Region_widths', 'Region_MI'])

#%%%% OA runways

invent_runways_trans = pd.merge(input_invent_runways, input_runways_codes, on=['airport_ident'], how='inner')
invent_runways_trans = pd.merge(invent_runways_trans, input_runways_surface, on=['surface'], how='inner')
invent_runways_trans['surface_type'] = invent_runways_trans['surface_type'].str.replace('Asphalt', 'other_runways_asphalt')
invent_runways_trans['surface_type'] = invent_runways_trans['surface_type'].str.replace('Concrete', 'other_runways_concrete')
invent_runways_trans['surface_type'] = invent_runways_trans['surface_type'].str.replace('Unpaved', 'other_runways_unpaved')
invent_runways_trans = invent_runways_trans.rename(columns={'surface_type': 'Type'})

invent_runways_trans['FU'] = invent_runways_trans['length_ft'] * 0.3048 # Convert to feet
invent_runways_trans['Width'] = invent_runways_trans['width_ft'] * 0.3048 # Convert to feet 
invent_runways_trans = invent_runways_trans[['ISO3_CODE', 'Type', 'FU', 'Width']]
invent_runways_trans['Area'] = invent_runways_trans['FU'] * invent_runways_trans['Width'] # Calculate area per airport
invent_runways_trans = invent_runways_trans.groupby(['ISO3_CODE', 'Type']).sum().reset_index()

invent_runways_trans = pd.merge(invent_runways_trans, corresp_regions[['ISO3_CODE', 'Region_widths', 'Region_MI', 'Region_NGR']], on=['ISO3_CODE'], how='inner')
invent_runways_stocks = pd.merge(invent_runways_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_runways_stocks['Stocks'] = invent_runways_stocks['Area'] * invent_runways_stocks['MI'] # Calculate material stocks; stocks unit = kg
invent_runways_stocks['Stocks_low'] = invent_runways_stocks['Area'] * invent_runways_stocks['MI_low'] # Low-estimate stocks
invent_runways_stocks['Stocks_high'] = invent_runways_stocks['Area'] * invent_runways_stocks['MI_high'] # High-estimate stocks
invent_runways_stocks = invent_runways_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Region_widths', 'Region_MI'])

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
invent_other_trans_gr = invent_other_trans_gr.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI', 'Region_NGR']).sum().reset_index()

invent_other_trans_rm = invent_OSM_trans.copy()
invent_other_trans_rm = invent_other_trans_rm[invent_other_trans_rm['Type'].isin(typ_other_rm.keys())]
invent_other_trans_rm['Type'] = 'other_road_markings'
invent_other_trans_rm = invent_other_trans_rm.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI', 'Region_NGR']).sum().reset_index()

invent_other_trans_rs = invent_OSM_trans.copy()
invent_other_trans_rs = invent_other_trans_rs[invent_other_trans_rs['Type'].isin(typ_other_rs.keys())]
invent_other_trans_rs['Type'] = 'other_road_signs'
invent_other_trans_rs = invent_other_trans_rs.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI', 'Region_NGR']).sum().reset_index()

invent_other_trans = pd.concat([invent_other_trans_gr, invent_other_trans_rm, invent_other_trans_rs], ignore_index=True)
invent_other_trans['Width'] = 0
invent_other_trans['Area'] = 0
invent_other_trans = pd.merge(invent_other_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_other_trans['Stocks'] = invent_other_trans['FU'] * invent_other_trans['MI'] # Calculate material stocks per infrastructure type; stocks unit = kg
invent_other_trans['Stocks_low'] = invent_other_trans['FU'] * invent_other_trans['MI_low'] # Low-estimate stocks
invent_other_trans['Stocks_high'] = invent_other_trans['FU'] * invent_other_trans['MI_high'] # High-estimate stocks
invent_other_trans = invent_other_trans.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Region_widths', 'Region_MI'])

#%%%% Total stocks

stocks_base = pd.concat([invent_OSM_stocks, invent_runways_stocks, invent_other_trans], ignore_index=True) # Merge all infrastructure types for total baseline stock estimate

print(f"Total stocks in roads (2024): {invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks'].sum() / 10**9:.0f} [{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks_low'].sum() / 10**9:.0f}-{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in railway (2024): {invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks'].sum() / 10**9:.0f} [{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks_low'].sum() / 10**9:.0f}-{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in runways (2024): {invent_runways_stocks['Stocks'].sum() / 10**9:.2f} [{invent_runways_stocks['Stocks_low'].sum() / 10**9:.2f}-{invent_runways_stocks['Stocks_high'].sum() / 10**9:.2f}] Gt")
print(f"Total stocks in other infra (2024): {invent_other_trans['Stocks'].sum() / 10**9:.2f} [{invent_other_trans['Stocks_low'].sum() / 10**9:.2f}-{invent_other_trans['Stocks_high'].sum() / 10**9:.2f}] Gt")

del input_invent_OSM, input_invent_other, input_invent_runways, invent_runways_trans, invent_OSM_trans, invent_OSM_stocks, invent_runways_stocks, invent_other_trans, input_runways_codes, input_runways_surface, input_widths, input_MI, input_MI_mean, input_MI_low, input_MI_high, invent_other_trans_gr, invent_other_trans_rm, invent_other_trans_rs, typ_other_gr, typ_other_rm, typ_other_rs

#%%% Scenarios

#%%%% Background scenario (ScP1)

# To be replaced with vkm scenarios-coupled forecast (MESSAGEix-Transport)
# Interim replacement with GDP-coupled forecast

stocks_forecast = pd.merge(stocks_base, input_NGR, on=['Type', 'Region_NGR'], how='inner').drop(columns=['Region_NGR'])
stocks_forecast = pd.melt(stocks_forecast, id_vars=['ISO3_CODE', 'Type', 'Material', 'NGR'], var_name='Variable', value_name='Value')
stocks_forecast['2023'] = stocks_forecast['Value'] * (2 - stocks_forecast['NGR']) # Retrospectively calculate material stocks for 2023
stocks_forecast['2024'] = stocks_forecast['Value']

for year in range(2025, 2101): 
    prev_year = year - 1
    stocks_forecast[str(year)] = stocks_forecast[str(prev_year)] * stocks_forecast['NGR']
    
stocks_forecast = stocks_forecast.drop(columns=['Value', 'NGR'])

stocks_forecast.columns = stocks_forecast.columns.astype(str)
# print(stocks_forecast.dtypes)

stocks_forecast = stocks_forecast.copy()

stocks_forecast_dict = {f'stocks_forecast_ScP{i}': stocks_forecast.copy() for i in range(1, 7)} # Change last value depending on number of scenarios
for name, df in stocks_forecast_dict.items():
    globals()[name] = df

del name, year, prev_year, input_NGR

#%%%% Stock-based scenarios

#%%%%% Check 1: Forecast / convergence

# Check for each dataframe columns in table in GLOMIS_parameters, sheet="data": 
    # if 'Convergence' = P1: use ScP1
    # if 'Convergence' = P2, P3: use specific replace target year stocks and interpolate

# Definitions of target year stock levels  

stocks_ScP2_target = stocks_forecast.copy()
stocks_ScP2_target['2100'] =  stocks_ScP2_target['2100'] * 1.25 # ScP2: Convergence to decent stock levels 
stocks_ScP2_target = stocks_ScP2_target[['ISO3_CODE', 'Type', 'Material', 'Variable', '2100']]
stocks_ScP2_target = stocks_ScP2_target.rename(columns={'2100': '2100_sc'})

stocks_ScP3_target = stocks_forecast.copy()
stocks_ScP3_target['2100'] =  stocks_ScP3_target['2100'] * 1.50 # ScP3: Convergence to rail-based infrastructure 
stocks_ScP3_target = stocks_ScP3_target[['ISO3_CODE', 'Type', 'Material', 'Variable', '2100']]
stocks_ScP3_target = stocks_ScP3_target.rename(columns={'2100': '2100_sc'})

stocks_Sc_target_list = [stocks_ScP2_target, 
                         stocks_ScP3_target] # If scenarios are added, add here and in stocks_forecasts below                                                    

# Replace stocks for target year as defined in stocks_Sc_target_list and linearly interpolate from base to target year

for i, scenario_col in enumerate(['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']):
    parameter_value = input_para.loc[input_para['Parameter_no'] == 'C1', scenario_col].iloc[0]
    
    if parameter_value == 'P1': # Keep stocks_forecast_wide as is for scenario P1
        locals()[f'stocks_forecast_ScP{i+1}'] = stocks_forecast.copy()
    elif parameter_value in ['P2', 'P3']:
        stocks_Sc_target_list = globals()[f'stocks_ScP{int(parameter_value[-1])}_target']  # Get the corresponding dataframe
        merged_df = pd.merge(stocks_forecast, # Merge and replace target year column with scenaro target year column
                             stocks_Sc_target_list[['ISO3_CODE', 'Type', 'Material', 'Variable', '2100_sc']],
                             on=['ISO3_CODE', 'Type', 'Material', 'Variable'],
                             how='left')
        merged_df['2100'] = merged_df['2100_sc'] # Replace target year value with scenario value'
        merged_df.drop(columns=['2100_sc'], inplace=True)
        locals()[f'stocks_forecast_ScP{i+1}'] = merged_df
    else:
        continue
    
    cols_to_nan = [str(year) for year in range(2025, 2100)] # Convert column names to strings
    df = locals()[f'stocks_forecast_{scenario_col}']
    
    df.loc[:, cols_to_nan] = np.nan # Set columns base and target year to NaN
    df.loc[:, '2024':'2100'] = df.loc[:, '2024':'2100'].interpolate(method='linear', axis=1) # Linearly interpolate between base and target year
    
del stocks_forecast_dict, stocks_Sc_target_list, stocks_ScP2_target, stocks_ScP3_target, merged_df, i, parameter_value, scenario_col

stocks_forecast_dict = {name: df for name, df in globals().items() if name.startswith('stocks_forecast_ScP') and isinstance(df, pd.DataFrame)}

years_drop = [str(i) for i in range(2051, 2101)] # Drop all years after 2050 from dataframes 

for key, df in stocks_forecast_dict.items():
    stocks_forecast_dict[key] = df.drop(columns=years_drop)
    
for key, df in stocks_forecast_dict.items():
    globals()[key] = df    

#%%%%% Check 2: Car sharing

# Check for each dataframe columns in table in GLOMIS_parameters, sheet="data": 
    # if 'Car_sharing' = P1: do nothing, take ScP as before
    # if 'Car_sharing' = P5: filter parking and process seperately: forecast using number of vehicles; then derive flows
    
    # Filter parking_surface and parking_building, add number of vehicles
    # Half vehicle forecast by 2050 (linearly interpolate)
    # Calculate parking intensity: FU,Area,Stocks / n vehicles in 2024
    # Then forecast FU, Area, Stocks using intensity

#%%%%% Check 3: Fossil-fuel phase out

# Check for each dataframe columns in table in GLOMIS_parameters, sheet="data": 
    # if 'Fossil_phase_out' = P1: do nothing, take ScP as before
    # if 'Fossil_phase_out' = P6: filter fuel stations and process seperately: phase-out fuel stations, replace with charging (electic and fossil vkm-coupled); then derive flows

#%%%% Expansion flows

def transform_df(df):
    df_melted = df.melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Variable'], var_name='Year', value_name='Value')
    df_pivoted = df_melted.pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Year'], columns='Variable', values='Value').reset_index()
    df_pivoted.columns.name = None
    return df_pivoted

stocks_forecast_dict = {key: transform_df(df) for key, df in stocks_forecast_dict.items()} # Pivot Year/Variables

def calc_flows_exp(df_dict): 
    # Calculate expansion flows
    for key, df in df_dict.items():
        df = df.sort_values(by=['ISO3_CODE', 'Type', 'Material', 'Year'])
        df = df.reset_index(drop=True)
        
        # Calculate Flows_exp
        df['Flows_exp'] = df.groupby(['ISO3_CODE', 'Type', 'Material'])['Stocks'].diff()
        condition = df['Flows_exp'].isnull()
        next_year_values = df['Flows_exp'].shift(-1)
        df.loc[condition, 'Flows_exp'] = next_year_values[condition]

        # Calculate Flows_exp_low
        df['Flows_exp_low'] = df.groupby(['ISO3_CODE', 'Type', 'Material'])['Stocks_low'].diff()
        condition_low = df['Flows_exp_low'].isnull()
        next_year_values_low = df['Flows_exp_low'].shift(-1)
        df.loc[condition_low, 'Flows_exp_low'] = next_year_values_low[condition_low]

        # Calculate Flows_exp_high
        df['Flows_exp_high'] = df.groupby(['ISO3_CODE', 'Type', 'Material'])['Stocks_high'].diff()
        condition_high = df['Flows_exp_high'].isnull()
        next_year_values_high = df['Flows_exp_high'].shift(-1)
        df.loc[condition_high, 'Flows_exp_high'] = next_year_values_high[condition_high]
        
        df = df.reset_index(drop=True)
        df_dict[key] = df
    
    return df_dict

stocks_forecast_dict = calc_flows_exp(stocks_forecast_dict)
stocks_forecast_dict = {f"stocks_forecast_ScP{i+1}": df for i, (key, df) in enumerate(stocks_forecast_dict.items())}

for key, df in stocks_forecast_dict.items():
    globals()[key] = df
   
#%%%% Maintenance flows

# Lifetime specifics

# Asphalt wearing course (Source: Miatto et al. 2017)
wc_ratio = 0.2
wc_LT = 12 # Increase the frequency of maintenance required for motorways (more freight transport) and add maintenance for gravel roads (gravel has to be added in intervals)

# Road markings (Source: Burghardt & Pashkevich 2020)
rm_LT_plast = 2 # Initial cold plastic layer has LT of 2 years 
rm_LT_paint = 1 # Paint is added after 1 year to renew
rm_LT_glass = 1 # Glass beads are replaced after one year (0.4 kg/m2 applied afer one year with an original 0.35 kg/m2 of glass beads)

# Guardrails (Source: Guerrieri et al. 2015)
gr_repl = 0.0055 # Replacement factor: 0.55% (11% per LT of 20 years to be replaced)

# Calculation 

def calc_flows_maint(df, wc_ratio, wc_LT, input_LT): # Calculate maintenance flows
    stocks_forecast_asph = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph = stocks_forecast_asph[stocks_forecast_asph['Material'] == 'asphalt']
    stocks_forecast_asph = pd.merge(stocks_forecast_asph, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    stocks_forecast_asph['Flows_maint'] = (((stocks_forecast_asph['Stocks'] - stocks_forecast_asph['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph['LT'])) + (((stocks_forecast_asph['Stocks'] - stocks_forecast_asph['Flows_exp']) * (wc_ratio)) * (1 / wc_LT))
    stocks_forecast_asph['Flows_maint_low'] = (((stocks_forecast_asph['Stocks_low'] - stocks_forecast_asph['Flows_exp_low']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph['LT'])) + (((stocks_forecast_asph['Stocks_low'] - stocks_forecast_asph['Flows_exp_low']) * (wc_ratio)) * (1 / wc_LT))
    stocks_forecast_asph['Flows_maint_high'] = (((stocks_forecast_asph['Stocks_high'] - stocks_forecast_asph['Flows_exp_high']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph['LT'])) + (((stocks_forecast_asph['Stocks_high'] - stocks_forecast_asph['Flows_exp_high']) * (wc_ratio)) * (1 / wc_LT))
    stocks_forecast_asph = stocks_forecast_asph.drop(columns=['LT'])

    stocks_forecast_oth_mat = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_oth_mat = stocks_forecast_oth_mat[stocks_forecast_oth_mat['Material'] != 'asphalt']
    stocks_forecast_oth_mat = pd.merge(stocks_forecast_oth_mat, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    stocks_forecast_oth_mat['Flows_maint'] = (stocks_forecast_oth_mat['Stocks'] - stocks_forecast_oth_mat['Flows_exp']) * (1 / stocks_forecast_oth_mat['LT'])
    stocks_forecast_oth_mat['Flows_maint_low'] = (stocks_forecast_oth_mat['Stocks_low'] - stocks_forecast_oth_mat['Flows_exp_low']) * (1 / stocks_forecast_oth_mat['LT'])
    stocks_forecast_oth_mat['Flows_maint_high'] = (stocks_forecast_oth_mat['Stocks_high'] - stocks_forecast_oth_mat['Flows_exp_high']) * (1 / stocks_forecast_oth_mat['LT'])
    stocks_forecast_oth_mat = stocks_forecast_oth_mat.drop(columns=['LT']) 
    
    df_result = pd.concat([stocks_forecast_asph, stocks_forecast_oth_mat], ignore_index=True) 
    df_result['Flows_maint'] = df_result['Flows_maint'].fillna(0)
    df_result['Flows_maint_low'] = df_result['Flows_maint_low'].fillna(0)
    df_result['Flows_maint_high'] = df_result['Flows_maint_high'].fillna(0)
    df_result['Flows_total'] = df_result['Flows_exp'] + df_result['Flows_maint'] # Calculate total flows
    df_result['Flows_total_low'] = df_result['Flows_exp_low'] + df_result['Flows_maint_low'] # Calculate total flows
    df_result['Flows_total_high'] = df_result['Flows_exp_high'] + df_result['Flows_maint_high'] # Calculate total flows
    return df_result

for key in stocks_forecast_dict: 
    scenario_suffix = key.split('_')[-1] 
    scenario_column = f'{scenario_suffix}'

    if input_para.loc[input_para['Parameter_no'] == 'C4', scenario_column].values[0] == 'P1': 
        input_lt_to_use = input_LT # Iterate over the dictionary and apply the function with conditional input_LT or input_LT_ext
    else:
        input_lt_to_use = input_LT_ext

    stocks_forecast_dict[key] = calc_flows_maint(stocks_forecast_dict[key], wc_ratio, wc_LT, input_lt_to_use) 

for key in stocks_forecast_dict: 
    globals()[f"{key}"] = stocks_forecast_dict[key]

df_list = [stocks_forecast_dict[key] for key in stocks_forecast_dict] 

#%%% Dataframe aggregation

for key in stocks_forecast_dict:
    scenario_value = key.split('stocks_forecast_')[-1]
    stocks_forecast_dict[key]['Scenario'] = scenario_value

stocks_forecast_comb = pd.concat(stocks_forecast_dict.values(), ignore_index=True)
columns_order = ['Scenario'] + [col for col in stocks_forecast_comb.columns if col != 'Scenario']
stocks_forecast_comb = stocks_forecast_comb[columns_order]
stocks_forecast_comb = stocks_forecast_comb.sort_values(by=['Scenario', 'ISO3_CODE', 'Type', 'Material', 'Year'])
del columns_order

# filt = stocks_forecast_comb[stocks_forecast_comb['Type'] == 'road_primary_tunnel']

del cols_to_nan, key, input_LT, input_LT_ext, input_lt_to_use, years_drop, rm_LT_glass, rm_LT_paint, rm_LT_plast, gr_repl, scenario_column, scenario_suffix, scenario_value, wc_LT, wc_ratio

#%% Visualisation

#%%% Colors and orders

# Materials
col_mat = {
            'iron_steel':               '#882725',
            'aluminum':                 '#9E463F',
            'copper':                   '#C36E59',
            'other_metals':             '#BA826B',
    
            'concrete':                 '#717171', 
            'aggregates':               '#2B2B2B',
            'glass':                    '#B3B3B3',
            'asphalt':                  '#454545', 
    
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
            
            'other_guard_rails':        '#CF00A5',
            'other_road_signs':         '#FC00C9',
            'other_road_markings':      '#FF77E4'}

ord_typ = [
            'road_motorway', 
            'road_primary', 
            'road_secondary', 
            'road_tertiary', 
            'road_local',
            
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
            
            'other_guard_rails', 
            'other_road_signs', 
            'other_road_markings']
    
# Income levels
col_inc = {
            'HI':   '#4369AF',
            'UMI':  '#368D57',
            'LMI':  '#B6A922',
            'LI':   '#8A4642'}

ord_inc = ['HI', 'UMI', 'LMI', 'LI']

#%%% Material stocks

#%%%% Stocks (scenario comparison)

scenarios_comb = [df[df['Year'] != '2023'] for df in df_list]
scenarios_comb = pd.concat(scenarios_comb, ignore_index=True).groupby(['Scenario', 'Year'])['Stocks'].sum().reset_index().groupby('Scenario')

for name, group in scenarios_comb:
    plt.plot(group['Year'], group['Stocks'], label=name)

plt.title('Global mobility infrastructure')
plt.xlabel('Year')
plt.ylabel('Material stocks (kg)')
plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5))
plt.grid(True)

plt.xticks(group['Year'][::2], rotation='vertical')  # Show only every 2nd year on the x-axis
plt.show()
        
#%%%% Stocks by material

# def aggr_stocks_global_mat(df):
#     global_mat_stocks = df[df['Year'] != '2023']
#     global_mat_stocks = global_mat_stocks.groupby(['Year', 'Material'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Material', aggfunc='sum', fill_value=0)
#     global_mat_stocks = global_mat_stocks.reindex(columns=ord_mat)
#     return global_mat_stocks

# def plot_stocks_global_mat(global_mat_stocks, df_name):
#     years = global_mat_stocks.index
#     materials = global_mat_stocks.columns
#     by_material = global_mat_stocks.T.values

#     col_mat_list = [col_mat[material] for material in materials]

#     plt.figure(figsize=(12, 8))
#     plt.stackplot(years, by_material, labels=materials, colors=col_mat_list, alpha=0.8)

#     plt.title('Global mobility infrastructure')
#     plt.suptitle(df_name, fontsize=10, y=0.93)
#     plt.xlabel('Year')
#     plt.ylabel('Material stocks (kg)')
#     plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5))
#     plt.xticks(ticks=years[::2], labels=years[::2])
#     plt.grid(True)
#     plt.show()

# for i in range(1, 8):
#     stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
#     if stocks_forecast_p is not None:
#         global_mat_stocks_p = aggr_stocks_global_mat(stocks_forecast_p)
#         plot_stocks_global_mat(global_mat_stocks_p, f'stocks_forecast_ScP{i}')
        
# #%%%% Stocks by type

# def aggr_stocks_global_typ(df):
#     global_typ_stocks = df[df['Year'] != '2023']
#     global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type', aggfunc='sum', fill_value=0)
#     global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ)
#     return global_typ_stocks

# def plot_stocks_global_typ(global_typ_stocks, df_name):
#     years = global_typ_stocks.index
#     types = global_typ_stocks.columns
#     by_type = global_typ_stocks.T.values

#     col_typ_list = [col_typ[material] for material in types]

#     plt.figure(figsize=(12, 8))
#     plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

#     plt.title('Global mobility infrastructure')
#     plt.suptitle(df_name, fontsize=10, y=0.93)
#     plt.xlabel('Year')
#     plt.ylabel('Material stocks (kg)')
#     plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5))
#     plt.xticks(ticks=years[::2], labels=years[::2])
#     plt.grid(True)
#     plt.show()

# for i in range(1, 8):
#     stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
#     if stocks_forecast_p is not None:
#         global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
#         plot_stocks_global_typ(global_typ_stocks_p, f'stocks_forecast_ScP{i}')    

# #%%%% Stocks by income

# def aggr_stocks_global_inc(df):
#     global_inc_stocks = df[df['Year'] != '2023']
#     global_inc_stocks = pd.merge(global_inc_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
#     global_inc_stocks = global_inc_stocks[['Year', 'Stocks', 'region_code']]
#     global_inc_stocks = global_inc_stocks.groupby(['Year', 'region_code'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='region_code', aggfunc='sum', fill_value=0)
#     global_inc_stocks = global_inc_stocks.reindex(columns=ord_inc)
#     return global_inc_stocks

# def plot_stocks_global_inc(global_inc_stocks, df_name):
#     years = global_inc_stocks.index
#     income = global_inc_stocks.columns
#     by_income = global_inc_stocks.T.values

#     col_inc_list = [col_inc[region_code] for region_code in income]

#     plt.figure(figsize=(12, 8))
#     plt.stackplot(years, by_income, labels=income, colors=col_inc_list, alpha=0.8)

#     plt.title('Global mobility infrastructure')
#     plt.suptitle(df_name, fontsize=10, y=0.93)
#     plt.xlabel('Year')
#     plt.ylabel('Material stocks (kg)')
#     plt.legend(title='Income level', loc='center left', bbox_to_anchor=(1, 0.5))
#     plt.xticks(ticks=years[::2], labels=years[::2])
#     plt.grid(True)
#     plt.show()

# for i in range(1, 8):
#     stocks_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
#     if stocks_forecast_p is not None:
#         global_inc_stocks_p = aggr_stocks_global_inc(stocks_forecast_p)
#         plot_stocks_global_inc(global_inc_stocks_p, f'stocks_forecast_ScP{i}')        

# #%%% Material flows 

# #%%%% Flows (scenario comparison)

# df_list_sc = df_list.copy()

# for i, df in enumerate(df_list, start=1):
#     # Add a new column named "Scenario" with the dataframe name
#     df['Scenario'] = f'ScP{i}'
    
# scenarios_comb = pd.concat(df_list, ignore_index=True).groupby(['Scenario', 'Year'])['Flows_total'].sum().reset_index().groupby('Scenario')

# # Plot each group separately with a different color
# for name, group in scenarios_comb:
#     plt.plot(group['Year'], group['Flows_total'], label=name)  # 'name' will be used as the label (line color) for each scenario

# plt.title('Global mobility infrastructure')
# plt.xlabel('Year')
# plt.ylabel('Material flows (kg/a)')
# plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5))
# plt.grid(True) 
# plt.show()

# #%%%% Flows by material

# def aggr_flows_global_mat(df):
#     global_mat_flows = df[df['Year'] != '2023']
#     global_mat_flows = global_mat_flows.groupby(['Year', 'Material'])['Flows_total'].sum().reset_index().pivot_table(values='Flows_total', index='Year', columns='Material', aggfunc='sum', fill_value=0)
#     global_mat_flows = global_mat_flows.reindex(columns=ord_mat)
#     return global_mat_flows

# def plot_flows_global_mat(global_mat_flows, df_name):
#     years = global_mat_flows.index
#     materials = global_mat_flows.columns
#     by_material = global_mat_flows.T.values

#     col_mat_list = [col_mat[material] for material in materials]

#     plt.figure(figsize=(12, 8))
#     plt.stackplot(years, by_material, labels=materials, colors=col_mat_list, alpha=0.8)

#     plt.title('Global mobility infrastructure')
#     plt.suptitle(df_name, fontsize=10, y=0.93)
#     plt.xlabel('Year')
#     plt.ylabel('Material flows (kg/a)')
#     plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5))
#     plt.xticks(ticks=years[::2], labels=years[::2])
#     plt.grid(True)
#     plt.show()

# for i in range(1, 8):
#     flows_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
#     if flows_forecast_p is not None:
#         global_mat_flows_p = aggr_flows_global_mat(flows_forecast_p)
#         plot_flows_global_mat(global_mat_flows_p, f'stocks_forecast_ScP{i}')

# #%%%% Flows by type

# def aggr_flows_global_typ(df):
#     global_typ_flows = df[df['Year'] != '2023']
#     global_typ_flows = global_typ_flows.groupby(['Year', 'Type'])['Flows_total'].sum().reset_index().pivot_table(values='Flows_total', index='Year', columns='Type', aggfunc='sum', fill_value=0)
#     global_typ_flows = global_typ_flows.reindex(columns=ord_typ)
#     return global_typ_flows

# def plot_flows_global_typ(global_typ_flows, df_name):
#     years = global_typ_flows.index
#     types = global_typ_flows.columns
#     by_type = global_typ_flows.T.values

#     col_typ_list = [col_typ[material] for material in types]

#     plt.figure(figsize=(12, 8))
#     plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

#     plt.title('Global mobility infrastructure')
#     plt.suptitle(df_name, fontsize=10, y=0.93)
#     plt.xlabel('Year')
#     plt.ylabel('Material flows (kg/a)')
#     plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5))
#     plt.xticks(ticks=years[::2], labels=years[::2])
#     plt.grid(True)
#     plt.show()

# for i in range(1, 8):
#     flows_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
#     if flows_forecast_p is not None:
#         global_typ_flows_p = aggr_flows_global_typ(flows_forecast_p)
#         plot_flows_global_typ(global_typ_flows_p, f'stocks_forecast_ScP{i}')

# #%%%% Flows by income

# def aggr_flows_global_inc(df):
#     global_inc_flows = df[df['Year'] != '2023']
#     global_inc_flows = pd.merge(global_inc_flows, corresp_regions, on=['ISO3_CODE'], how='inner')
#     global_inc_flows = global_inc_flows[['Year', 'Flows_total', 'region_code']]
#     global_inc_flows = global_inc_flows.groupby(['Year', 'region_code'])['Flows_total'].sum().reset_index().pivot_table(values='Flows_total', index='Year', columns='region_code', aggfunc='sum', fill_value=0)
#     global_inc_flows = global_inc_flows.reindex(columns=ord_inc)
#     return global_inc_flows

# def plot_flows_global_inc(global_inc_flows, df_name):
#     years = global_inc_flows.index
#     income = global_inc_flows.columns
#     by_income = global_inc_flows.T.values

#     col_inc_list = [col_inc[region_code] for region_code in income]

#     plt.figure(figsize=(12, 8))
#     plt.stackplot(years, by_income, labels=income, colors=col_inc_list, alpha=0.8)

#     plt.title('Global mobility infrastructure')
#     plt.suptitle(df_name, fontsize=10, y=0.93)
#     plt.xlabel('Year')
#     plt.ylabel('Material flows (kg/a)')
#     plt.legend(title='Income level', loc='center left', bbox_to_anchor=(1, 0.5))
#     plt.xticks(ticks=years[::2], labels=years[::2])
#     plt.grid(True)
#     plt.show()

# for i in range(1, 8):
#     flows_forecast_p = globals().get(f'stocks_forecast_ScP{i}', None)
    
#     if flows_forecast_p is not None:
#         global_inc_flows_p = aggr_flows_global_inc(flows_forecast_p)
#         plot_flows_global_inc(global_inc_flows_p, f'stocks_forecast_ScP{i}')

# del group, i, name, global_mat_stocks_p, global_typ_stocks_p, global_inc_stocks_p, global_mat_flows_p, global_typ_flows_p, global_inc_flows_p