#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jun  4 09:16:27 2024
GLOBAL MOBILTIY INFRASTRUCTURE STOCKS (GLOMIS)
@author: andrebaumgart
"""

#%% Packages

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import seaborn as sns

#%% Input 

main_path = os.getcwd()

#%%% Inventory data 

input_OSM_areas_mean = pd.read_parquet(os.path.join(main_path, 'input/OSM_inputs/global_mobility_infrastructure_by_region.parquet'), engine='pyarrow') # OpenStreetMaps areas 
input_invent_runways = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='runways') # OurAirports inventory data 

#%%% OSM areas and stocks

materials_drop = ['paint'] # Filter out materials that are currently have an MI of 0 across all infrastructure types
material_columns = input_OSM_areas_mean.columns[input_OSM_areas_mean.columns.get_loc("iron_steel"):input_OSM_areas_mean.columns.get_loc("plastic")+1]

invent_OSM_stocks_raw = pd.melt(input_OSM_areas_mean,id_vars=['country', 'category', 'area'], value_vars=material_columns, var_name='Material', value_name='Stocks')
invent_OSM_stocks_raw = invent_OSM_stocks_raw.rename(columns={'country': 'ISO3_CODE', 'category': 'Type', 'area': 'Area'})
invent_OSM_stocks_raw = invent_OSM_stocks_raw.groupby(['ISO3_CODE', 'Type', 'Material'], as_index=False).agg({'Area': 'sum','Stocks': 'sum',})
invent_OSM_stocks_raw['Area_low'] =  invent_OSM_stocks_raw['Area']
invent_OSM_stocks_raw['Area_high'] = invent_OSM_stocks_raw['Area']   
invent_OSM_stocks_raw = invent_OSM_stocks_raw[~invent_OSM_stocks_raw['Material'].isin(materials_drop)]

#%%% Main model parameters 

# Scenario information
input_para = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_parameters.xlsx'), sheet_name='data').drop(columns=['Parameter_name']) # Material intensity factors: t/m2 
input_para = input_para[input_para['Parameter_no'] != 'Description']

scenario_list = [col for col in input_para.columns if col != 'Parameter_no'] # Generate number of scenarios

# Infrastructure widths 
input_widths = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs.xlsx'), sheet_name='Input_Width', dtype={'Value': 'float32'}) # Widths: m 
input_widths = input_widths.drop(columns=['Data_name'])
input_widths = pd.melt(input_widths, id_vars=['Region', 'ISO3_CODE', 'category_OSM', 'Type', 'Uncertainty'], var_name='Material', value_name='width')
input_widths = input_widths.pivot_table(index=['Region', 'ISO3_CODE', 'category_OSM', 'Type', 'Material'], columns='Uncertainty', values='width').reset_index()
input_widths = input_widths.rename(columns={'Region': 'Region_width'})
input_widths = input_widths.rename(columns={'mean': 'width'})
input_widths = input_widths.rename(columns={'low': 'width_low'})
input_widths = input_widths.rename(columns={'high': 'width_high'})
input_widths['width_low'] =  input_widths[['width_low', 'width']].apply(lambda row:  max(row['width_low'],  0.7 * row['width']), axis=1) # Lower limit to uncertainty: 50% of mean
input_widths['width_high'] = input_widths[['width_high', 'width']].apply(lambda row: min(row['width_high'], 1.3 * row['width']), axis=1) # Upper limit to uncertainty: 150% of mean
input_widths =            input_widths.assign(**{col: input_widths[col].astype('float32') for col in input_widths.select_dtypes(include=['float64']).columns})
input_widths = input_widths[~input_widths['Material'].isin(materials_drop)]

# Material intensity data (MI)
input_MI = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs.xlsx'), sheet_name='Input_MI', dtype={'Value': 'float32'}) # Material intensity factors: t/m2 
input_MI = input_MI.drop(columns=['Data_name'])
input_MI = pd.melt(input_MI, id_vars=['Region', 'ISO3_CODE', 'category_OSM', 'Type', 'Uncertainty'], var_name='Material', value_name='MI')
input_MI = input_MI.pivot_table(index=['Region', 'ISO3_CODE', 'category_OSM', 'Type', 'Material'], columns='Uncertainty', values='MI').reset_index()
input_MI = input_MI.rename(columns={'Region': 'Region_MI'})
input_MI = input_MI.rename(columns={'mean': 'MI'})
input_MI = input_MI.rename(columns={'low': 'MI_low'})
input_MI = input_MI.rename(columns={'high': 'MI_high'})
input_MI['MI_low'] =  input_MI[['MI_low', 'MI']].apply(lambda row:  max(row['MI_low'],  0.7 * row['MI']), axis=1) # Lower limit to uncertainty: 50% of mean
input_MI['MI_high'] = input_MI[['MI_high', 'MI']].apply(lambda row: min(row['MI_high'], 1.3 * row['MI']), axis=1) # Upper limit to uncertainty: 150% of mean
input_MI =            input_MI.assign(**{col: input_MI[col].astype('float32') for col in input_MI.select_dtypes(include=['float64']).columns})
input_MI = input_MI[~input_MI['Material'].isin(materials_drop)]

# Width-weighted MI factors
input_MI =  pd.merge(input_MI, input_widths[['ISO3_CODE', 'Type', 'width', 'width_low', 'width_high']], on=['ISO3_CODE', 'Type'], how='left')
input_MI['MI_low'] =   input_MI['MI_low']  / (input_MI['width'] / input_MI['width_low'])
input_MI['MI_high'] =  input_MI['MI_high'] / (input_MI['width'] / input_MI['width_high'])

# Lifetime data (LT)
input_LT = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs.xlsx'), sheet_name='Input_LT', dtype={'Value': 'float32'}) # Lifetime assumptions
input_LT = input_LT.drop(columns=['Data_name'])
input_LT = pd.melt(input_LT, id_vars=['Region', 'Type', 'Uncertainty'], var_name='Material', value_name='LT')
input_LT = input_LT.pivot_table(index=['Region', 'Type', 'Material'], columns='Uncertainty', values='LT').reset_index()
input_LT = input_LT.rename(columns={'Region': 'Region_LT'})
input_LT = input_LT.rename(columns={'mean': 'LT'})
input_LT = input_LT.rename(columns={'low': 'LT_low'})
input_LT = input_LT.rename(columns={'high': 'LT_high'})
input_LT = input_LT[~input_LT['Material'].isin(materials_drop)]

#%%% Additional data inputs 
   
# Correspondence tables 
corresp_types =   pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='types') # Correspondence table for types 
corresp_regions = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='regions') # Correspondence table for regions 
    
# Runway data 
input_runways_codes =   pd.read_csv(os.path.join(main_path, 'input/GLOMIS_runways/input/airport-codes.csv'), sep=';', usecols=['ident', 'iso_country']).rename(columns={'ident':'airport_ident'}).rename(columns={'iso_country':'ISO2'}).merge(corresp_regions[['ISO2', 'ISO3_CODE']], on=['ISO2'], how='inner').drop(columns=['ISO2'])
input_runways_surface = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='pavement_types')

# Population data
input_pop_imp = pd.read_excel(os.path.join(main_path, 'input/data_population_ssp.xlsx'), sheet_name='data') # SSP2 population forecast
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

input_pop = input_pop.rename(columns={'index': 'Year', 'Population': 'Pop'})
input_pop['Pop'] = input_pop['Pop'] * 1e6

# Mobility projections (vkm)
input_vkm_mess = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis (MESSAGEix-Transport #952).xlsx')) # MESSAGEix-Transport data
input_vkm_mess = input_vkm_mess[['region', 'variable', 'year', 'output_']]
input_vkm_mess = input_vkm_mess.rename(columns={'output_': 'Vkm'})
input_vkm_mess = input_vkm_mess.rename(columns={'year': 'Year'})
input_vkm_mess = input_vkm_mess[input_vkm_mess['region'] != 'R12_GLB']

input_vkm_mess_proxy = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis (MESSAGEix-Transport #952).xlsx'), sheet_name='Proxy') # Forecasting proxies (infrastructure-specific OECD-ITF indicator combinations)

# Electric mobility (e-vkm)
input_vkm_e = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis.xlsx')) # MESSAGEix-Transport electric vkm data
input_vkm_e = input_vkm_e[input_vkm_e['year'] == 2025] 
input_vkm_e = input_vkm_e[['region', 'variable', 'year', 'output_']]
input_vkm_e = input_vkm_e.rename(columns={'output_': 'Vkm'})
input_vkm_e = input_vkm_e[input_vkm_e['region'] != 'R12_GLB']
input_vkm_e = input_vkm_e[input_vkm_e['variable'].isin(['Energy Service|Transportation|LDV', 
                                                        'Energy Service|Transportation|LDV|Transport Vehicle Elc_100', # Electric vehicles
                                                        'Energy Service|Transportation|LDV|Transport Vehicle Phev_Ptrp'])] # Hybrid (plug-in) vehicles
input_vkm_e = input_vkm_e.pivot(index='region', columns='variable', values='Vkm').reset_index()
input_vkm_e['e-share'] = ((input_vkm_e['Energy Service|Transportation|LDV|Transport Vehicle Elc_100'] + input_vkm_e['Energy Service|Transportation|LDV|Transport Vehicle Phev_Ptrp']) / input_vkm_e['Energy Service|Transportation|LDV'])
input_vkm_e = input_vkm_e[['region', 'e-share']]

#%% Model
#%%% Baseline stocks
#%%%% OA runways

invent_runways_trans = pd.merge(input_invent_runways, input_runways_codes, on=['airport_ident'], how='inner')
invent_runways_trans = pd.merge(invent_runways_trans, input_runways_surface, on=['surface'], how='inner')
invent_runways_trans['surface_type'] = invent_runways_trans['surface_type'].replace({'Asphalt':'runways_asphalt', 'Concrete':'runways_concrete', 'Unpaved':'runways_unpaved'})
invent_runways_trans =                 invent_runways_trans.rename(columns={'surface_type': 'Type'})

invent_runways_trans['Length'] = invent_runways_trans['length_ft'] * 0.3048 # Convert feet to meters
invent_runways_trans['Width'] =  invent_runways_trans['width_ft']  * 0.3048 # Convert feet to meters 
invent_runways_trans =           invent_runways_trans[['ISO3_CODE', 'Type', 'Length', 'Width']]
invent_runways_trans['Area'] =   invent_runways_trans['Length'] * invent_runways_trans['Width'] # Calculate area per airport
invent_runways_trans =           invent_runways_trans.groupby(['ISO3_CODE', 'Type']).sum().reset_index()

input_MI_runways = input_MI[['Region_MI', 'Type', 'Material', 'MI', 'MI_low', 'MI_high']]

invent_runways_trans =  pd.merge(invent_runways_trans, corresp_regions[['ISO3_CODE', 'Region_MI']], on=['ISO3_CODE'], how='inner')
invent_runways_stocks = pd.merge(invent_runways_trans, input_MI_runways, on=['Region_MI', 'Type'], how='inner')
invent_runways_stocks['MI_low'] =  invent_runways_stocks['MI'] # No uncertainty for runway MIs
invent_runways_stocks['MI_high'] = invent_runways_stocks['MI'] # No uncertainty for runway MIs
invent_runways_stocks['Stocks'] =      invent_runways_stocks['Area'] * invent_runways_stocks['MI']      # Calculate material stocks; stocks unit = metric tons
invent_runways_stocks['Stocks_low'] =  invent_runways_stocks['Area'] * invent_runways_stocks['MI_low']  # Low-estimate stocks
invent_runways_stocks['Stocks_high'] = invent_runways_stocks['Area'] * invent_runways_stocks['MI_high'] # High-estimate stocks
invent_runways_stocks =                invent_runways_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Length', 'Width', 'Region_MI'])
invent_runways_stocks['Area_low'] =    invent_runways_stocks['Area'] # Dummy column
invent_runways_stocks['Area_high'] =   invent_runways_stocks['Area'] # Dummy column

invent_runways_stocks = invent_runways_stocks[invent_runways_stocks['ISO3_CODE'].isin(invent_OSM_stocks_raw['ISO3_CODE'])] # Remove countries not found in OSM data
invent_runways_stocks = invent_runways_stocks.groupby(['ISO3_CODE', 'Type', 'Material']).sum().reset_index()

#%%%% Total stocks

input_MI_OSM = input_MI[['ISO3_CODE', 'category_OSM', 'Material', 'MI', 'MI_low', 'MI_high']]
input_MI_OSM = input_MI_OSM.rename(columns={'category_OSM': 'Type'})
invent_OSM_stocks_MI = pd.merge(invent_OSM_stocks_raw, input_MI_OSM, on=['ISO3_CODE', 'Type', 'Material'], how='left')
global_MI_stocks = input_MI_OSM[input_MI_OSM['ISO3_CODE'] == 'Global']
invent_OSM_stocks_MI = pd.merge(invent_OSM_stocks_MI, global_MI_stocks[['Type', 'Material', 'MI', 'MI_low', 'MI_high']], on=['Type', 'Material'], how='left', suffixes=('', '_global'))

invent_OSM_stocks_MI['MI'] =      invent_OSM_stocks_MI['MI'].fillna(invent_OSM_stocks_MI['MI_global'])
invent_OSM_stocks_MI['MI_low'] =  invent_OSM_stocks_MI['MI_low'].fillna(invent_OSM_stocks_MI['MI_low_global'])
invent_OSM_stocks_MI['MI_high'] = invent_OSM_stocks_MI['MI_high'].fillna(invent_OSM_stocks_MI['MI_high_global'])

invent_OSM_stocks_MI['Stocks_low'] = invent_OSM_stocks_MI['Area_low'] * invent_OSM_stocks_MI['MI_low']
invent_OSM_stocks_MI['Stocks_high'] = invent_OSM_stocks_MI['Area_high'] * invent_OSM_stocks_MI['MI_high']

invent_OSM_stocks_MI = invent_OSM_stocks_MI.drop(columns=['MI', 'MI_low', 'MI_high', 'MI_global', 'MI_low_global', 'MI_high_global'])

stocks_base = pd.concat([invent_OSM_stocks_MI, invent_runways_stocks], ignore_index=True) # Merge all infrastructure types for total baseline stock estimate
stocks_base = stocks_base.assign(**{col: stocks_base[col].astype('float32') for col in stocks_base.select_dtypes(include=['float64']).columns})

stocks_base = stocks_base.merge(corresp_types[['Type', 'Type_new', 'Type_main']], on='Type', how='left')
stocks_base = stocks_base.drop(columns=['Type']).rename(columns={'Type_new': 'Type'})

print(stocks_base.dtypes)
print(f"Total stocks in roads (2024): {stocks_base[stocks_base['Type_main'] == 'Roads']['Stocks'].sum() / 10**9:.0f} [{stocks_base[stocks_base['Type_main'] == 'Roads']['Stocks_low'].sum() / 10**9:.0f}-{stocks_base[stocks_base['Type_main'] == 'Roads']['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in railway (2024): {stocks_base[stocks_base['Type_main'] == 'Rail']['Stocks'].sum() / 10**9:.0f} [{stocks_base[stocks_base['Type_main'] == 'Rail']['Stocks_low'].sum() / 10**9:.0f}-{stocks_base[stocks_base['Type_main'] == 'Rail']['Stocks_high'].sum() / 10**9:.0f}] Gt")

stocks_base = stocks_base.drop(columns = ['Type_main'])
stocks_base = stocks_base.groupby(['ISO3_CODE', 'Material', 'Type'])[['Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']].sum().reset_index()

stocks_base.to_excel('output/data/stocks_baseline.xlsx', index=False)

#%%% Stock scenarios
#%%%% Reference scenario
# Background reference scenario (stock-driven)

input_vkm_mess = input_vkm_mess[(input_vkm_mess['Year'] >= 2020) & (input_vkm_mess['Year'] <= 2060)]

years = range(2020, 2061) # Expand data to all years
all_combinations = pd.MultiIndex.from_product([input_vkm_mess['region'].unique(), input_vkm_mess['variable'].unique(), years], names=['region', 'variable', 'Year'])
expanded_df = pd.DataFrame(index=all_combinations).reset_index()

input_vkm_mess = pd.merge(expanded_df, input_vkm_mess, how='left', on=['region', 'variable', 'Year'])
input_vkm_mess['Vkm'] = input_vkm_mess['Vkm'].interpolate() # Linear interpolation of missing years
input_vkm_mess = input_vkm_mess.sort_values(by=['region', 'variable', 'Year']).reset_index(drop=True)

# Complement stocks data with MESSAGEix-Transport vkm data 

def parse_criteria(row): # Define indicator combinations per infrastructure type

    criteria = {}
    
    for col in ['variable']:
        criteria[col] = [x.strip().replace('"', '') for x in row[col].split(';')] 
        
    return criteria

def filter_input_vkm(input_vkm_mess, criteria): # Filter data based on definitions above 

    mask = pd.Series([True] * len(input_vkm_mess))
    
    for col, values in criteria.items():
        mask &= input_vkm_mess[col].isin(values)
        
    return input_vkm_mess[mask]

aggregated_values = {} # Derive forecast data proxies by aggregating filtered data per region and criteria

for _, row in input_vkm_mess_proxy.iterrows():
    
    type_ = row['Type']
    criteria = parse_criteria(row)
    filtered_vkm_mess = filter_input_vkm(input_vkm_mess, criteria)
    aggregated = input_vkm_mess.groupby(['Year', 'region'])['Vkm'].sum().reset_index()
    aggregated['Type'] = type_
    aggregated_values[type_] = aggregated

input_vkm_mess_type = pd.DataFrame(columns=['Type', 'Year', 'region', 'Vkm']) 

for type_, aggregated in aggregated_values.items(): # Populate stocks dataframe with forecast proxies 
    input_vkm_mess_type = pd.concat([input_vkm_mess_type, aggregated], ignore_index=True)

stocks_base = pd.merge(stocks_base, corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')
stocks_base = stocks_base.rename(columns={'SSP_R12': 'region'})

stocks_base_vkm_mess = stocks_base.merge(input_vkm_mess_type, on=['Type', 'region'], how='left') 

# Project stocks (coupled with vkm)

data_2024 = stocks_base_vkm_mess[stocks_base_vkm_mess['Year'] == 2024] # Extract data for the year 2024
ratios_list = []
grouped_2024 = data_2024.groupby(['ISO3_CODE', 'Type', 'Material'])

for name, group in grouped_2024: # Calculate ratios for each combination of ISO3_CODE, Type, Material

    iso3_code, type_, material = name
    vkm_2024 = group['Vkm'].values[0] # Vkm for 2024
    ratios_list.append({
        'ISO3_CODE':         iso3_code,
        'Type':              type_,
        'Material':          material,
        'Area_ratio':        group['Area'].values[0]        / vkm_2024,
        'Area_low_ratio':    group['Area_low'].values[0]    / vkm_2024,
        'Area_high_ratio':   group['Area_high'].values[0]   / vkm_2024,
        'Stocks_ratio':      group['Stocks'].values[0]      / vkm_2024,
        'Stocks_low_ratio':  group['Stocks_low'].values[0]  / vkm_2024,
        'Stocks_high_ratio': group['Stocks_high'].values[0] / vkm_2024})
del grouped_2024

ratios = pd.DataFrame(ratios_list)
stocks_base_vkm_mess = pd.merge(stocks_base_vkm_mess, ratios, on=['ISO3_CODE', 'Type', 'Material'], how='left')

# Manipulate rows where there is infrastructure data but no corresponding vkm: this avoids dividing by zero creating infs/nans

ratio_columns = [col for col in stocks_base_vkm_mess.columns if col.endswith('_ratio')]

for ratio_col in ratio_columns:
    inf_condition = stocks_base_vkm_mess[ratio_col] == np.inf

    if 'Area' in ratio_col:
        stocks_base_vkm_mess.loc[inf_condition, ratio_col] = stocks_base_vkm_mess.loc[inf_condition, ratio_col.replace('_ratio', '')]
        
    elif 'Stocks' in ratio_col:
        stocks_base_vkm_mess.loc[inf_condition, ratio_col] = stocks_base_vkm_mess.loc[inf_condition, ratio_col.replace('_ratio', '')]
    
    stocks_base_vkm_mess.loc[inf_condition, 'Vkm'] = 1
    
stocks_base_vkm_mess = stocks_base_vkm_mess.fillna(0) # Fill all nans with 0 (nans are created because of MI = 0)

stocks_base_vkm_mess_copy = stocks_base_vkm_mess.copy()

stocks_base_vkm_mess['Area'] =        stocks_base_vkm_mess['Vkm'] * stocks_base_vkm_mess['Area_ratio']
stocks_base_vkm_mess['Area_low'] =    stocks_base_vkm_mess['Vkm'] * stocks_base_vkm_mess['Area_low_ratio']
stocks_base_vkm_mess['Area_high'] =   stocks_base_vkm_mess['Vkm'] * stocks_base_vkm_mess['Area_high_ratio']
stocks_base_vkm_mess['Stocks'] =      stocks_base_vkm_mess['Vkm'] * stocks_base_vkm_mess['Stocks_ratio']
stocks_base_vkm_mess['Stocks_low'] =  stocks_base_vkm_mess['Vkm'] * stocks_base_vkm_mess['Stocks_low_ratio']
stocks_base_vkm_mess['Stocks_high'] = stocks_base_vkm_mess['Vkm'] * stocks_base_vkm_mess['Stocks_high_ratio']

stocks_base_vkm_mess.drop(columns=['Area_ratio', 'Area_low_ratio', 'Area_high_ratio', 'Stocks_ratio', 'Stocks_low_ratio', 'Stocks_high_ratio'], inplace=True)

stocks_base_vkm_mess = stocks_base_vkm_mess[stocks_base_vkm_mess['Year'] != 0]

stocks_base_vkm_mess_mean = stocks_base_vkm_mess[['ISO3_CODE', 'Type', 'Material', 'Year', 'Area', 'Stocks', 'Vkm']].assign(Sensit='mean').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_mess_low =  stocks_base_vkm_mess[['ISO3_CODE', 'Type', 'Material', 'Year', 'Area_low', 'Stocks_low', 'Vkm']].rename(columns=lambda x: x.replace('_low', '')).assign(Sensit='low').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_mess_high = stocks_base_vkm_mess[['ISO3_CODE', 'Type', 'Material', 'Year', 'Area_high', 'Stocks_high', 'Vkm']].rename(columns=lambda x: x.replace('_high', '')).assign(Sensit='high').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')

stocks_forecast = pd.concat([stocks_base_vkm_mess_mean, stocks_base_vkm_mess_low, stocks_base_vkm_mess_high], axis=0).reset_index()
stocks_forecast.rename(columns={col: str(col) for col in range(2020, 2061)}, inplace=True)
    
years = [str(year) for year in range(2020, 2061)]

def enforce_non_decreasing(row): # Enforce non-decreasing values for each row (if value is decreasing, overweite with preceding year's value)

    for i in range(1, len(years)):
        
        current_year = years[i]
        previous_year = years[i - 1]
        
        if row[current_year] < row[previous_year]:
            row[current_year] = row[previous_year]
            
    return row

stocks_forecast[years] = stocks_forecast[years].apply(enforce_non_decreasing, axis=1)

stocks_forecast = stocks_forecast[stocks_forecast['Variable'] != 'Vkm']

num_scenarios = len(scenario_list)
stocks_forecast_dict = {f'stocks_forecast_ScP{i}': stocks_forecast.copy() for i in range(1, num_scenarios + 1)}

for name, df in stocks_forecast_dict.items():
    globals()[name] = df

# Calculate reference vkm for road, rail, air for OECD-ITF regions
    
vkm_ref = input_vkm_mess[input_vkm_mess['Year'] >= 2020] 

vehicle_type_map = {
    'Energy Service|Transportation|LDV':                      'road',  # Road-based infrastructure
    'Energy Service|Transportation|Truck':                    'road',  # Road-based infrastructure
    'Energy Service|Transportation|Transport Vehicle 2W':     'road',  # Road-based infrastructure
    'Energy Service|Transportation|Transport Vehicle Bus':    'road',  # Road-based infrastructure
    'Energy Service|Transportation|Transport Vehicle Rail':   'rail',  # Rail-based infrastructure
    'Energy Service|Transportation|F Rail':                   'rail',  # Rail-based infrastructure
    'Energy Service|Transportation|Transport Vehicle Air':    'other'} # Air traffic

vkm_ref['Type_main'] = vkm_ref['variable'].map(vehicle_type_map)
vkm_ref = vkm_ref.dropna(subset=['Type_main'])
vkm_ref = vkm_ref.groupby(['region', 'Type_main', 'Year'])['Vkm'].sum().reset_index()
vkm_ref = vkm_ref.pivot_table(index=['region', 'Type_main'], columns='Year', values='Vkm', fill_value=0).reset_index()
vkm_ref.rename(columns={year: str(year) for year in range(2020, 2061)}, inplace=True)
vkm_ref = vkm_ref.assign(**{col: vkm_ref[col].astype('float32') for col in vkm_ref.select_dtypes(include=['float64']).columns})

#%%%% Prospective scenarios
#%%%%% Target-based scenarios
#%%%%%% Decent stock convergence
# Global convergence to decent stock levels (stock-driven)

stocks_DSC_cap = stocks_base_vkm_mess.copy() # Calculate and export per capita mean stocks
stocks_DSC_cap = stocks_DSC_cap.loc[:, ['ISO3_CODE', 'Year', 'Type', 'Material', 'Stocks']]
stocks_DSC_cap = stocks_DSC_cap.groupby(['Year', 'ISO3_CODE'])['Stocks'].sum().reset_index()
stocks_DSC_cap = stocks_DSC_cap[stocks_DSC_cap['Year'].isin([2020, 2060])]
stocks_DSC_cap = stocks_DSC_cap.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
stocks_DSC_cap['Stocks_cap'] = stocks_DSC_cap['Stocks'] / stocks_DSC_cap['Pop']
    
stocks_DSC_cap.to_excel('output/data/stocks_DSC_cap.xlsx', index=False)

stocks_DSC_calc = stocks_base_vkm_mess.copy()
stocks_DSC_calc = stocks_DSC_calc.loc[:, ['ISO3_CODE', 'Year', 'Type', 'Material', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']]
stocks_DSC_calc = stocks_DSC_calc.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
stocks_DSC_calc = stocks_DSC_calc.assign(**{col: stocks_DSC_calc[col].astype('float32') for col in stocks_DSC_calc.select_dtypes(include=['float64']).columns})

columns = ['Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']

for column in columns:
    stocks_DSC_calc[f'{column}_cap'] = stocks_DSC_calc[column] / stocks_DSC_calc['Pop']

stocks_DSC_calc_total = stocks_DSC_calc.groupby(['ISO3_CODE', 'Year', 'Pop']).agg(
    Area_cap_total =        ('Area_cap',        'sum'),
    Area_low_cap_total =    ('Area_low_cap',    'sum'),
    Area_high_cap_total =   ('Area_high_cap',   'sum'),
    Stocks_cap_total =      ('Stocks_cap',      'sum'),
    Stocks_low_cap_total =  ('Stocks_low_cap',  'sum'),
    Stocks_high_cap_total = ('Stocks_high_cap', 'sum')).reset_index()

stocks_DSC_calc_total[['Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Pop']] /= input_MI['Material'].nunique()

stocks_DSC_calc_total = stocks_DSC_calc_total[stocks_DSC_calc_total['Year'] == 2060]

stocks_DSC_calc_shares = stocks_DSC_calc.copy()
stocks_DSC_calc_shares = stocks_DSC_calc_shares[stocks_DSC_calc_shares['Year'] == 2060]
stocks_DSC_calc_shares[['Area_cap', 'Area_low_cap', 'Area_high_cap', 'Pop']] /= input_MI['Material'].nunique()

stocks_DSC_calc_shares_t = stocks_DSC_calc_shares.groupby('ISO3_CODE')[['Area_cap', 'Area_low_cap', 'Area_high_cap', 'Stocks_cap', 'Stocks_low_cap', 'Stocks_high_cap']].sum().reset_index()
stocks_DSC_calc_shares_t = stocks_DSC_calc_shares_t.rename(columns={
    'Area_cap':        'Area_cap_total',
    'Area_low_cap':    'Area_low_cap_total',
    'Area_high_cap':   'Area_high_cap_total',
    'Stocks_cap':      'Stocks_cap_total',
    'Stocks_low_cap':  'Stocks_low_cap_total',
    'Stocks_high_cap': 'Stocks_high_cap_total'})

stocks_DSC_calc_shares = pd.merge(stocks_DSC_calc_shares, stocks_DSC_calc_shares_t, on=['ISO3_CODE'], how='inner')

stocks_DSC_calc_shares['Area_cap_share'] =        stocks_DSC_calc_shares['Area_cap']        / stocks_DSC_calc_shares['Area_cap_total']
stocks_DSC_calc_shares['Area_low_cap_share'] =    stocks_DSC_calc_shares['Area_low_cap']    / stocks_DSC_calc_shares['Area_low_cap_total']
stocks_DSC_calc_shares['Area_high_cap_share'] =   stocks_DSC_calc_shares['Area_high_cap']   / stocks_DSC_calc_shares['Area_high_cap_total']
stocks_DSC_calc_shares['Stocks_cap_share'] =      stocks_DSC_calc_shares['Stocks_cap']      / stocks_DSC_calc_shares['Stocks_cap_total']
stocks_DSC_calc_shares['Stocks_low_cap_share'] =  stocks_DSC_calc_shares['Stocks_low_cap']  / stocks_DSC_calc_shares['Stocks_low_cap_total']
stocks_DSC_calc_shares['Stocks_high_cap_share'] = stocks_DSC_calc_shares['Stocks_high_cap'] / stocks_DSC_calc_shares['Stocks_high_cap_total']

stocks_DSC_calc_shares = stocks_DSC_calc_shares.loc[:, ['ISO3_CODE', 'Year', 'Pop', 'Type', 'Material', 'Area_cap_share', 'Area_low_cap_share', 'Area_high_cap_share', 'Stocks_cap_share', 'Stocks_low_cap_share', 'Stocks_high_cap_share']]
stocks_DSC_calc_shares = stocks_DSC_calc_shares

stocks_DSC_calc_ty = stocks_DSC_calc_total.copy()

DSC_stocks_threshold = 92 # Set decent stock level threshold (conservative estimate taken from Virág et al. 2022; doi: 10.1016/j.ecolecon.2022.107511)

stocks_DSC_calc_ty.loc[stocks_DSC_calc_ty['Stocks_cap_total'] <= DSC_stocks_threshold, 'Stocks_cap_total'] = DSC_stocks_threshold # Setting Stocks_cap to threshold for countries that are below threshold in reference 2060 

columns_to_scale = ['Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Stocks_cap_total', 'Stocks_low_cap_total', 'Stocks_high_cap_total'] 

for col in columns_to_scale:
    stocks_DSC_calc_ty[col] = (stocks_DSC_calc_total[col] / stocks_DSC_calc_total['Stocks_cap_total']) * stocks_DSC_calc_ty['Stocks_cap_total'] # Scale Stocks_cap_total 

stocks_DSC_calc_ty_disaggr = pd.merge(stocks_DSC_calc_shares, stocks_DSC_calc_ty, on=['ISO3_CODE', 'Year', 'Pop'], how='left')
stocks_DSC_calc_ty_disaggr['Area_cap'] =        stocks_DSC_calc_ty_disaggr['Area_cap_total']        * stocks_DSC_calc_ty_disaggr['Area_cap_share']
stocks_DSC_calc_ty_disaggr['Area_low_cap'] =    stocks_DSC_calc_ty_disaggr['Area_low_cap_total']    * stocks_DSC_calc_ty_disaggr['Area_low_cap_share']
stocks_DSC_calc_ty_disaggr['Area_high_cap'] =   stocks_DSC_calc_ty_disaggr['Area_high_cap_total']   * stocks_DSC_calc_ty_disaggr['Area_high_cap_share']
stocks_DSC_calc_ty_disaggr['Stocks_cap'] =      stocks_DSC_calc_ty_disaggr['Stocks_cap_total']      * stocks_DSC_calc_ty_disaggr['Stocks_cap_share']
stocks_DSC_calc_ty_disaggr['Stocks_low_cap'] =  stocks_DSC_calc_ty_disaggr['Stocks_low_cap_total']  * stocks_DSC_calc_ty_disaggr['Stocks_low_cap_share']
stocks_DSC_calc_ty_disaggr['Stocks_high_cap'] = stocks_DSC_calc_ty_disaggr['Stocks_high_cap_total'] * stocks_DSC_calc_ty_disaggr['Stocks_high_cap_share']
stocks_DSC_calc_ty_disaggr = stocks_DSC_calc_ty_disaggr.loc[:, ['ISO3_CODE', 'Year', 'Pop', 'Type', 'Material', 'Area_cap', 'Area_low_cap', 'Area_high_cap', 'Stocks_cap', 'Stocks_low_cap', 'Stocks_high_cap']]

input_pop_2060 = input_pop[input_pop['Year'] == 2060]
input_pop_2060 = input_pop_2060.rename(columns={'Pop': 'Pop_2060'})

stocks_DSC_disaggr_pop =             pd.merge(stocks_DSC_calc_ty_disaggr, input_pop_2060, on=['ISO3_CODE'], how='left')
stocks_DSC_disaggr_pop['Pop'] =      stocks_DSC_disaggr_pop['Pop_2060']
stocks_DSC_disaggr_pop =             stocks_DSC_disaggr_pop.drop(['Year_x', 'Year_y', 'Pop_2060'], axis=1)
stocks_DSC_disaggr_pop =             pd.melt(stocks_DSC_disaggr_pop, id_vars=['ISO3_CODE', 'Type', 'Material', 'Pop'], value_vars=['Area_cap', 'Area_low_cap', 'Area_high_cap', 'Stocks_cap', 'Stocks_low_cap', 'Stocks_high_cap'], var_name='Variable', value_name='2060_sc')
stocks_DSC_disaggr_pop['2060_sc'] =  stocks_DSC_disaggr_pop['2060_sc'] * stocks_DSC_disaggr_pop['Pop']
stocks_DSC_disaggr_pop =             stocks_DSC_disaggr_pop.drop(['Pop'], axis=1)
stocks_DSC_disaggr_pop['Variable'] = stocks_DSC_disaggr_pop['Variable'].str.replace('_cap', '')

stocks_DSC_disaggr_mean = stocks_DSC_disaggr_pop[~stocks_DSC_disaggr_pop['Variable'].str.contains('_low|_high', case=False, na=False)]
stocks_DSC_disaggr_mean['Sensit'] = 'mean'

stocks_DSC_disaggr_low = stocks_DSC_disaggr_pop[stocks_DSC_disaggr_pop['Variable'].str.contains('_low', case=False, na=False)]
stocks_DSC_disaggr_low['Sensit'] = 'low'

stocks_DSC_disaggr_high = stocks_DSC_disaggr_pop[stocks_DSC_disaggr_pop['Variable'].str.contains('_high', case=False, na=False)]
stocks_DSC_disaggr_high['Sensit'] = 'high'

stocks_ScP2_target = pd.concat([stocks_DSC_disaggr_mean, stocks_DSC_disaggr_low, stocks_DSC_disaggr_high], axis=0)

stocks_ScP2_target['Variable'] = stocks_ScP2_target['Variable'].str.replace('_low', '', regex=False)
stocks_ScP2_target['Variable'] = stocks_ScP2_target['Variable'].str.replace('_high', '', regex=False)

merged = pd.merge(stocks_ScP2_target, stocks_forecast[['ISO3_CODE', 'Type', 'Material', 'Variable', 'Sensit'] + ['2060']], on=['ISO3_CODE', 'Type', 'Material', 'Variable', 'Sensit'], how='left') 
merged['2060_sc'] = merged['2060_sc'].fillna(merged['2060']) # Fill NaN values in '2060_sc' (countries with no population data) with corresponding '2060' values, effectively keeping these regions unchanged from baseline scenario
stocks_ScP2_target = merged.drop(columns=['2060'])

stocks_ScP2_target = stocks_ScP2_target.assign(**{col: stocks_ScP2_target[col].astype('float32') for col in stocks_ScP2_target.select_dtypes(include=['float64']).columns})

#%%%%%% Rail-based modal shift
# Global shift of infrastructure towards a rail-dominated modal split (vkm-driven)

# Modify vkm: Change shares of rail-based to certain percentage, simultaneously reduce road share by that percentage

vkm_sc_shift_2060 = vkm_ref.copy()
vkm_sc_shift_2060.rename(columns={'2060': '2060_vkm'}, inplace=True)
vkm_sc_shift_2060 = vkm_sc_shift_2060[['region', 'Type_main', '2060_vkm']]

total_vkm = vkm_sc_shift_2060.groupby('region')['2060_vkm'].sum().reset_index() # Calculate total vkm for each region
total_vkm['Type_main'] = 'total'
total_vkm.columns = ['region', '2060_vkm', 'Type_main']
vkm_sc_shift_2060 = pd.concat([vkm_sc_shift_2060, total_vkm], ignore_index=True)

# Calculate target rail share in total vkm as average of top regions

filtered_df = vkm_sc_shift_2060[vkm_sc_shift_2060['Type_main'].isin(['road', 'rail', 'other'])]
filtered_df['Vkm_share'] = (filtered_df['2060_vkm'] / filtered_df.groupby('region')['2060_vkm'].transform('sum')) 
average_rail_share_top = filtered_df[filtered_df['Type_main'] == 'rail'].nlargest(12, 'Vkm_share')['Vkm_share'].mean() # Average rail vkm share of all regions

# Calculate percentage shares per type and regions and modify rail share of those regions lower than average

vkm_sc_shift_2060['total_vkm'] = vkm_sc_shift_2060.groupby('region')['2060_vkm'].transform('sum') 
vkm_sc_shift_2060['total_vkm'] = vkm_sc_shift_2060['total_vkm'] / 2
vkm_sc_shift_2060['2060_vkm_perc'] = (vkm_sc_shift_2060['2060_vkm'] / vkm_sc_shift_2060['total_vkm']) 
vkm_sc_shift_2060 = vkm_sc_shift_2060[vkm_sc_shift_2060['Type_main'] != 'total']

vkm_sc_shift_2060['modified_vkm_perc'] = vkm_sc_shift_2060['2060_vkm_perc']
vkm_sc_shift_2060['modified_vkm_perc'] = vkm_sc_shift_2060.apply(
    lambda row: average_rail_share_top if (row['Type_main'] == 'rail' and row['modified_vkm_perc'] < average_rail_share_top) 
    else row['modified_vkm_perc'], axis=1)

vkm_sc_shift_2060['2060_vkm_perc'] = vkm_sc_shift_2060['modified_vkm_perc']

# Recalculate road share (1 - sum(rail, other), thereby keeping other unchanged)

sum_shares = vkm_sc_shift_2060.groupby(['region', 'Type_main'])['2060_vkm_perc'].sum().unstack(fill_value=0)

def recalculate_road_share(row):
    
    if row['Type_main'] == 'road':
        
        iso_code = row['region']
        rail_share = sum_shares.loc[iso_code, 'rail'] if 'rail' in sum_shares.columns else 0
        other_share = sum_shares.loc[iso_code, 'other'] if 'other' in sum_shares.columns else 0
        
        return 1 - (rail_share + other_share)
    
    return row['2060_vkm_perc']

vkm_sc_shift_2060['2060_vkm_perc'] = vkm_sc_shift_2060.apply(recalculate_road_share, axis=1)
vkm_sc_shift_2060['Vkm'] = vkm_sc_shift_2060['2060_vkm_perc'] * vkm_sc_shift_2060['total_vkm']
vkm_sc_shift_2060 = vkm_sc_shift_2060.drop(columns=['2060_vkm', 'total_vkm', '2060_vkm_perc', 'modified_vkm_perc'])
vkm_sc_shift_2060['Year'] = '2060'

# Calculate background scenario shares of each criteria type in total road, rail and other vkm in 2060

vkm_shares_type_2060 = input_vkm_mess[(input_vkm_mess['Year'] == 2060)]

groups = {'road':  ['Energy Service|Transportation|LDV', 'Energy Service|Transportation|Transport Vehicle 2W', 'Energy Service|Transportation|Transport Vehicle Bus', 'Energy Service|Transportation|Truck'],
          'rail':  ['Energy Service|Transportation|Transport Vehicle Rail', 'Energy Service|Transportation|F Rail'],
          'other': ['Energy Service|Transportation|Transport Vehicle Air']}

def assign_group(vehicle_type):
    
    for group, types in groups.items():
        
        if vehicle_type in types:
            return group
        
    return 'NA'

vkm_shares_type_2060['Type_main'] = vkm_shares_type_2060['variable'].apply(assign_group)
group_totals = vkm_shares_type_2060.groupby(['region', 'Type_main'])['Vkm'].sum().reset_index(name='Total_Vkm')

vkm_shares_type_2060 = pd.merge(vkm_shares_type_2060, group_totals, on=['region', 'Type_main'], how='left')
vkm_shares_type_2060['Share'] = vkm_shares_type_2060['Vkm'] / vkm_shares_type_2060['Total_Vkm']
vkm_shares_type_2060 = vkm_shares_type_2060[vkm_shares_type_2060['Type_main'] != 'NA']

# Multiply shares with total vkm in 2060 to derive disaggregated vkm values for 2060

input_vkm_sc_shift = pd.merge(vkm_sc_shift_2060, vkm_shares_type_2060[['region', 'Type_main', 'variable', 'Share']], on=['region', 'Type_main'], how='left')
input_vkm_sc_shift['Disaggregated_Vkm'] = input_vkm_sc_shift['Share'] * input_vkm_sc_shift['Vkm']
input_vkm_sc_shift = input_vkm_sc_shift[['region', 'variable', 'Year', 'Disaggregated_Vkm']]
input_vkm_sc_shift.rename(columns={'Disaggregated_Vkm': 'Vkm'}, inplace=True)

input_vkm_sc_shift['Year'] = input_vkm_sc_shift['Year'].astype(int)
input_vkm_mess['Year'] = input_vkm_mess['Year'].astype(int)

# Replace all reference scenario 2060 values with modal shift scenario data and redo linear interpolation if 2060 changed

input_vkm_mess_sc = pd.merge(input_vkm_mess, input_vkm_sc_shift, on=['region', 'variable', 'Year'], how='left', suffixes=('', '_sc'))
input_vkm_mess_sc['Mod'] = np.where((input_vkm_mess_sc['Year'] == 2060) & (input_vkm_mess_sc['Vkm'] != input_vkm_mess_sc['Vkm_sc']), 'sc', np.nan)
input_vkm_mess_sc['Vkm'] = np.where((input_vkm_mess_sc['Year'] == 2060) & (input_vkm_mess_sc['Mod'] == 'sc'), input_vkm_mess_sc['Vkm_sc'], input_vkm_mess_sc['Vkm'])
input_vkm_mess_sc = input_vkm_mess_sc[input_vkm_mess_sc['variable'] != 'Energy Service|Transportation']

sc_combinations = input_vkm_mess_sc.loc[(input_vkm_mess_sc['Year'] == 2060) & (input_vkm_mess_sc['Mod'] == 'sc'), ['region', 'variable']]

mask = (input_vkm_mess_sc['region'].isin(sc_combinations['region']) & 
        input_vkm_mess_sc['variable'].isin(sc_combinations['variable']) & 
        (input_vkm_mess_sc['Year'] >= 2025) & 
        (input_vkm_mess_sc['Year'] <= 2059))

input_vkm_mess_sc.loc[mask, 'Vkm'] = np.nan

input_vkm_mess_sc['Vkm'] = (input_vkm_mess_sc.sort_values(['region', 'variable', 'Year']).groupby(['region', 'variable'], group_keys=False)['Vkm'].apply(lambda x: x.interpolate(method='linear', limit_direction='both')))
input_vkm_mess_sc = input_vkm_mess_sc[['region', 'variable', 'Year', 'Vkm']].reset_index(drop=True)

def parse_criteria(row):  # Define indicator combinations per infrastructure type

    criteria = {}
    
    for col in ['variable']:
        
        criteria[col] = [x.strip().replace('"', '') for x in row[col].split(';')]
        
    return criteria

def filter_input_vkm(input_vkm_mess_sc, criteria): 

    mask = pd.Series([True] * len(input_vkm_mess_sc))
    
    for col, values in criteria.items():
        mask &= input_vkm_mess_sc[col].isin(values)
        
    return input_vkm_mess_sc[mask]

aggregated_values = {}  # Derive forecast data proxies by aggregating filtered data per region, year, and type

for _, row in input_vkm_mess_proxy.iterrows():
    
    type_ = row['Type']  
    criteria = parse_criteria(row) 
    
    filtered_vkm_sc = filter_input_vkm(input_vkm_mess_sc, criteria)
    filtered_vkm_sc = filtered_vkm_sc.copy()  
    filtered_vkm_sc['Type'] = type_  
    
    aggregated = filtered_vkm_sc.groupby(['Type', 'Year', 'region'])['Vkm'].sum().reset_index()
    aggregated_values[type_] = aggregated
    
input_vkm_mess_sc_type = pd.DataFrame(columns=['Type', 'Year', 'region', 'Vkm'])

for type_, aggregated in aggregated_values.items(): # Populate stocks dataframe with forecast proxies
    input_vkm_mess_sc_type = pd.concat([input_vkm_mess_sc_type, aggregated], ignore_index=True)

stocks_base_vkm_mess_sc = stocks_base.merge(input_vkm_mess_sc_type, on=['Type', 'region'], how='left')

# Project stocks (coupled with vkm)

data_2024 = stocks_base_vkm_mess_sc[stocks_base_vkm_mess_sc['Year'] == 2024] # Extract data for the year 2024
ratios_list = []
grouped_2024 = data_2024.groupby(['ISO3_CODE', 'Type', 'Material'])

for name, group in grouped_2024: # Calculate ratios for each combination of ISO3_CODE, Type, Material

    iso3_code, type_, material = name
    vkm_2024 = group['Vkm'].values[0] # Vkm for 2024
    ratios_list.append({
        'ISO3_CODE':         iso3_code,
        'Type':              type_,
        'Material':          material,
        'Area_ratio':        group['Area'].values[0]        / vkm_2024,
        'Area_low_ratio':    group['Area_low'].values[0]    / vkm_2024,
        'Area_high_ratio':   group['Area_high'].values[0]   / vkm_2024,
        'Stocks_ratio':      group['Stocks'].values[0]      / vkm_2024,
        'Stocks_low_ratio':  group['Stocks_low'].values[0]  / vkm_2024,
        'Stocks_high_ratio': group['Stocks_high'].values[0] / vkm_2024})
    
del grouped_2024

ratios = pd.DataFrame(ratios_list)

stocks_base_vkm_mess_sc = stocks_base_vkm_mess_sc[stocks_base_vkm_mess_sc['Year'].isin([2024, 2060])]

stocks_base_vkm_mess_sc = pd.merge(stocks_base_vkm_mess_sc, ratios, on=['ISO3_CODE', 'Type', 'Material'], how='left')

# Recalculate 2060 values based on ratios of 2024

condition = stocks_base_vkm_mess_sc['Year'] == 2060

stocks_base_vkm_mess_sc.loc[condition, 'Area'] =        stocks_base_vkm_mess_sc.loc[condition, 'Area_ratio']        * stocks_base_vkm_mess_sc.loc[condition, 'Vkm']
stocks_base_vkm_mess_sc.loc[condition, 'Area_low'] =    stocks_base_vkm_mess_sc.loc[condition, 'Area_low_ratio']    * stocks_base_vkm_mess_sc.loc[condition, 'Vkm']
stocks_base_vkm_mess_sc.loc[condition, 'Area_high'] =   stocks_base_vkm_mess_sc.loc[condition, 'Area_high_ratio']   * stocks_base_vkm_mess_sc.loc[condition, 'Vkm']
stocks_base_vkm_mess_sc.loc[condition, 'Stocks'] =      stocks_base_vkm_mess_sc.loc[condition, 'Stocks_ratio']      * stocks_base_vkm_mess_sc.loc[condition, 'Vkm']
stocks_base_vkm_mess_sc.loc[condition, 'Stocks_low'] =  stocks_base_vkm_mess_sc.loc[condition, 'Stocks_low_ratio']  * stocks_base_vkm_mess_sc.loc[condition, 'Vkm']
stocks_base_vkm_mess_sc.loc[condition, 'Stocks_high'] = stocks_base_vkm_mess_sc.loc[condition, 'Stocks_high_ratio'] * stocks_base_vkm_mess_sc.loc[condition, 'Vkm']

# Prepare scenario target

stocks_base_vkm_mess_sc = stocks_base_vkm_mess_sc[stocks_base_vkm_mess_sc['Year'] == 2060] 

stocks_base_vkm_mess_sc_mean = pd.melt(stocks_base_vkm_mess_sc[['ISO3_CODE', 'Type', 'Material', 'Area', 'Stocks']].reset_index(drop=True), id_vars=['ISO3_CODE', 'Type', 'Material'], value_vars=['Area', 'Stocks'], var_name='Variable', value_name='2060_sc').assign(Sensit='mean')
stocks_base_vkm_mess_sc_low = pd.melt(stocks_base_vkm_mess_sc[['ISO3_CODE', 'Type', 'Material', 'Area_low', 'Stocks_low']].reset_index(drop=True), id_vars=['ISO3_CODE', 'Type', 'Material'], value_vars=['Area_low', 'Stocks_low'], var_name='Variable', value_name='2060_sc').assign(Sensit='low')
stocks_base_vkm_mess_sc_high = pd.melt(stocks_base_vkm_mess_sc[['ISO3_CODE', 'Type', 'Material', 'Area_high', 'Stocks_high']].reset_index(drop=True), id_vars=['ISO3_CODE', 'Type', 'Material'], value_vars=['Area_high', 'Stocks_high'], var_name='Variable', value_name='2060_sc').assign(Sensit='high')

stocks_ScP3_target = pd.concat([stocks_base_vkm_mess_sc_mean, stocks_base_vkm_mess_sc_low, stocks_base_vkm_mess_sc_high], ignore_index=True)

stocks_ScP3_target['Variable'] = stocks_ScP3_target['Variable'].str.replace('_low', '', regex=False)
stocks_ScP3_target['Variable'] = stocks_ScP3_target['Variable'].str.replace('_high', '', regex=False)

#%%%%%% Scenario interpolation

stocks_Sc_target_list = [stocks_ScP2_target, stocks_ScP3_target]

for i, scenario_col in enumerate(scenario_list):
    
    parameter_value = input_para.loc[input_para['Parameter_no'] == 'ST', scenario_col].iloc[0]
    
    if parameter_value == 'P1': 
        locals()[f'stocks_forecast_ScP{i+1}'] = stocks_forecast.copy()
        
    elif parameter_value in [ 'P2',  # Decent stock convergence
                              'P3'   # Rail-based modal shift
                              ]:
        
        stocks_Sc_target_list = globals()[f'stocks_ScP{int(parameter_value[-1])}_target']
        merged_df = pd.merge(stocks_forecast,
                              stocks_Sc_target_list[['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable', '2060_sc']],
                              on=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'],
                              how='left')
        merged_df['2060'] = merged_df.apply(
            lambda row: row['2060_sc'] if pd.notnull(row['2060_sc']) else row['2060'], axis=1)
        merged_df.drop(columns=['2060_sc'], inplace=True)
        locals()[f'stocks_forecast_ScP{i+1}'] = merged_df
        
        for year in range(2026, 2060):
            
            alpha = (year - 2025) / (2060 - 2025)
            merged_df[str(year)] = merged_df['2025'] + (merged_df['2060'] - merged_df['2025']) * (np.exp(alpha) - 1) / (np.exp(1) - 1) # Exponential interpolation

    else:
        continue

stocks_forecast_dict = {name: df for name, df in globals().items() if name.startswith('stocks_forecast_ScP') and isinstance(df, pd.DataFrame)}

for key, df in stocks_forecast_dict.items():
    df = df.astype({col: 'float32' for col in df.select_dtypes(include='float64').columns})
    globals()[key] = df  
    
#%%%%% Other scenarios
#%%%%%% Mobility reduction
# Reduction of vehicle-km across all mobility types

def scenario_process_MR(stocks_forecast_df, param_value, corresp_regions_df):
    
    if param_value == 'P4':
        
        vkm_reduct = { 'HI':  0.30, 
                        'UMI': 0.20, 
                        'LMI': 0.10,
                        'LI':  0.00 }
        
        stocks_forecast_df = stocks_forecast_df.merge(corresp_regions_df[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
        stocks_forecast_df['reduction_factor'] = stocks_forecast_df['region_code'].map(vkm_reduct).fillna(0)
        stocks_forecast_df['2060'] *= (1 - stocks_forecast_df['reduction_factor']) # Apply income region-specific reduction factors
        
        stocks_forecast_df['2060'] = stocks_forecast_df[['2060', '2025']].max(axis=1) # Set '2060' to the maximum of '2060' and '2025'
        
        years = list(range(2026, 2060))
        alpha_values = (np.array(years) - 2025) / (2060 - 2025)
        exp_terms = (np.exp(alpha_values) - 1) / (np.exp(1) - 1) 
        
        delta = stocks_forecast_df['2060'] - stocks_forecast_df['2025']
        
        for year, exp_term in zip(years, exp_terms):
            
            year_str = str(year)
            stocks_forecast_df[year_str] = stocks_forecast_df['2025'] + delta * exp_term
        
        stocks_forecast_df.drop(['region_code', 'reduction_factor'], axis=1, inplace=True)
    
    return stocks_forecast_df

for scenario in scenario_list:
    
    param_value = input_para.loc[input_para['Parameter_no'] == 'MR', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_MR(stocks_forecast_dict[df_name], param_value, corresp_regions)

for scenario in scenario_list:
    
    param_value = input_para.loc[input_para['Parameter_no'] == 'MR', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_MR(stocks_forecast_dict[df_name], param_value, corresp_regions)

#%%%%%% Car sharing
# Reduction of parking spaces only (fleet reduction, not traffic volume reduction)

def scenario_process_CS(stocks_forecast_df, param_value):
    
    if param_value == 'P5':
        
        for type_name in ['Parking_surface', 'Parking_building', 'Parking_underground']: # Parking surfaces reduced by 50% in line with car sharing increase by 50% (two people share one car)
        
            halved_2060 = stocks_forecast_df.loc[stocks_forecast_df['Type'] == type_name, '2060'] * 0.5 # Reduction factor
            min_2060 = stocks_forecast_df.loc[stocks_forecast_df['Type'] ==    type_name, '2025']
            stocks_forecast_df.loc[stocks_forecast_df['Type'] ==               type_name, '2060'] = np.maximum(halved_2060, min_2060) # Minimum reduction set to base year levels as no reduction is assumed
            
        for year in range(2026, 2060):
            
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_surface', str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_building',  str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_underground',  str(year)] = np.nan
            
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_surface', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_surface', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050
                
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_building', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_building', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_underground', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Parking_underground', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050
        
    return stocks_forecast_df    
    
for scenario in scenario_list:
    
    param_value = input_para.loc[input_para['Parameter_no'] == 'CS', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_CS(stocks_forecast_dict[df_name], param_value)   

#%%%%%% Fossil-fuel phase out
# Fleet electrification leads to increase in charging station demand

def scenario_process_FPO(stocks_forecast_df, param_value, corresp_regions, region_multipliers):
    
    stocks_forecast_df = stocks_forecast_df.merge(corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')

    if param_value == 'P6':
        
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Gas_station', '2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Gas_station', '2024']
        
        for region, multiplier in region_multipliers.items(): # Apply region-specific multipliers for Charging_station
            
            region_mask = (stocks_forecast_df['SSP_R12'] == region) & (stocks_forecast_df['Type'] == 'Charging_station')
            stocks_forecast_df.loc[region_mask, '2060'] *= multiplier

        for year in range(2026, 2060):
            
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Gas_station', str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Charging_station', str(year)] = np.nan

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Gas_station', '2025':'2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Gas_station', '2025':'2060'].interpolate(axis=1) # Linear interpolation

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Charging_station', '2025':'2060'] = \
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'Charging_station', '2025':'2060'].interpolate(axis=1)

    stocks_forecast_df.drop(columns=['SSP_R12'], inplace=True)
    
    return stocks_forecast_df

region_multipliers = {row['region']: 1 / row['e-share'] for _, row in input_vkm_e.iterrows()} # Region-specific multupliers for charging station demand by 2060: 100% in 2060 divided by current share to reflect increase (multiplier = 1/current share)

for scenario in scenario_list:
    
    param_value = input_para.loc[input_para['Parameter_no'] == 'FPO', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_FPO(stocks_forecast_dict[df_name], param_value, corresp_regions, region_multipliers)
    
#%%% Material flows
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

stocks_forecast_dict = {k: v.astype({col: 'float32' for col in v.select_dtypes(include=['float64']).columns}) for k, v in stocks_forecast_dict.items()}

for key, df in stocks_forecast_dict.items():
    globals()[key] = df    

#%%%% Maintenance flows 

wc_ratio =  0.2 # Ratio of asphalt wearing course to full road thickness
wc_LT_lc = 12   # Standard wearing course lifetime based on average maintenance derived from Miatto et al. 2017 (lower-class roads)
wc_LT_hc =  8   # Reduced wearing course lifetime: -30% in expected years (high-class roads) (see Svenson 2014 for traffic differences)

def gradual_increase(year, region_code, start_year=2025, end_year=2060):
    # Define region-specific increase multipliers
    vkm_reduct = {'HI':  0.30, 
                  'UMI': 0.20, 
                  'LMI': 0.10,
                  'LI':  0.00}
    max_increase = 1 + vkm_reduct.get(region_code, 0)  # Default to 1 if region_code is missing
    
    if year < start_year:
        return 1
    elif year > end_year:
        return max_increase
    else:
        return 1 + (max_increase - 1) * (year - start_year) / (end_year - start_year)
    
list_lc = ['Local', 'Rural', 'Local_bridge', 'Rural_bridge', 'Local_tunnel', 'Rural_tunnel']
list_hc = ['Motorway', 'Primary', 'Secondary', 'Tertiary', 'Motorway_bridge', 'Primary_bridge', 'Secondary_bridge', 'Tertiary_bridge', 'Motorway_tunnel', 'Primary_tunnel', 'Secondary_tunnel', 'Tertiary_tunnel', 'Runways_asphalt', 'Parking_surface']

def calc_flows_maint(df, wc_ratio, wc_LT_lc, wc_LT_hc, input_LT): 

    df['Year'] = df['Year'].astype(int)

    def select_lt(row):
        
        if row['Sensit'] == 'low':
            return row['LT_low']
        
        elif row['Sensit'] == 'high':
            return row['LT_high']
        
        else:  
            return row['LT']
    
    # Low class
    stocks_forecast_asph_lc = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph_lc = stocks_forecast_asph_lc[stocks_forecast_asph_lc['Material'] == 'asphalt']
    stocks_forecast_asph_lc = stocks_forecast_asph_lc[stocks_forecast_asph_lc['Type'].isin(list_lc)]
    stocks_forecast_asph_lc = pd.merge(stocks_forecast_asph_lc, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    
    stocks_forecast_asph_lc['Adjusted_LT'] = stocks_forecast_asph_lc.apply(select_lt, axis=1)
    stocks_forecast_asph_lc['Flows_maint'] = (((stocks_forecast_asph_lc['Stocks'] - stocks_forecast_asph_lc['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph_lc['Adjusted_LT'])) + (((stocks_forecast_asph_lc['Stocks'] - stocks_forecast_asph_lc['Flows_exp']) * (wc_ratio)) * (1 / wc_LT_lc))
    stocks_forecast_asph_lc = stocks_forecast_asph_lc.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT'])
    
    # High class
    stocks_forecast_asph_hc = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph_hc = stocks_forecast_asph_hc[stocks_forecast_asph_hc['Material'] == 'asphalt']
    stocks_forecast_asph_hc = stocks_forecast_asph_hc[stocks_forecast_asph_hc['Type'].isin(list_hc)]
    stocks_forecast_asph_hc = pd.merge(stocks_forecast_asph_hc, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    
    stocks_forecast_asph_hc['Adjusted_LT'] = stocks_forecast_asph_hc.apply(select_lt, axis=1)
    stocks_forecast_asph_hc['Flows_maint'] = (((stocks_forecast_asph_hc['Stocks'] - stocks_forecast_asph_hc['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph_hc['Adjusted_LT'])) + (((stocks_forecast_asph_hc['Stocks'] - stocks_forecast_asph_hc['Flows_exp']) * (wc_ratio)) * (1 / wc_LT_hc))
    stocks_forecast_asph_hc = stocks_forecast_asph_hc.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT'])
    
    # Other materials
    stocks_forecast_oth_mat = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_oth_mat = stocks_forecast_oth_mat[stocks_forecast_oth_mat['Material'] != 'asphalt']
    stocks_forecast_oth_mat = pd.merge(stocks_forecast_oth_mat, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    
    stocks_forecast_oth_mat['Adjusted_LT'] = stocks_forecast_oth_mat.apply(select_lt, axis=1)
    stocks_forecast_oth_mat['Flows_maint'] = (stocks_forecast_oth_mat['Stocks'] - stocks_forecast_oth_mat['Flows_exp']) * (1 / stocks_forecast_oth_mat['Adjusted_LT'])
    stocks_forecast_oth_mat = stocks_forecast_oth_mat.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT'])
    
    df_result = pd.concat([stocks_forecast_asph_lc, stocks_forecast_asph_hc, stocks_forecast_oth_mat], ignore_index=True)
    df_result['Flows_maint'] = df_result['Flows_maint'].fillna(0)
    df_result['Flows_total'] = df_result['Flows_exp'] + df_result['Flows_maint']
    
    return df_result

vkm_reduct = {'HI':  0.30,  # High income
              'UMI': 0.20,  # Upper middle income
              'LMI': 0.10,  # Lower middle income
              'LI':  0.00}  # Low income

for key in stocks_forecast_dict:
    stocks_forecast_dict[key] = pd.merge(stocks_forecast_dict[key], corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')


for key in stocks_forecast_dict: 
    
    scenario_suffix = key.split('_')[-1]
    scenario_column = f'{scenario_suffix}'
    
    stocks_forecast_dict[key]['Year'] = stocks_forecast_dict[key]['Year'].astype(int)
    
    df_before_2026 = stocks_forecast_dict[key][stocks_forecast_dict[key]['Year'] <= 2025]
    df_after_2026 =  stocks_forecast_dict[key][stocks_forecast_dict[key]['Year'] > 2025]
    
    if input_para.loc[input_para['Parameter_no'] == 'LT', scenario_column].values[0] == 'P1':

        input_lt_to_use_before = input_LT
        wc_LT_lc_to_use_before = wc_LT_lc
        wc_LT_hc_to_use_before = wc_LT_hc

        result_before_2026 = calc_flows_maint(df_before_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        result_after_2026 =  calc_flows_maint(df_after_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        
    else:
        
        input_lt_to_use_before = input_LT.copy()
        wc_LT_lc_to_use_before = wc_LT_lc
        wc_LT_hc_to_use_before = wc_LT_hc

        result_before_2026 = calc_flows_maint(df_before_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        
        result_after_2026_list = []
        
        for year, group in df_after_2026.groupby('Year'):
    
            group['Multiplier'] = group['region_code'].map(lambda x: gradual_increase(year, x)) # Add region-specific multipliers 
    
            input_lt_to_use_year = input_LT.copy()
            input_lt_to_use_year.loc[input_lt_to_use_year['Material'] == 'asphalt', 'LT'] *= group['Multiplier'].iloc[0] # Apply the region-specific multiplier for asphalt lifetimes
    
            wc_LT_lc_to_use_year = wc_LT_lc * group['Multiplier'].iloc[0] # Apply the multiplier for wc_LT_lc and wc_LT_hc
            wc_LT_hc_to_use_year = wc_LT_hc * group['Multiplier'].iloc[0]
    
            result_year = calc_flows_maint(group, wc_ratio, wc_LT_lc_to_use_year, wc_LT_hc_to_use_year, input_lt_to_use_year)
            result_after_2026_list.append(result_year)

        result_after_2026 = pd.concat(result_after_2026_list, ignore_index=True)

    stocks_forecast_dict[key] = pd.concat([result_before_2026, result_after_2026], ignore_index=True)

for key in stocks_forecast_dict:
    globals()[f"{key}"] = stocks_forecast_dict[key]

df_list = [stocks_forecast_dict[key] for key in stocks_forecast_dict]

#%%% Data aggregation

corresp_types_pub = corresp_types[['Type', 'Type_pub']]
corresp_types_pub = corresp_types_pub.drop_duplicates()

dfs_merged = []

for key, df in stocks_forecast_dict.items():
    
    merged_df = pd.merge(df, corresp_types_pub[['Type', 'Type_pub']], on='Type', how='left') # Merge with Type_pub
    
    agg_columns = { 'Area':        'sum',        
                    'Stocks':      'sum',
                    'Flows_exp':   'sum',
                    'Flows_maint': 'sum',
                    'Flows_total': 'sum'}
    
    merged_df = merged_df.groupby(['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year']).agg(agg_columns).reset_index()
    
    scenario_name = key.split('_')[-1]  # Add scenario column
    merged_df['Scenario'] = scenario_name
    
    dfs_merged.append(merged_df)

stocks_forecast_comb = pd.concat(dfs_merged, ignore_index=True) # Combined dataframe for all scenarios

corresp_regions_MESSAGE = corresp_regions[['ISO3_CODE', 'SSP_R12']]
map_regions = dict(zip(corresp_regions_MESSAGE['ISO3_CODE'], corresp_regions_MESSAGE['SSP_R12']))

stocks_forecast_comb_ssp = stocks_forecast_comb.copy()

stocks_forecast_comb_ssp['ISO3_CODE'] = stocks_forecast_comb_ssp['ISO3_CODE'].map(map_regions)
stocks_forecast_comb_ssp = stocks_forecast_comb_ssp.merge(corresp_regions_MESSAGE, on='ISO3_CODE', how='left')
stocks_forecast_comb_ssp = stocks_forecast_comb_ssp.groupby(['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year', 'Scenario']).agg({'Area':        'sum', # Unit: square meters/yr
                                                                                                                                  'Stocks':      'sum', # Unit: metric tons
                                                                                                                                  'Flows_maint': 'sum', # Unit: metric tons/yr
                                                                                                                                  'Flows_exp':   'sum', # Unit: metric tons/yr
                                                                                                                                  'Flows_total': 'sum'}).reset_index() 

stocks_forecast_comb_ssp.to_parquet('output/data/stocks_forecast_comb_ssp.parquet', index=False)
stocks_forecast_comb_ssp = pd.read_parquet('output/data/stocks_forecast_comb_ssp.parquet') 

scenario_summary = stocks_forecast_comb_ssp.copy()
scenario_summary = scenario_summary[scenario_summary['Sensit'] == 'mean']
scenario_summary = scenario_summary.groupby(['Scenario', 'Year'])[['Stocks', 'Flows_maint', 'Flows_exp', 'Flows_total']].sum().reset_index()

scenario_summary.to_excel('output/data/scenario_summary.xlsx', index=False)

#%%%% MESSAGEix-Materials
# Further aggregation to generate input for MESSAGEix-Materials where embodied energy and emissions are calculated

stocks_forecast_MESSAGE = stocks_forecast_comb_ssp.copy()

corresp_types_MESSAGE = corresp_types[['Type_new', 'Type_MESSAGE']] 
corresp_types_MESSAGE = corresp_types_MESSAGE.rename(columns={'Type_new': 'Type'})
map_types = dict(zip(corresp_types_MESSAGE['Type'], corresp_types_MESSAGE['Type_MESSAGE']))

stocks_forecast_MESSAGE['Type'] = stocks_forecast_MESSAGE['Type'].map(map_types)
stocks_forecast_MESSAGE = stocks_forecast_MESSAGE.merge(corresp_types_MESSAGE, on='Type', how='left')
stocks_forecast_MESSAGE = stocks_forecast_MESSAGE.groupby(['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year', 'Scenario']).agg({'Flows_total': 'sum', 'Flows_maint': 'sum', 'Area': 'sum'}).reset_index()

stocks_forecast_MESSAGE = pd.melt(stocks_forecast_MESSAGE, id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year', 'Scenario'], value_vars=['Flows_total', 'Flows_maint', 'Area'], var_name='Variable', value_name='Values')

stocks_forecast_MESSAGE['Unit'] = stocks_forecast_MESSAGE['Variable'].apply(lambda x: 'Mt/yr' if x in ['Flows_total', 'Flows_maint'] else 'bn m2/yr')

def MESSAGE_string(row):
    
    if row['Variable'] == 'Flows_total':
        return f"Material Demand|Infrastructure|{row['Type']}|{row['Material'].capitalize()}"
    
    elif row['Variable'] == 'Flows_maint':
        return f"Material Release|Infrastructure|{row['Type']}|{row['Material'].capitalize()}"
    
    elif row['Variable'] == 'Area':
        return f"Infrastructure|{row['Type']}|Area"
    
    return row['Variable']

stocks_forecast_MESSAGE['Variable'] = stocks_forecast_MESSAGE.apply(MESSAGE_string, axis=1) 

stocks_forecast_MESSAGE['Model'] = 'Infrastructure BOKU'
stocks_forecast_MESSAGE = stocks_forecast_MESSAGE.rename(columns={'ISO3_CODE': 'Region', 'Sensit': 'Sensitivity'})

stocks_forecast_MESSAGE['Scenario'] = stocks_forecast_MESSAGE['Scenario'].replace('ScP1', 'baseline')
stocks_forecast_MESSAGE['Scenario'] = stocks_forecast_MESSAGE['Scenario'].str.replace('Iron_steel', 'Steel')
stocks_forecast_MESSAGE['Region'] =   stocks_forecast_MESSAGE['Region'].str.replace('R12_', '', regex=False)

stocks_forecast_MESSAGE = stocks_forecast_MESSAGE.pivot_table(index=['Model', 'Scenario', 'Sensitivity', 'Region', 'Variable', 'Unit'], columns='Year', values='Values', aggfunc='first').reset_index()
stocks_forecast_MESSAGE = stocks_forecast_MESSAGE[['Model', 'Scenario', 'Sensitivity', 'Region', 'Variable', 'Unit', 2020, 2025, 2030, 2035, 2040, 2045, 2050, 2055, 2060]]

new_columns = [2065, 2070, 2075, 2080, 2085, 2090, 2095, 2100]

for col in new_columns:
    stocks_forecast_MESSAGE[col] = stocks_forecast_MESSAGE[2060]

keywords = ['Area', 'Steel', 'Asphalt', 'Aluminum', 'Concrete'] # Only keep materials that are present in MESSAGEix-Materials
pattern = '|'.join(keywords)
stocks_forecast_MESSAGE = stocks_forecast_MESSAGE[stocks_forecast_MESSAGE['Variable'].str.contains(pattern, case=False, na=False)]

stocks_forecast_MESSAGE = stocks_forecast_MESSAGE.sort_values(by=['Model', 'Scenario', 'Sensitivity', 'Region', 'Variable', 'Unit'], ascending=[True, True, False, True, True, True])  

year_columns = [col for col in stocks_forecast_MESSAGE.columns if isinstance(col, int)]

def convert_row(row):
    
    if row['Unit'] == 'bn m2/yr':
        row[year_columns] = row[year_columns] / 10**9 # Convert m2/yr to bn m2/yr
        
    elif row['Unit'] == 'Mt/yr':
        row[year_columns] = row[year_columns] / 10**6 # Convert t/yr to Mt/yr
        
    return row

stocks_forecast_MESSAGE = stocks_forecast_MESSAGE.apply(convert_row, axis=1) # Note: Only includes materials relevant for MESSAGEix-Materials

stocks_forecast_MESSAGE.to_csv('output/data/stocks_forecast_MESSAGE.csv', index=False) # Unit: Mt/yr and bn m2/yr

#%% Analysis
#%%% Visualisation
#%%%% Plot settings

# Materials
col_mat = {
            'aggregates':          '#2B2B2B',
            'asphalt':             '#454545', 
            'concrete':            '#717171',
            'glass':               '#B3B3B3',
            
            'iron_steel':          '#882725',
            'aluminum':            '#9E463F',
            'copper':              '#C36E59',
            'other_metals':        '#BA826B',
    
            'timber':              '#668738',
 	        'plastic':             '#ECAA1A'}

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
 	        'plastic']

# Types
col_typ = {
            'Motorway':            '#9D0000',
            'Primary':             '#C60303',
            'Secondary':           '#E21212',
            'Tertiary':            '#E64F3F',
            'Local':               '#E65B3F', 
            'Rural':               '#E97355',
            
            'Motorway_bridge':     '#A18B26',
            'Primary_bridge':      '#A18B26',
            'Secondary_bridge':    '#A18B26',
            'Tertiary_bridge':     '#A18B26',
            'Local_bridge':        '#A18B26',
            'Rural_bridge':        '#A18B26',
            
            'Motorway_tunnel':     '#B2C51A',
            'Primary_tunnel':      '#B2C51A',
            'Secondary_tunnel':    '#B2C51A',
            'Tertiary_tunnel':     '#B2C51A',
            'Local_tunnel':        '#B2C51A',
            'Rural_tunnel':        '#B2C51A',
            
            'Parking_surface':     '#202020',
            'Parking_building':    '#474747',
            'Parking_underground': '#5B5B5B',
            
            'Railway':             '#1788EA', 
            'Railway_bridge':      '#55A8F1', 
            'Railway_tunnel':      '#83C0F5', 
            
            'Subway_groundlevel':  '#1D5D95', 
            'Subway_elevated':     '#1D5D95', 
            'Subway_underground':  '#1D5D95', 
            'Tram':                '#16407C', 
            'Other_rail':          '#16407C', 
            
            'Railway_station':     '#00C2C3',
            'Railway_platform':    '#00C2C3',
            'Subway_station':      '#48FEFF',
            
            'Runways_asphalt':     '#1D7C16', 
            'Runways_concrete':    '#5CD154',
            'Runways_unpaved':     '#7FDB79',
            
            'Gas_station':         '#A548FF',
            'Charging_station':    '#8304FF',}

col_typ_aggr = {
            'Motorway':                 '#000000',
            'Primary':                  '#555555',
            'Secondary':                '#000000',
            'Tertiary':                 '#555555',
            'Local':                    '#000000',
            'Rural':                    '#555555',
            'Road bridges and tunnels': '#000000',
            'Rail':                     '#000000',
            'Parking':                  '#000000',
            'Fueling infrastructure':   '#555555',
            'Runways':                  '#000000'}

ord_typ = [
            'Motorway', 
            'Primary', 
            'Secondary', 
            'Tertiary', 
            'Local',
            'Rural',
            
            'Motorway_bridge',
            'Primary_bridge',
            'Secondary_bridge',
            'Tertiary_bridge',
            'Local_bridge',
            'Rural_bridge',
            
            'Motorway_tunnel',
            'Primary_tunnel',
            'Secondary_tunnel',
            'Tertiary_tunnel',
            'Local_tunnel',
            'Rural_tunnel',
            
            'Parking_surface', 
            'Parking_building',
            'Parking_underground',
            
            'Railway', 
            'Railway_bridge', 
            'Railway_tunnel', 
            
            'Subway_groundlevel', 
            'Subway_elevated',
            'Subway_underground', 
            'Tram',
            'Other_rail',
            
            'Railway_station', 
            'Railway_platform', 
            'Subway_station',
            
            'Runways_asphalt', 
            'Runways_concrete', 
            'Runways_unpaved', 
            
            'Gas_station', 
            'Charging_station']
   
ord_typ_aggr = [
            'Motorway',
            'Primary',
            'Secondary',
            'Tertiary',
            'Local',
            'Rural',
            'Road bridges and tunnels',
            'Rail',
            'Parking',
            'Fuelinng infrastructure',
            'Runways']
    
# Income level regions (World Bank)
col_inc = {
            'HI':       '#4369AF',
            'UMI':      '#368D57',
            'LMI':      '#E3D96C',
            'LI':       '#8A4642'}

ord_inc = ['HI', 'UMI', 'LMI', 'LI']

# Geographical regions (SSP)
col_ssp = {
            'R12_NAM':  '#F7F765',
            'R12_WEU':  '#5DA4B5',
            'R12_LAM':  '#B3CF92',
            'R12_CHN':  '#6FA38C',
            'R12_AFR':  '#F97C30',
            'R12_SAS':  '#A85B5B',
            'R12_PAS':  '#8ED5FF',
            'R12_MEA':  '#FBCF4D',
            'R12_FSU':  '#D7E67A',
            'R12_EEU':  '#507BC2',
            'R12_PAO':  '#FDA743',
            'R12_RCPA': '#92B6A6'}

ord_ssp = [   
              'R12_NAM', 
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

ord_ssp_box= [
              'R12_NAM', 
              'R12_RCPA'
              'R12_WEU',
              'R12_PAO'
              'R12_LAM', 
              'R12_CHN', 
              'R12_AFR', 
              'R12_SAS', 
              'R12_PAS', 
              'R12_MEA', 
              'R12_FSU', 
              'R12_EEU']

col_scen = {
              'REFERENCE':               '#0084B9',
              'STOCK_CONV':              '#FF9B39',
              'MODAL_SHIFT':             '#38BA55',
              'MOB_REDUCT':              '#F25058',
              'CAR_SHARE':               '#66ABC4',
              'FLEET_ELEC':              '#50BC7E',
              'DEMAND':                  '#B58AD2',
              'REFERENCE_SUPPLY':        '#0084B9',
              'STOCK_CONV_SUPPLY':       '#FF9B39',
              'MODAL_SHIFT_SUPPLY':      '#38BA55',
              'MOB_REDUC_SUPPLY':        '#F25058',
              'CAR_SHARE_SUPPLY':        '#66ABC4',
              'FLEET_ELEC_SUPPLY':       '#50BC7E',
              'DEMAND_SUPPLY':           '#B58AD2'}

linetype_scen = {
              'REFERENCE':               '-',
              'STOCK_CONV':              '-',
              'MODAL_SHIFT':             '-',
              'MOB_REDUCT':              '-',
              'CAR_SHARE':               '-',
              'FLEET_ELEC':              '-',
              'DEMAND':                  '-',
              'REFERENCE_SUPPLY':        '--',
              'STOCK_CONV_SUPPLY':       '--',
              'MODAL_SHIFT_SUPPLY':      '--',
              'MOB_REDUCT_SUPPLY':       '--',
              'CAR_SHARE_SUPPLY':        '--',
              'FLEET_ELEC_SUPPLY':       '--',
              'DEMAND_SUPPLY':           '--'}

# Additional figure settings

select_sensit = 'low' # Select sensitivity: low, mean, high

fig_width = 10
fig_height = 6

font_size_norm =  12  # Standard figure font size
font_size_small = 17.5  # Smaller figure font size

sensit_levels = ['low', 'mean', 'high'] # Sensitivities

scenarios_to_plot = ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP7'] # Select which scenarios to show

scenario_labels = { # Select names for scenarios
    'ScP1': 'REFERENCE',
    'ScP2': 'STOCK_CONV',
    'ScP3': 'MODAL_SHIFT',
    'ScP4': 'MOB_REDUCT',
    'ScP5': 'CAR_SHARE',
    'ScP6': 'FLEET_ELEC',
    'ScP7': 'DEMAND'}

#%%%% Material stocks

#%%%%% Total stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()
for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
plt.title('Global mobility infrastructure stocks', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(200, 1600)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total stocks (Small)

plt.figure(figsize=(8, 14))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario], linewidth=2.5)
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

font_size = 17.5  # Increase font size

plt.ylabel('Material stocks (Gt)', fontsize=font_size_small)
plt.title('a) Global mobility infrastructure stocks', fontsize=font_size_small + 2, y=1.03)
plt.xticks([2030, 2040, 2050, 2060], fontsize=font_size_small)
plt.yticks(fontsize=font_size_small)
plt.legend(loc='upper left', fontsize=font_size_small)
plt.grid(True)
plt.ylim(200, 1600)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total_small.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total stocks (multiplot: disaggregated by SSP region)
 
df_dict = {}

regions = ['NAM', 'WEU', 'LAM', 'CHN', 'AFR', 'SAS', 'PAS', 'MEA', 'FSU', 'EEU', 'PAO', 'RCPA']

for ISO3_CODE in regions:
    for sensit in sensit_levels:
        
        df = stocks_forecast_comb_ssp.copy()
        df = df[df['ISO3_CODE'] == f'R12_{ISO3_CODE}']  
        df = df[df['Sensit'] == sensit]
        df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
        df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
        
        if ISO3_CODE not in df_dict:
            df_dict[ISO3_CODE] = {}
            
        df_dict[ISO3_CODE][sensit] = df

for ISO3_CODE in df_dict.keys():
    
    for key in df_dict[ISO3_CODE].keys():
        df_dict[ISO3_CODE][key] = df_dict[ISO3_CODE][key][~df_dict[ISO3_CODE][key]['Year'].isin([2020, 2021, 2022, 2023])]

def index_data(df, scenarios_to_plot):
    
    df = df.copy()
    
    for scenario in scenarios_to_plot:
        
        base_value = df.loc[df['Year'] == 2024, scenario].values[0]
        df[scenario] = df[scenario] / base_value
        
    return df

def plot_region_data(ISO3_CODE, ax, remove_y_title=False, show_y_title=False):
    
    merged_df = index_data(df_dict[ISO3_CODE]['mean'], scenarios_to_plot)
    
    for scenario in scenarios_to_plot:
        scenario_data = merged_df[['Year', scenario]].copy()
        ax.plot(scenario_data['Year'], scenario_data[scenario], linewidth=3)
    
    ax.set_title(f'{ISO3_CODE}', fontsize=font_size_norm + 8) 
    
    if show_y_title:
        ax.set_ylabel('Stocks (2024=1)', fontsize=font_size_norm + 7) 
        
    ax.tick_params(axis='both', labelsize=font_size_norm + 7)  
    ax.grid(True)
    ax.set_xlabel('') 
    ax.legend().set_visible(False)

fig, axs = plt.subplots(4, 3, figsize=(10, 13))  
axs = axs.flatten()

for i, ISO3_CODE in enumerate(regions): 
    
    show_y_title = (i % 3 == 0)
    plot_region_data(ISO3_CODE, axs[i], remove_y_title=(i % 3 != 0), show_y_title=show_y_title)

    axs[i].yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x:.2f}'))

fig.suptitle('b) Regional mobility infrastructure stocks (indexed)', fontsize=font_size_norm + 10, y=1.01)

plt.tight_layout()

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total_disagg_SSP.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total stocks (multiplot: disaggregated by income region)
 
stocks_forecast_comb_income = stocks_forecast_comb.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

df_dict = {}

for region_code in ['HI', 'UMI', 'LMI', 'LI']:
    
    for sensit in sensit_levels:
        
        df = stocks_forecast_comb_income.copy()
        df = df[df['region_code'] == region_code]
        df = df[df['Sensit'] == sensit]
        df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
        df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
        
        if region_code not in df_dict:
            df_dict[region_code] = {}
            
        df_dict[region_code][sensit] = df

for region_code in df_dict.keys():
    
    for key in df_dict[region_code].keys():
        df_dict[region_code][key] = df_dict[region_code][key][~df_dict[region_code][key]['Year'].isin([2020, 2021, 2022, 2023])]

def index_data(df, scenarios_to_plot):
    
    df = df.copy()
    
    for scenario in scenarios_to_plot:
        
        base_value = df.loc[df['Year'] == 2024, scenario].values[0]
        df[scenario] = df[scenario] / base_value
        
    return df

def plot_region_data(region_code, ax, remove_y_title=False):

    merged_df = index_data(df_dict[region_code]['mean'], scenarios_to_plot)
    
    for scenario in scenarios_to_plot:
        
        scenario_data = merged_df[['Year', scenario]].copy()
        ax.plot(scenario_data['Year'], scenario_data[scenario], linewidth=4)
    
    ax.set_title(f'{region_code}', fontsize=font_size_norm + 10) 
    
    if not remove_y_title:
        ax.set_ylabel('Indexed material stocks (2024 = 1)', fontsize=font_size_norm + 7) 
        
    ax.tick_params(axis='both', labelsize=font_size_norm + 7)  
    ax.grid(True)
    ax.set_xlabel('') 
    ax.legend().set_visible(False)  

fig, axs = plt.subplots(2, 2, figsize=(10, 10))  
axs = axs.flatten()

for i, region_code in enumerate(['HI', 'UMI', 'LMI', 'LI']):
    
    remove_y_title = (i % 2 == 1) 
    plot_region_data(region_code, axs[i], remove_y_title=remove_y_title)

plt.tight_layout()

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total_disagg_income.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Boxplot: t/cap per income region

import matplotlib.gridspec as gridspec

stocks_2024_data_pop_inc = stocks_forecast_ScP1.copy()
stocks_2024_data_pop_inc = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['Year'] == 2024]
stocks_2024_data_pop_inc = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['Sensit'] == 'mean']
stocks_2024_data_pop_inc = stocks_2024_data_pop_inc.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
stocks_2024_data_pop_inc = pd.merge(stocks_2024_data_pop_inc, corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

input_pop_2024 = input_pop[input_pop['Year'] == 2024]
stocks_2024_data_pop_inc = pd.merge(stocks_2024_data_pop_inc, input_pop_2024[['ISO3_CODE', 'Pop']], on='ISO3_CODE', how='left')
stocks_2024_data_pop_inc['Stocks_cap'] = stocks_2024_data_pop_inc['Stocks'] / stocks_2024_data_pop_inc['Pop']
stocks_2024_data_pop_inc['region_code'] = pd.Categorical(stocks_2024_data_pop_inc['region_code'], categories=ord_inc, ordered=True)

stocks_2024_data_pop_ssp = stocks_forecast_ScP1.copy()
stocks_2024_data_pop_ssp = stocks_2024_data_pop_ssp[stocks_2024_data_pop_ssp['Year'] == 2024]
stocks_2024_data_pop_ssp = stocks_2024_data_pop_ssp[stocks_2024_data_pop_ssp['Sensit'] == 'mean']
stocks_2024_data_pop_ssp = stocks_2024_data_pop_ssp.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
stocks_2024_data_pop_ssp = pd.merge(stocks_2024_data_pop_ssp, corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')
stocks_2024_data_pop_ssp = pd.merge(stocks_2024_data_pop_ssp, input_pop_2024[['ISO3_CODE', 'Pop']], on='ISO3_CODE', how='left')
stocks_2024_data_pop_ssp['Stocks_cap'] = stocks_2024_data_pop_ssp['Stocks'] / stocks_2024_data_pop_ssp['Pop']
stocks_2024_data_pop_ssp['SSP_R12'] = stocks_2024_data_pop_ssp['SSP_R12'].str.replace('R12_', '')
median_stocks_cap = stocks_2024_data_pop_ssp.groupby('SSP_R12')['Stocks_cap'].median().reset_index()
sorted_ssp = median_stocks_cap.sort_values(by='Stocks_cap', ascending=False)['SSP_R12'].tolist()
stocks_2024_data_pop_ssp['SSP_R12'] = pd.Categorical(stocks_2024_data_pop_ssp['SSP_R12'], categories=sorted_ssp, ordered=True)
new_palette = {key.replace('R12_', ''): value for key, value in col_ssp.items()}

plt.figure(figsize=(12, 6))

gs = gridspec.GridSpec(1, 3, width_ratios=[1, 2, 0])

ax1 = plt.subplot(gs[0:1, 0:1])
sns.boxplot(x='region_code', y='Stocks_cap', data=stocks_2024_data_pop_inc, order=ord_inc, palette=col_inc)
ax1.set_ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
ax1.set_title('b) Stocks per income region', fontsize=font_size_norm + 4)
ax1.tick_params(axis='both', labelsize=font_size_norm + 2)
ax1.set_ylim(0, 300)
ax1.grid(axis='y', linestyle='--')
ax1.set_xlabel('')

ax2 = plt.subplot(gs[0:1, 1:3])
sns.boxplot(x='SSP_R12', y='Stocks_cap', data=stocks_2024_data_pop_ssp, order=sorted_ssp, palette="gray")  # Set to black and white
ax2.set_ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
ax2.set_title('c) Stocks per SSP region', fontsize=font_size_norm + 4)
ax2.tick_params(axis='both', labelsize=font_size_norm + 2)
ax2.set_ylim(0, 300)
ax2.grid(axis='y', linestyle='--')
ax2.set_xlabel('')

plt.tight_layout(rect=[0, 0, 1, 0.96])
output_folder = 'output/figures/analysis'
plt.savefig(f'{output_folder}/global_mobility_stocks_cap_multiplot.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total road-based infrastructure stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df[df['Type'].isin(['Motorway', 'Primary', 'Secondary', 'Tertiary', 'Local', 'Tracks','Road bridges and tunnels', 'Parking', 'Fueling infrastructure'])]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()
for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
plt.title('Global road-based infrastructure stocks', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(150, 1400)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_road.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total rail-based infrastructure stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df[df['Type'].isin(['Railway', 'Railway bridges and tunnels', 'Subway', 'Tram and other', 'Railway stations'])]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()
for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
plt.title('Global rail-based infrastructure stocks', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_rail.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Material flows
#%%%%% Total flows

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_total'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_total').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()

for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
plt.title('Global mobility infrastructure flows', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(0, 75)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_flows_total.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total flows (cumulative)

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_total'].sum().groupby(level=['Scenario', 'Sensit']).cumsum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_total').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()

for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Cumulative material flows (Gt)', fontsize=font_size_norm)
plt.title('Global mobility infrastructure flows', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(0, 1800)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_flows_total_cum.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Expansion flows 

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_exp'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_exp').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()

for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
plt.title('Global mobility infrastructure expansion flows', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(0, 50)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_flows_exp.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Maintenance/replacement flows 

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_maint'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_maint').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()

for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

plt.figure(figsize=(fig_width, fig_height))

for scenario in scenarios_to_plot:
    
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
plt.title('Global mobility infrastructure maintenance/replacement flows', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_flows_maint.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Disaggregated (mean only)
#%%%%% Stocks by material

def aggr_stocks_global_mat(df):
    
    global_mat_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
    global_mat_stocks = global_mat_stocks[global_mat_stocks['Sensit'] == 'mean']
    global_mat_stocks = global_mat_stocks.groupby(['Year', 'Material'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Material', aggfunc='sum', fill_value=0)
    global_mat_stocks = global_mat_stocks.reindex(columns=ord_mat)
    
    return global_mat_stocks

def plot_stocks_global_mat(global_mat_stocks, df_name, output_folder='output/figures/stocks_mat'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_mat_stocks.index
    materials = global_mat_stocks.columns
    by_material = global_mat_stocks.T.values / 1e9  # Convert to Gt

    col_mat_list = [col_mat[material] for material in materials]

    plt.figure(figsize=(fig_width, fig_height))
    plt.stackplot(years, by_material, labels=materials, colors=col_mat_list, alpha=0.8)

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)  
    plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm, title_fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 1100) 

    filename = os.path.join(output_folder, f"{df_name}_mat.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_mat_stocks_p = aggr_stocks_global_mat(stocks_forecast_p)
        plot_stocks_global_mat(global_mat_stocks_p, scenario_name)
        
#%%%%% Stocks by infrastructure type               
        
def aggr_stocks_global_typ(df):
    
    global_typ_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
    global_typ_stocks = global_typ_stocks[global_typ_stocks['Sensit'] == 'mean']
    global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type', aggfunc='sum', fill_value=0)
    global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ) / 1e9  # Convert to Gt
    
    return global_typ_stocks

def plot_stocks_global_typ(global_typ_stocks, df_name, output_folder='output/figures/stocks_typ'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_typ_stocks.index
    types = global_typ_stocks.columns
    by_type = global_typ_stocks.T.values

    col_typ_list = [col_typ[type_] for type_ in types]

    plt.figure(figsize=(fig_width, fig_height))
    plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm) 
    plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 1100)

    filename = os.path.join(output_folder, f"{df_name}_typ.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
        plot_stocks_global_typ(global_typ_stocks_p, scenario_name) 
        
# Filter

def aggr_stocks_global_typ(df):
    
    global_typ_stocks = df[df['ISO3_CODE'] == 'CAN']
    global_typ_stocks = df[df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
    global_typ_stocks = global_typ_stocks[global_typ_stocks['Sensit'] == 'mean']
    global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type', aggfunc='sum', fill_value=0)
    global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ) / 1e9  # Convert to Gt
    
    return global_typ_stocks

def plot_stocks_global_typ(global_typ_stocks, df_name, output_folder='output/figures/stocks_typ/filter'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_typ_stocks.index
    types = global_typ_stocks.columns
    by_type = global_typ_stocks.T.values

    col_typ_list = [col_typ[type_] for type_ in types]

    plt.figure(figsize=(fig_width, fig_height))
    plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm) 
    plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 1100)

    filename = os.path.join(output_folder, f"{df_name}_typ_filt.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
        plot_stocks_global_typ(global_typ_stocks_p, scenario_name) 
        
#%%%%% Stocks by income region

def aggr_stocks_global_inc(df):
    
    global_inc_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
    global_inc_stocks = global_inc_stocks[global_inc_stocks['Sensit'] == 'mean']
    global_inc_stocks = global_inc_stocks[['Year', 'Stocks', 'region_code']]
    global_inc_stocks = global_inc_stocks.groupby(['Year', 'region_code'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='region_code', aggfunc='sum', fill_value=0)
    global_inc_stocks = global_inc_stocks.reindex(columns=ord_inc) / 1e9  # Convert to Gt
    
    return global_inc_stocks

def plot_stocks_global_inc(global_inc_stocks, df_name, output_folder='output/figures/stocks_inc'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_inc_stocks.index
    income = global_inc_stocks.columns
    by_income = global_inc_stocks.T.values

    col_inc_list = [col_inc[region_code] for region_code in income]

    plt.figure(figsize=(fig_width, fig_height))
    plt.stackplot(years, by_income, labels=income, colors=col_inc_list, alpha=0.8)

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
    plt.legend(title='Income level', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm, title_fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 1100)

    filename = os.path.join(output_folder, f"{df_name}_inc.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_inc_stocks_p = aggr_stocks_global_inc(stocks_forecast_p)
        plot_stocks_global_inc(global_inc_stocks_p, scenario_name)

#%%%%%% Stocks by income region (ScP1+ScP2)

def aggr_stocks_global_inc(df):
    
    global_inc_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
    global_inc_stocks = global_inc_stocks[global_inc_stocks['Sensit'] == 'mean']
    global_inc_stocks = pd.merge(global_inc_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
    global_inc_stocks = global_inc_stocks[['Year', 'Stocks', 'region_code']]
    global_inc_stocks = global_inc_stocks.groupby(['Year', 'region_code'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='region_code', aggfunc='sum', fill_value=0)
    global_inc_stocks = global_inc_stocks.reindex(columns=ord_inc) / 1e9  # Convert to Gt
    return global_inc_stocks

def plot_stocks_global_inc(global_inc_stocks_ScP2, global_inc_stocks_ScP1, output_folder='output/figures/stocks_inc'):
    
    scenario_code = 'ScP1_2'
    
    years = global_inc_stocks_ScP2.index
    income = global_inc_stocks_ScP2.columns
    by_income_ScP2 = global_inc_stocks_ScP2.T.values
    by_income_ScP1 = global_inc_stocks_ScP1.T.values

    col_inc_list = [col_inc[region_code] for region_code in income]

    plt.figure(figsize=(fig_width, fig_height))
    
    accumulated_ScP2 = np.zeros_like(years, dtype=float)
    for i, income_group in enumerate(income):
        plt.fill_between(years, accumulated_ScP2, accumulated_ScP2 + by_income_ScP2[i], 
                          color=col_inc_list[i], alpha=0.8, label=income_group)
        accumulated_ScP2 += by_income_ScP2[i]

    accumulated_ScP2 = np.zeros_like(years, dtype=float)
    for i, income_group in enumerate(income):
        plt.plot(years, accumulated_ScP2 + by_income_ScP1[i], 
                  color=col_inc_list[i], linestyle='--', linewidth=2.5,
                  marker='o', markersize=4, markerfacecolor='white')
        accumulated_ScP2 += by_income_ScP2[i]

    plt.title('Global mobility infrastructure', fontsize=font_size_norm + 2)  # Main title
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
    handles, labels = plt.gca().get_legend_handles_labels()
    ref_handle = plt.Line2D([0], [0], color='black', linestyle='--', linewidth=2.5)
    handles.append(ref_handle)
    labels.append('REF')
    plt.legend(handles=handles, labels=labels, title='Income level', loc='upper left', fontsize=font_size_norm, title_fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 1100)

    filename = os.path.join(output_folder, f"stocks_forecast_{scenario_code}_inc.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

stocks_forecast_ScP1 = globals().get('stocks_forecast_ScP1', None)
stocks_forecast_ScP2 = globals().get('stocks_forecast_ScP2', None)

if stocks_forecast_ScP1 is not None and stocks_forecast_ScP2 is not None:
    
    global_inc_stocks_ScP1 = aggr_stocks_global_inc(stocks_forecast_ScP1)
    global_inc_stocks_ScP2 = aggr_stocks_global_inc(stocks_forecast_ScP2)
    
    plot_stocks_global_inc(global_inc_stocks_ScP2, global_inc_stocks_ScP1)
    
#%%%%%% Stocks by income region (ScP1+ScP2) + Total stocks per scenario overview 

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
    df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
    df_dict[sensit] = df

for key in df_dict.keys():
    df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

merged_df = df_dict['mean'].copy()

for scenario in scenarios_to_plot:
    
    merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
    merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')


fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(fig_width * 1.3, fig_height))

# Plot (a) on the left subplot (ax1)
for scenario in scenarios_to_plot:
    mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
    low_data = merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
    high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
    merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
    merged_scenario_data['mean'] /= 1e9
    merged_scenario_data['low']  /= 1e9
    merged_scenario_data['high'] /= 1e9
    
    ax1.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
    ax1.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

ax1.set_xlabel('Year', fontsize=font_size_norm)
ax1.set_ylabel('Material stocks (Gt)', fontsize=font_size_norm)
ax1.set_title('Mobility infrastructure stocks per scenario', fontsize=font_size_norm + 4)
ax1.tick_params(axis='both', which='major', labelsize=font_size_norm)
ax1.legend(loc='upper left', fontsize=font_size_norm)
ax1.grid(True)
ax1.set_ylim(0, 1550)

# Add label "a" to the left of the title
ax1.text(-0.1, 1.05, 'a)', transform=ax1.transAxes, fontsize=font_size_norm + 4, 
          verticalalignment='top', horizontalalignment='right')

# Plot (b) on the right subplot (ax2)
years = global_inc_stocks_ScP2.index
income = global_inc_stocks_ScP2.columns
by_income_ScP2 = global_inc_stocks_ScP2.T.values
by_income_ScP1 = global_inc_stocks_ScP1.T.values

col_inc_list = [col_inc[region_code] for region_code in income]

accumulated_ScP2 = np.zeros_like(years, dtype=float)

for i, income_group in enumerate(income):
    ax2.fill_between(years, accumulated_ScP2, accumulated_ScP2 + by_income_ScP2[i], 
                      color=col_inc_list[i], alpha=0.8, label=income_group)
    accumulated_ScP2 += by_income_ScP2[i]

accumulated_ScP2 = np.zeros_like(years, dtype=float)

for i, income_group in enumerate(income):
    ax2.plot(years, accumulated_ScP2 + by_income_ScP1[i], 
              color=col_inc_list[i], linestyle='--', linewidth=2.5,
              marker='o', markersize=4, markerfacecolor='white')
    accumulated_ScP2 += by_income_ScP2[i]

ax2.set_title('Decent stock convergence scenario', fontsize=font_size_norm + 4)
ax2.set_xlabel('Year', fontsize=font_size_norm)
ax2.set_ylabel('Material stocks (Gt)', fontsize=font_size_norm)
handles, labels = ax2.get_legend_handles_labels()
ref_handle = plt.Line2D([0], [0], color='black', linestyle='--', linewidth=2.5)
handles.append(ref_handle)
labels.append('REF')
ax2.legend(handles=handles, labels=labels, title='Income level', loc='upper left', fontsize=font_size_norm, title_fontsize=font_size_norm)
ax2.set_xticks(years[::5])
ax2.set_xticklabels(years[::5], fontsize=font_size_norm)
ax2.tick_params(axis='both', which='major', labelsize=font_size_norm)
ax2.grid(True)
ax2.set_ylim(0, 1100)

# Add label "b" to the left of the title
ax2.text(-0.1, 1.05, 'b)', transform=ax2.transAxes, fontsize=font_size_norm + 4, 
          verticalalignment='top', horizontalalignment='right')

# Save and show the plot
output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_multiplot.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Stocks by geographical region
#%%%%%% Stacked

def aggr_stocks_global_ssp(df):
    
    global_ssp_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023])]
    global_ssp_stocks = global_ssp_stocks[global_ssp_stocks['Sensit'] == 'mean']
    global_ssp_stocks = pd.merge(global_ssp_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
    global_ssp_stocks = global_ssp_stocks[['Year', 'Stocks', 'SSP_R12']]
    global_ssp_stocks = global_ssp_stocks.groupby(['Year', 'SSP_R12'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='SSP_R12', aggfunc='sum', fill_value=0)
    global_ssp_stocks = global_ssp_stocks.reindex(columns=ord_ssp) / 1e9  # Convert to Gt
    return global_ssp_stocks

def plot_stocks_global_ssp(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_ssp_stocks.index
    ssp = global_ssp_stocks.columns
    by_ssp = global_ssp_stocks.T.values

    col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

    plt.figure(figsize=(fig_width, fig_height))
    plt.stackplot(years, by_ssp, labels=ssp, colors=col_ssp_list, alpha=0.8)

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
    plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 1100)

    filename = os.path.join(output_folder, f"{df_name}_ssp.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
        plot_stocks_global_ssp(global_ssp_stocks_p, scenario_name)
          
#%%%%%% Line chart

def plot_stocks_global_ssp_line(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp_line'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_ssp_stocks.index
    ssp = global_ssp_stocks.columns
    by_ssp = global_ssp_stocks.T.values

    col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

    plt.figure(figsize=(fig_width, fig_height))
    
    for i, ssp_region in enumerate(ssp):
        
        plt.plot(years, by_ssp[i], label=ssp_region, color=col_ssp_list[i], linewidth=2)  # Bolder lines
        plt.scatter(years, by_ssp[i], color=col_ssp_list[i], s=20)  # Dots for yearly values

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
    plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
    plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)
    plt.ylim(0, 250)

    filename = os.path.join(output_folder, f"{df_name}_inc_line.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None: 
        
        global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
        plot_stocks_global_ssp_line(global_ssp_stocks_p, scenario_name)
             
#%%%%%% Line chart (indexed)  
        
def plot_stocks_global_ssp_line(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp_line_index'):
    
    scenario_code = df_name.split('_')[-1]
    subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
    years = global_ssp_stocks.index
    ssp = global_ssp_stocks.columns
    by_ssp = global_ssp_stocks.T.values

    idx_2020 = list(years).index(2024)
    
    indexed_by_ssp = by_ssp / by_ssp[:, idx_2020][:, None]

    col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

    plt.figure(figsize=(fig_width, fig_height))
    
    for i, ssp_region in enumerate(ssp):
        
        plt.plot(years, indexed_by_ssp[i], label=ssp_region, color=col_ssp_list[i], linewidth=2)  # Bolder lines
        plt.scatter(years, indexed_by_ssp[i], color=col_ssp_list[i], s=20)  # Dots for yearly values

    plt.title(subtitle, fontsize=font_size_norm)
    plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    plt.xlabel('Year', fontsize=font_size_norm)
    plt.ylabel('Indexed material stocks (relative to 2024)', fontsize=font_size_norm)
    plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
    
    # Change the x-ticks to the specific years ending in 5 and 0
    target_ticks = [2025, 2030, 2035, 2040, 2045, 2050, 2055, 2060]
    plt.xticks(ticks=target_ticks, labels=target_ticks, fontsize=font_size_norm)
    
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)

    filename = os.path.join(output_folder, f"{df_name}_inc_line_index.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
        plot_stocks_global_ssp_line(global_ssp_stocks_p, scenario_name)
       
#%%%% Analytical figures        
#%%%%% Country bars 

stocks_filtered = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]
stocks_summary = stocks_filtered.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
stocks_summary = stocks_summary.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

stocks_pivot = stocks_summary.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()
stocks_pivot.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060']
stocks_pivot = stocks_pivot.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
stocks_pivot['Percentage_Change'] = ((stocks_pivot['Stocks_2060'] - stocks_pivot['Stocks_2024']) / stocks_pivot['Stocks_2024']) * 100

stocks_pivot['Absolute_Change'] = stocks_pivot['Stocks_2060'] - stocks_pivot['Stocks_2024']
top_countries = stocks_pivot.nlargest(20, 'Absolute_Change') # Set number of countries listed

averages = stocks_pivot.groupby('region_code')['Percentage_Change'].mean()
hi_avg =   averages.get('HI', 0)
umi_avg =  averages.get('UMI', 0)
lmi_avg =  averages.get('LMI', 0)
li_avg =   averages.get('LI', 0)

stocks_pivot_filtered = stocks_pivot[stocks_pivot['Percentage_Change'] >= 800]

def plot_multiplot(width=16, height=8):
    fig, axs = plt.subplots(1, 2, figsize=(width, height), sharey=False)

    fig.suptitle('Change in material stocks from 2024 to 2060 per country (top 25)', fontsize=font_size_norm+10, y=1.01, fontweight='bold')
    fig.text(0.5, 0.97, 'under decent stock convergence', ha='center', va='top', fontsize=font_size_norm+10)

    if not stocks_pivot_filtered.empty:
        
        sns.barplot(
            data=stocks_pivot_filtered.sort_values(by='Percentage_Change', ascending=False),
            x='ISO3_CODE',
            y='Percentage_Change',
            hue='region_code',
            palette=col_inc,
            dodge=False,
            ax=axs[0])

        axs[0].axhline(y=hi_avg, color=col_inc['HI'], linestyle='--', linewidth=1.5)
        axs[0].axhline(y=umi_avg, color=col_inc['UMI'], linestyle='--', linewidth=1.5)
        axs[0].axhline(y=lmi_avg, color=col_inc['LMI'], linestyle='--', linewidth=1.5)
        axs[0].axhline(y=li_avg, color=col_inc['LI'], linestyle='--', linewidth=1.5)
        axs[0].set_title('a) Percentage change', fontsize=font_size_norm+4)
        axs[0].set_ylabel('Percentage change (%)', fontsize=font_size_norm+2)
        axs[0].set_xlabel('Country', fontsize=font_size_norm+2)
        axs[0].tick_params(axis='x', rotation=90, labelsize=font_size_norm)
        axs[0].tick_params(axis='y', labelsize=font_size_norm+2)
        axs[0].grid(True, which='both', linestyle='--', linewidth=0.7)
        axs[0].legend_.remove()
    
    else:
        axs[0].text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

    sns.barplot(
        data=top_countries.sort_values(by='Absolute_Change', ascending=False),
        x='ISO3_CODE',
        y='Absolute_Change',
        hue='region_code',
        palette=col_inc,
        dodge=False,
        ax=axs[1])

    axs[1].set_title('b) Absolute', fontsize=font_size_norm+4)
    axs[1].set_ylabel('Absolute material added (Gt)', fontsize=font_size_norm+2)
    axs[1].set_xlabel('Country', fontsize=font_size_norm+2)
    axs[1].tick_params(axis='x', rotation=90, labelsize=font_size_norm)
    axs[1].tick_params(axis='y', labelsize=font_size_norm+2)
    axs[1].grid(True, which='both', linestyle='--', linewidth=0.7)

    def format_gigatons(x, pos):
        return f'{x * 1e-9:.0f}'

    axs[1].yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

    handles, labels = axs[1].get_legend_handles_labels()
    order = ['HI', 'UMI', 'LMI', 'LI']
    sorted_handles_labels = sorted(zip(handles, labels), key=lambda x: order.index(x[1]))
    handles, labels = zip(*sorted_handles_labels)
    axs[1].legend(handles=handles, labels=labels, title='', fontsize=14, loc='upper right')

    plt.tight_layout()  

    output_folder = 'output/figures/analysis'
    plt.savefig(f'{output_folder}/global_mobility_stocks_multiplot.svg', format='svg', bbox_inches='tight')
    plt.show()

plot_multiplot(width=16, height=6.5)

#%%%%% Lorenz curve (stocks per capita)

stocks_forecast_comb_aggr = stocks_forecast_comb.copy()
stocks_forecast_comb_aggr = stocks_forecast_comb_aggr.groupby(['ISO3_CODE', 'Year', 'Scenario'])['Stocks'].sum().reset_index()
stocks_forecast_comb_aggr = stocks_forecast_comb_aggr.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
stocks_forecast_comb_aggr = stocks_forecast_comb_aggr.dropna(subset=['Pop'])

def compute_gini(stocks_data):
    
    # Calculate shares
    stocks_data['Share_Stocks'] = stocks_data['Stocks'] / stocks_data['Stocks'].sum()
    stocks_data['Share_Pop'] = stocks_data['Pop'] / stocks_data['Pop'].sum()
    stocks_data['Percap'] = stocks_data['Share_Stocks'] / stocks_data['Share_Pop']
    stocks_data = stocks_data.sort_values(by='Percap', ascending=True)

    # Cumulative shares
    stocks_data['cumShare_Stocks'] = stocks_data['Share_Stocks'].cumsum()
    stocks_data['cumShare_Pop'] = stocks_data['Share_Pop'].cumsum()

    # Gini calculation
    stocks_data['prev_cumShare_Pop'] = stocks_data['cumShare_Pop'].shift(1)
    stocks_data['prev_cumShare_Stocks'] = stocks_data['cumShare_Stocks'].shift(1)
    stocks_data['area_under_eq'] = (stocks_data['cumShare_Pop'] - stocks_data['prev_cumShare_Pop']) * \
                                    (stocks_data['cumShare_Stocks'] + stocks_data['prev_cumShare_Stocks']) * 0.5
    stocks_data['area_under_eq'] = stocks_data['area_under_eq'].fillna(0)
    stocks_data.drop(columns=['prev_cumShare_Pop', 'prev_cumShare_Stocks'], inplace=True)
    gini = 1 - 2 * stocks_data['area_under_eq'].sum()
    
    return stocks_data, gini  

def process_data(year, scenario):
    
    data = stocks_forecast_comb_aggr[((stocks_forecast_comb_aggr['Year'] == year) & 
                                      (stocks_forecast_comb_aggr['Scenario'] == scenario))]
    data = data[['ISO3_CODE', 'Stocks', 'Pop']]
    
    return compute_gini(data)

lorenz_ScP1_2024, gini_ScP1_2024 = process_data(2024, 'ScP1')
lorenz_ScP1_2060, gini_ScP1_2060 = process_data(2060, 'ScP1')
lorenz_ScP2_2060, gini_ScP2_2060 = process_data(2060, 'ScP2')


plt.figure(figsize=(8, 8))

plt.plot(lorenz_ScP1_2024['cumShare_Pop'], lorenz_ScP1_2024['cumShare_Stocks'], 
          label=f'2024 - Reference (Gini: {gini_ScP1_2024:.2f})', color='black', linewidth=3)
plt.plot(lorenz_ScP1_2060['cumShare_Pop'], lorenz_ScP1_2060['cumShare_Stocks'], 
          label=f'2060 - Reference (Gini: {gini_ScP1_2060:.2f})', color='#43A1D3', linewidth=3)
plt.plot(lorenz_ScP2_2060['cumShare_Pop'], lorenz_ScP2_2060['cumShare_Stocks'], 
          label=f'2060 - Stock convergence (Gini: {gini_ScP2_2060:.2f})', color='#FF982F', linewidth=3)

plt.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=2)

plt.xlabel('Cumulative share of population (%)', fontsize=15)
plt.ylabel('Cumulative share of material stocks (%)', fontsize=15)
plt.title('Lorenz curve for material stocks and population', fontsize=18)
plt.tick_params(axis='both', labelsize=15)
plt.legend(fontsize=15)
plt.grid(True)

output_folder = 'output/figures/analysis'
plt.savefig(f'{output_folder}/global_mobility_stocks_lorenz_curve.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Combined

# Run code for lorenz curve and country bars above first

def plot_combined_multiplot_flipped_full_height(width=20, height=12):
    
    fig = plt.figure(figsize=(width, height))
    gs = fig.add_gridspec(2, 2, width_ratios=[2, 1], height_ratios=[1, 1])  

    title_fontsize = 26
    axis_fontsize = 24
    tick_fontsize = 24
    legend_fontsize = 24
    label_fontsize = 24

    ax_lorenz = fig.add_subplot(gs[:, 0])
    ax_lorenz.plot(lorenz_ScP1_2024['cumShare_Pop'], lorenz_ScP1_2024['cumShare_Stocks'], label=f'2024 - REFERENCE    (Gini: {gini_ScP1_2024:.2f})', color='black', linewidth=5)
    ax_lorenz.plot(lorenz_ScP1_2060['cumShare_Pop'], lorenz_ScP1_2060['cumShare_Stocks'], label=f'2060 - REFERENCE    (Gini: {gini_ScP1_2060:.2f})', color='#43A1D3', linewidth=5)
    ax_lorenz.plot(lorenz_ScP2_2060['cumShare_Pop'], lorenz_ScP2_2060['cumShare_Stocks'], label=f'2060 - STOCK_CONV (Gini: {gini_ScP2_2060:.2f})', color='#FF982F', linewidth=5)
    ax_lorenz.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=3)

    ax_lorenz.set_xlabel('Cumulative share of population (%)', fontsize=axis_fontsize)
    ax_lorenz.set_ylabel('Cumulative share of material stocks (%)', fontsize=axis_fontsize)
    ax_lorenz.set_title('a) Lorenz curve of material stocks', fontsize=title_fontsize)
    ax_lorenz.tick_params(axis='both', labelsize=tick_fontsize)
    ax_lorenz.legend(fontsize=legend_fontsize)
    ax_lorenz.grid(True)

    ax_lorenz.set_aspect('equal', 'box')
    
    ax_lorenz.xaxis.set_major_locator(ticker.MultipleLocator(0.25))  # Set x-axis ticks in steps of 0.25
    ax_lorenz.yaxis.set_major_locator(ticker.MultipleLocator(0.25))  # Set y-axis ticks in steps of 0.25

    ax_bar1 = fig.add_subplot(gs[0, 1])
    
    if not stocks_pivot_filtered.empty:
        
        sns.barplot(
            data=stocks_pivot_filtered.sort_values(by='Percentage_Change', ascending=False),
            x='ISO3_CODE',
            y='Percentage_Change',
            hue='region_code',
            palette=col_inc,
            dodge=False,
            ax=ax_bar1)
        
        ax_bar1.axhline(y=hi_avg, color=col_inc['HI'], linewidth=4)  
        ax_bar1.axhline(y=umi_avg, color=col_inc['UMI'], linewidth=4)  
        ax_bar1.axhline(y=lmi_avg, color=col_inc['LMI'], linewidth=4)  
        ax_bar1.axhline(y=li_avg, color=col_inc['LI'], linewidth=4)  
        ax_bar1.set_title('b) Percentage country-level stock change', fontsize=title_fontsize)
        ax_bar1.set_ylabel('Percentage change (%)', fontsize=axis_fontsize)
        ax_bar1.set_xlabel('')
        ax_bar1.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
        ax_bar1.tick_params(axis='y', labelsize=tick_fontsize)
        ax_bar1.grid(True, which='both', linestyle='--', linewidth=0.7)
        ax_bar1.legend_.remove()
        
    else:
        ax_bar1.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

    ax_bar2 = fig.add_subplot(gs[1, 1])
    sns.barplot(
        data=top_countries.sort_values(by='Absolute_Change', ascending=False),
        x='ISO3_CODE',
        y='Absolute_Change',
        hue='region_code',
        palette=col_inc,
        dodge=False,
        ax=ax_bar2)
    
    ax_bar2.set_title('c) Absolute country-level stock change', fontsize=title_fontsize)
    ax_bar2.set_ylabel('Absolute material added (Gt)', fontsize=axis_fontsize)
    ax_bar2.set_xlabel('')
    ax_bar2.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
    ax_bar2.tick_params(axis='y', labelsize=tick_fontsize)
    ax_bar2.grid(True, which='both', linestyle='--', linewidth=0.7)

    def format_gigatons(x, pos):
        return f'{x * 1e-9:.0f}'

    ax_bar1.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar2.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar2.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    

    handles, labels = ax_bar2.get_legend_handles_labels()
    order = ['HI', 'UMI', 'LMI', 'LI']
    sorted_handles_labels = sorted(zip(handles, labels), key=lambda x: order.index(x[1]))
    handles, labels = zip(*sorted_handles_labels)
    ax_bar2.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')

    plt.tight_layout(rect=[0, 0, 0.9, 1])

    output_folder = 'output/figures/analysis'
    plt.savefig(f'{output_folder}/combined_mobility_stocks_and_lorenz_curve_flipped_full_height.svg', format='svg', bbox_inches='tight')
    plt.show()

plot_combined_multiplot_flipped_full_height(width=25, height=12)

#%%%% World map

map_data = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
map_data = map_data[map_data['Year'] == 2024]
map_data = map_data[map_data['Scenario'] == 'ScP1']
map_data = map_data.merge(corresp_types[['Type_new', 'Type_main']], left_on='Type', right_on='Type_new', how='left')
map_data = map_data.groupby(['ISO3_CODE', 'Scenario', 'Year', 'Type_main'])[['Stocks']].sum().reset_index()

map_data.to_excel("output/figures/stocks_map/SP_R12_pie_chart_data.xlsx", index=False)

import geopandas as gpd

world = gpd.read_file("input/Analysis/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")

world.loc[world["ADM0_A3"] == "SSD", "SSP_R12"] = "R12_MEA"
world = world[world["ADM0_A3"] != "ATA"]
world["SSP_R12"].fillna("R12_MEA", inplace=True)

fig, ax = plt.subplots(1, 1, figsize=(12, 8))
world.plot(column="SSP_R12", color=world["SSP_R12"].map(col_ssp), legend=True, ax=ax, edgecolor='grey')
ax.set_axis_off()

output_folder = 'output/figures/stocks_map'
plt.savefig(f'{output_folder}/world_map_2024_ScP1.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Cumulative emissions

data_emissions = pd.read_excel(os.path.join(main_path, 'output/MESSAGEix-Materials/MESSAGEix Emissions v3/Emissions_world_v3.xlsx'), sheet_name='Summary',usecols='A:AP', skiprows=89, nrows=15) # MESSAGEix-Materials emissiosn output

data_emissions.drop(columns=[col for col in data_emissions.columns if str(col) in ['2020', '2021', '2022', '2023']], inplace=True)

scenarios = data_emissions["Scenario"].unique()

data_emissions.iloc[:, 1:] = data_emissions.iloc[:, 1:] / 1000  

plt.figure(figsize=(9, 6.5))

for scenario in scenarios:
    
    subset = data_emissions[data_emissions["Scenario"] == scenario]
    line_width = 2.5 if scenario in ["REFERENCE"] else 1.2 
    
    plt.plot(subset.columns[1:], subset.iloc[0, 1:], 
             label=scenario, 
             color=col_scen.get(scenario, "black"), 
             linestyle=linetype_scen.get(scenario, "-"),
             linewidth=line_width)
    
plt.axhline(y=25, color='black', linestyle='-', linewidth=1)
plt.text(x=subset.columns[-25], y=25.6, s='10% of 1.5°C budget', color='black', fontsize=10)
plt.text(x=subset.columns[-25], y=23.7, s='2.1% of 2.0°C budget', color='black', fontsize=10)


plt.ylabel("Cumulative embodied emissions (GtCO2)")
plt.title("Cumulative embodied emissions in global mobility infrastructure")
plt.legend(fontsize=9)
plt.grid(True)

output_folder = 'output/figures/analysis'
plt.savefig(f'{output_folder}/Fig_5.svg', format='svg', bbox_inches='tight')
plt.show()













#%%% Data filter

# Scenario-specific filter

# Region
zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
zfilt = zfilt[zfilt['ISO3_CODE'] == 'R12_SAS']
zfilt = zfilt[zfilt['Scenario'] == 'ScP2']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
print(zfilt)

# Material
zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
zfilt = zfilt[zfilt['Material'] == 'iron_steel']
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt.groupby(['Material', 'Scenario', 'Year', 'Type'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
print(zfilt)

# Type
zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
zfilt = zfilt[zfilt['Type'].isin(['Charging_station'])]
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt.groupby(['Scenario', 'Year', 'Type'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
print(zfilt)

# Scneario comparison filter

zfilt = stocks_forecast_comb[stocks_forecast_comb['Sensit'] == 'mean']
zfilt = zfilt[zfilt['ISO3_CODE'] == 'IND']
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt[zfilt['Type'] == 'rail_railway']
zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
print(zfilt)

# Scneario comparison filter (per capita)

input_pop_2024 = input_pop[input_pop['Year'] == 2024]
input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

zfilt = stocks_forecast_comb[stocks_forecast_comb['Type'] == 'rail_railway']
zfilt = zfilt[zfilt['ISO3_CODE'] == 'USA']
zfilt = zfilt[zfilt['Year'] == 2060]
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt[zfilt['Sensit'] == 'mean']
zfilt = zfilt.groupby(['ISO3_CODE', 'Type', 'Sensit', 'Year'])[['Stocks']].sum().reset_index()
zfilt = pd.merge(zfilt, input_pop_2060, on=['ISO3_CODE', 'Year'], how='inner')
zfilt['Stocks_cap'] = zfilt['Stocks'] / zfilt['Pop_2060'] 
print(zfilt)

# Top 10 countries with most change in material stocks (2024-2060)

zfilt_2024 = stocks_forecast_comb[(stocks_forecast_comb['Year'] == 2024) & (stocks_forecast_comb['Scenario'] == 'ScP2')]
zfilt_2060 = stocks_forecast_comb[(stocks_forecast_comb['Year'] == 2060) & (stocks_forecast_comb['Scenario'] == 'ScP2')]
stocks_2024 = zfilt_2024.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
stocks_2060 = zfilt_2060.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
stocks_comparison = pd.merge(stocks_2024, stocks_2060, on=['ISO3_CODE', 'Scenario'], suffixes=('_2024', '_2060'))
stocks_comparison['Stock_Change_Gt'] = (stocks_comparison['Stocks_2060'] - stocks_comparison['Stocks_2024']) / 1e9
stocks_comparison['Unit'] = 'Gt'
stocks_comparison_sorted = stocks_comparison.sort_values(by='Stock_Change_Gt', ascending=False)
top_10_countries = stocks_comparison_sorted[['ISO3_CODE', 'Scenario', 'Stocks_2024', 'Stocks_2060', 'Stock_Change_Gt', 'Unit']].head(10)
print(top_10_countries)

# Total stocks and flows in 2024

rslt_global_total_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
rslt_global_total_2024 = rslt_global_total_2024[rslt_global_total_2024['Year'] == 2024]
rslt_global_total_2024 = rslt_global_total_2024.groupby(['Scenario', 'Year', 'Sensit'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_total_2024.to_excel('output/data/filter/rslt_global_total_2024.xlsx', index=False)

# Stocks and flows per material in 2024

rslt_global_mat_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
rslt_global_mat_2024 = rslt_global_mat_2024[rslt_global_mat_2024['Year'] == 2024]
rslt_global_mat_2024 = rslt_global_mat_2024.groupby(['Scenario', 'Year', 'Sensit', 'Material'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_mat_2024.to_excel('output/data/filter/rslt_global_mat_2024.xlsx', index=False)

# Stocks and flows per type in 2024

rslt_global_type_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
rslt_global_type_2024 = rslt_global_type_2024[rslt_global_type_2024['Year'] == 2024]
rslt_global_type_2024 = rslt_global_type_2024.groupby(['Scenario', 'Year', 'Sensit', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_type_2024.to_excel('output/data/filter/rslt_global_type_2024.xlsx', index=False)

# Stocks and flows per income region in 2024

rslt_global_region_2024 = stocks_forecast_ScP1[stocks_forecast_ScP1['Year'] == 2024]
rslt_global_region_2024 = pd.merge(rslt_global_region_2024, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2024 = rslt_global_region_2024.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2024.to_excel('output/data/filter/rslt_global_region_2024.xlsx', index=False)

# Stocks and flows per material in 2060

rslt_global_mat_2060 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Year'] == 2060]
rslt_global_mat_2060 = rslt_global_mat_2060.groupby(['Scenario', 'Year', 'Sensit', 'Material'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_mat_2060.to_excel('output/data/filter/rslt_global_mat_2060.xlsx', index=False)

# Stocks and flows per type in 2060

rslt_global_type_2060 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Year'] == 2060]
rslt_global_type_2060 = rslt_global_type_2060.groupby(['Scenario', 'Year', 'Sensit', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_type_2060.to_excel('output/data/filter/rslt_global_type_2060.xlsx', index=False)

# Stocks and flows per income region in 2060 

rslt_global_region_2060_ScP1 = stocks_forecast_ScP1[stocks_forecast_ScP1['Year'] == 2060]
rslt_global_region_2060_ScP1 = pd.merge(rslt_global_region_2060_ScP1, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP1 = rslt_global_region_2060_ScP1.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP1['Scenario'] = 'ScP1'

rslt_global_region_2060_ScP2 = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'] == 2060]
rslt_global_region_2060_ScP2 = pd.merge(rslt_global_region_2060_ScP2, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP2 = rslt_global_region_2060_ScP2.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP2['Scenario'] = 'ScP2'

rslt_global_region_2060_ScP3 = stocks_forecast_ScP3[stocks_forecast_ScP3['Year'] == 2060]
rslt_global_region_2060_ScP3 = pd.merge(rslt_global_region_2060_ScP3, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP3 = rslt_global_region_2060_ScP3.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP3['Scenario'] = 'ScP3'

rslt_global_region_2060_ScP4 = stocks_forecast_ScP4[stocks_forecast_ScP4['Year'] == 2060]
rslt_global_region_2060_ScP4 = pd.merge(rslt_global_region_2060_ScP4, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP4 = rslt_global_region_2060_ScP4.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP4['Scenario'] = 'ScP4'

rslt_global_region_2060_ScP5 = stocks_forecast_ScP5[stocks_forecast_ScP5['Year'] == 2060]
rslt_global_region_2060_ScP5 = pd.merge(rslt_global_region_2060_ScP5, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP5 = rslt_global_region_2060_ScP5.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP5['Scenario'] = 'ScP'

rslt_global_region_2060_ScP6 = stocks_forecast_ScP6[stocks_forecast_ScP6['Year'] == 2060]
rslt_global_region_2060_ScP6 = pd.merge(rslt_global_region_2060_ScP6, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP6 = rslt_global_region_2060_ScP6.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP6['Scenario'] = 'ScP6'

rslt_global_region_2060_ScP7 = stocks_forecast_ScP7[stocks_forecast_ScP7['Year'] == 2060]
rslt_global_region_2060_ScP7 = pd.merge(rslt_global_region_2060_ScP7, corresp_regions, on=['ISO3_CODE'], how='inner')
rslt_global_region_2060_ScP7 = rslt_global_region_2060_ScP7.groupby(['Year', 'Sensit', 'region_code'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
rslt_global_region_2060_ScP7['Scenario'] = 'ScP7'

rslt_global_region_2060_all = pd.concat([rslt_global_region_2060_ScP1, rslt_global_region_2060_ScP2, rslt_global_region_2060_ScP3, rslt_global_region_2060_ScP4, rslt_global_region_2060_ScP5, rslt_global_region_2060_ScP6, rslt_global_region_2060_ScP7], ignore_index=True)
rslt_global_region_2060_all.to_excel('output/data/filter/rslt_global_region_2060.xlsx', index=False)

# Dataframe comparison

# # Select the relevant columns for comparison
# columns_to_compare = ['ISO3_CODE', 'Type', 'Material', 'Variable', 'Sensit']
# # Create a unique identifier for each row in both dataframes
# df1['unique_combination'] = df1[columns_to_compare].astype(str).agg('_'.join, axis=1)
# df2['unique_combination'] = df2[columns_to_compare].astype(str).agg('_'.join, axis=1)
# # Find the unique combinations in each dataframe
# unique_in_df1 = set(df1['unique_combination'])
# unique_in_df2 = set(df2['unique_combination'])
# # Identify combinations only in ScP2 or only in ScP3
# only_in_df1 = unique_in_df1 - unique_in_df1
# only_in_df2 = unique_in_df2 - unique_in_df2
# # Filter the original dataframes to get the full details of these rows
# rows_only_in_df1 = df1[df1['unique_combination'].isin(only_in_df1)]
# rows_only_in_df2 = df2[df2['unique_combination'].isin(only_in_df2)]  

#%% Clean-up and notes
#%%% Clean-up
# Delete redundant intermediate variables

variables_to_keep = { 'corresp_regions',
                      'scenarios_overview_stocks',
                      'scenarios_overview_stocks_roads',
                      'scenarios_overview_stocks_rail',
                      'scenarios_overview_flows',
                      'scenarios_overview_flows_exp',
                      'scenarios_overview_flows_maint',
                      'stocks_forecast_comb',
                      'stocks_forecast_comb_ssp',
                      'stocks_forecast_MESSAGE',
                      'stocks_forecast_ScP1', 
                      'stocks_forecast_ScP2',
                      'stocks_forecast_ScP3',
                      'stocks_forecast_ScP4',
                      'stocks_forecast_ScP5',
                      'stocks_forecast_ScP6',
                      'stocks_forecast_ScP7'}

current_globals = globals().copy()

for var_name in current_globals:
    if var_name not in variables_to_keep and var_name not in {'__name__', '__doc__', '__builtins__'}:
        del globals()[var_name]

#%%% Notes

# Wish-list 
## Sc4: Also check why for some regions, such as Mongolia, where there should be a net incease in rail (check sc VKM), there is a slight reduction (e.g., RCPA)
## Sc5: Prospective stocks in 2060 are set (If set to zero, we would have active demolition) - check
## Sc5: Reduction threshold is 2025 levels (no absolute reduction in parking stocks): Can be changed to active demolition - check if viable
## Sc7: Add further detail: use global growth factor reported by IEA (iea.org/reports/global-ev-outlook-2024/outlook-for-electric-vehicle-charging-infrastructure)
## Smoothen flows in forecast of reference (smooth ITF data using polynomial 2nd degree trends)
## Back-of-the-envelope add emissions of traffic and construction (incl. transport) based on LCA factors?
## Guardrails, road markings and roads signs currently not implementable because we use areas, not length > conversion from areas to length not possible because of overlap of areas

# Limitations
## Sc3: Pop density: Low because national 2024 stocks aggregated across bins mostly lower than national 2060 stocks (currently, if lower, ref 2060 are used): issue is that convergence occurs within a year (2024) as no bins are available for 2060 (consequently, ref 2060 will almost always be higher) - leave out for now?
## Sc4: If OECD-ITF data is availably at country-level, then modal shifts can be modelled properly; currently only change in shares of stocks per type in total stocks can be depicted
## Sc5: Assumes a standard incraese in lifetime due to reduced traffic volume
## Sc5: Roads are first reduced due to lower traffic volume, so lifetime increase should not be necessary because traffic remains the same on existing roads (limitation due to using vkm for forecasting road stocks)
## Currently, only global MI factors are varied for uncertainty (national factors not varied)
## Check ScP7 and 8 too low for visualisation in stocks -> check if relevant for emissions, otherwise leave out

# Paper figures
## System Fig: Update with all connections to MESSAGEix (Materials: Emissions, Transport: vkm forecast + e-vehicles shares)
## Fig 1: Current stocks: Map of current stock per country + Scatterplot (showint all bins with populaton density (cap/km2) on x-axis and stocks (t/cap/km2) on y axis (likely log))
## Fig 2: Future stocks (lines) + Boxplots (current boxplots per region with decent stock convergence scenario boxplots in background (overlay))
## Fig 3: Disaggregation: types / stocks (materials)
## Fig 4: Material flows + emissions: Ref, Stock convergence, Ref + all demand, Rail shift + all demand-side measures (MR, CS, FPO)  + supply-side measures

# Literature to cite:
## Funke et al. 2019 How much charging infrastructure do electric vehicles need? A review of the evidence and international comparison
## Next steps: additional asphalt technologies https://www.sciencedirect.com/science/article/abs/pii/S0921344924006700