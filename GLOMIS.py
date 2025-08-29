# !/usr/bin/env python3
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
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import matplotlib.gridspec as gridspec
import glob
import seaborn as sns
import geopandas as gpd
from matplotlib.colors import LinearSegmentedColormap
from scipy.optimize import curve_fit
from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.utils.dataframe import dataframe_to_rows

#%% Input

main_path = os.getcwd() 

# Correspondence 

corresp_types =   pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='types') # Correspondence table for types 
corresp_regions = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='regions') # Correspondence table for regions 
    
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

####################################################################################################################################################################################
####################################################################################################################################################################################

#%% Data inputs 
#%%% Inventory data 

input_OSM_areas_mean =        pd.read_parquet(os.path.join(main_path, 'input/OSM_inputs/global_mobility_infrastructure_by_region.parquet'), engine='pyarrow') # OpenStreetMaps areas 
input_invent_runways =        pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/runways.xlsx'), sheet_name='runways') # OurAirports inventory data 

total_area = input_OSM_areas_mean['area'].sum() # Unit: m2
total_area

#%%%% OSM areas and stocks

materials_drop = ['paint'] # Filter out materials that are currently have an MI of 0 across all infrastructure types
material_columns = input_OSM_areas_mean.columns[input_OSM_areas_mean.columns.get_loc("iron_steel"):input_OSM_areas_mean.columns.get_loc("plastic")+1]

invent_OSM_stocks_raw = pd.melt(input_OSM_areas_mean,id_vars=['country', 'category', 'area'], value_vars=material_columns, var_name='Material', value_name='Stocks')
invent_OSM_stocks_raw = invent_OSM_stocks_raw.rename(columns={'country': 'ISO3_CODE', 'category': 'Type', 'area': 'Area'})
invent_OSM_stocks_raw = invent_OSM_stocks_raw.groupby(['ISO3_CODE', 'Type', 'Material'], as_index=False).agg({'Area': 'sum','Stocks': 'sum',})
invent_OSM_stocks_raw['Area_low'] =  invent_OSM_stocks_raw['Area']
invent_OSM_stocks_raw['Area_high'] = invent_OSM_stocks_raw['Area']   
invent_OSM_stocks_raw = invent_OSM_stocks_raw[~invent_OSM_stocks_raw['Material'].isin(materials_drop)]

#%%%% Main model parameters 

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
input_widths['width_low'] =  input_widths[['width_low', 'width']].apply(lambda row:  max(row['width_low'],  0.7 * row['width']), axis=1) # Lower limit to uncertainty: 70% of mean
input_widths['width_high'] = input_widths[['width_high', 'width']].apply(lambda row: min(row['width_high'], 1.3 * row['width']), axis=1) # Upper limit to uncertainty: 130% of mean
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
input_MI['MI_low'] =  input_MI[['MI_low', 'MI']].apply(lambda row:  max(row['MI_low'],  0.7 * row['MI']), axis=1) # Lower limit to uncertainty: 70% of mean
input_MI['MI_high'] = input_MI[['MI_high', 'MI']].apply(lambda row: min(row['MI_high'], 1.3 * row['MI']), axis=1) # Upper limit to uncertainty: 130% of mean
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

#%%%% Additional data inputs 

# Runway data 

input_runways_codes =   pd.read_csv(os.path.join(main_path, 'input/GLOMIS_runways/airport-codes.csv'), sep=';', usecols=['ident', 'iso_country']).rename(columns={'ident':'airport_ident'}).rename(columns={'iso_country':'ISO2'}).merge(corresp_regions[['ISO2', 'ISO3_CODE']], on=['ISO2'], how='inner').drop(columns=['ISO2'])
input_runways_surface = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/runways.xlsx'), sheet_name='pavement_types')

# Mobility projections (vkm)

input_vkm_mess = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis (MESSAGEix-Transport #952).xlsx')) # MESSAGEix-Transport data
input_vkm_mess = input_vkm_mess[['region', 'variable', 'year', 'output_']]
input_vkm_mess = input_vkm_mess.rename(columns={'output_': 'Vkm'})
input_vkm_mess = input_vkm_mess.rename(columns={'year': 'Year'})
input_vkm_mess = input_vkm_mess[input_vkm_mess['region'] != 'R12_GLB']

input_vkm_mess = input_vkm_mess[(input_vkm_mess['Year'] >= 2020) & (input_vkm_mess['Year'] <= 2060)]

years = range(2020, 2061) # Expand data to all years
all_combinations = pd.MultiIndex.from_product([input_vkm_mess['region'].unique(), input_vkm_mess['variable'].unique(), years], names=['region', 'variable', 'Year'])
expanded_df = pd.DataFrame(index=all_combinations).reset_index()

input_vkm_mess = pd.merge(expanded_df, input_vkm_mess, how='left', on=['region', 'variable', 'Year'])
input_vkm_mess['Vkm'] = input_vkm_mess['Vkm'].interpolate() # Linear interpolation of missing years
input_vkm_mess = input_vkm_mess.sort_values(by=['region', 'variable', 'Year']).reset_index(drop=True)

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

# Human development index (HDI) 

input_HDI = pd.read_excel(os.path.join(main_path, 'input/additional/HDR23-24_Statistical_Annex_HDI_Table.xlsx'), sheet_name='Input') # 2022 Human development index per country (https://hdr.undp.org/data-center/human-development-index#/indicies/HDI, accessed: 07.03.2025)

invent_OSM_stocks_raw_sum = invent_OSM_stocks_raw.groupby(['ISO3_CODE'])[['Area', 'Stocks']].sum().reset_index()
input_HDI = pd.merge(input_HDI, invent_OSM_stocks_raw_sum, on=['ISO3_CODE'], how='left')

input_pop_2024 = input_pop[input_pop["Year"] == 2024]
input_HDI = pd.merge(input_HDI, input_pop_2024, on=['ISO3_CODE'], how='left')
input_HDI['Area_cap'] = input_HDI['Area'] / input_HDI['Pop']
input_HDI['Stocks_cap'] = input_HDI['Stocks'] / input_HDI['Pop']
input_HDI = input_HDI.dropna(subset=['Area_cap'])

# Correlation of HDI and total stocks and total area of mobility infrastructure 

def logarithmic(x, a, b, c):
    return a * np.log(b * x + 1) + c

def plot_correlation(x_data, y_data, xlabel, ylabel, title, hdi_target=0.8): # Defined as high level (https://hdr.undp.org/data-center/human-development-index#/indicies/HDI)
    popt, _ = curve_fit(logarithmic, x_data, y_data)  # Fit the logarithmic model
    y_pred = logarithmic(x_data, *popt)

    ss_total = np.sum((y_data - np.mean(y_data))**2)  # Calculate R^2
    ss_residual = np.sum((y_data - y_pred)**2)
    r_squared = 1 - (ss_residual / ss_total)
    
    x_value = (np.exp((hdi_target - popt[2]) / popt[0]) - 1) / popt[1]  # Compute x-value for HDI target

    hdi_window = 0.08
    mask = (input_HDI["HDI"] >= hdi_target - hdi_window) & (input_HDI["HDI"] <= hdi_target + hdi_window)
    subset = input_HDI[mask]
    average_area_cap_near_hdi_target = subset["Area_cap"].mean()
    
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(x_data, y_data, color='black', alpha=0.3)
    ax.plot(np.linspace(x_data.min(), x_data.max(), 200), 
            logarithmic(np.linspace(x_data.min(), x_data.max(), 200), *popt), 
            color='black', linewidth=2)

    for i, row in input_HDI.iterrows():
        ax.text(row[x_data.name], row["HDI"], row["ISO3_CODE"], fontsize=8, ha='right')

    ax.plot(average_area_cap_near_hdi_target, hdi_target, marker='^', color='red', markersize=10)

    equation = f"$y = {popt[0]:.2f} \cdot \log({popt[1]:.2f} \cdot x + 1) + {popt[2]:.2f}$"
    r_squared_text = f"$R^2 = {r_squared:.4f}$"
    ax.text(0.95, 0.05, equation, transform=ax.transAxes, fontsize=12, ha='right', va='bottom', color='black')
    ax.text(0.95, 0.01, r_squared_text, transform=ax.transAxes, fontsize=12, ha='right', va='bottom', color='black')

    if xlabel == "Stocks per capita [t/cap]":
        label = f"Stocks per capita at HDI = {hdi_target}: {x_value:.2f}"
        threshold_value = x_value
        label_color = 'black'
    elif xlabel == "Area per capita [m2/cap]":
        label = f"Average area per capita near HDI = {hdi_target}: {average_area_cap_near_hdi_target:.2f}"
        threshold_value = average_area_cap_near_hdi_target
        label_color = 'red'
    
    ax.text(0.95, 0.15, label, transform=ax.transAxes, fontsize=12, ha='right', va='bottom', color=label_color)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    
    return threshold_value, fig  

conv_threshold_area, fig = plot_correlation(input_HDI["Area_cap"], input_HDI["HDI"], "Area per capita [m2/cap]", "HDI", "Correlation of HDI and total infrastructure area")
conv_threshold_area
fig.savefig('output/figures/analysis/correlation_area_HDI.svg', format="svg")

# UN bitumen production data

undata_bitumen = pd.read_csv('input/additional/UNdata_Export_20250515_091812108.csv') # 2022 data, kt/a
undata_bitumen = undata_bitumen[undata_bitumen['Commodity - Transaction'] == 'Bitumen - Final consumption']
undata_bitumen = undata_bitumen[['Country or Area', 'Quantity']].rename(columns={'Quantity': 'UN_Data'})
undata_bitumen['Country or Area'] = undata_bitumen['Country or Area'].astype(str)

corresp_regions_UN = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='UN_regions') 
corresp_regions_UN['Country or Area'] = corresp_regions_UN['Country or Area'].astype(str)

undata_bitumen =  pd.merge(undata_bitumen, corresp_regions_UN[['Country or Area', 'ISO3_CODE']], on=['Country or Area'], how='inner')
undata_bitumen =  pd.merge(undata_bitumen, corresp_regions[['ISO3_CODE', 'region_code', 'SSP_R12']], on=['ISO3_CODE'], how='inner')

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
invent_runways_stocks['MI_low'] =  invent_runways_stocks['MI'] # No uncertainty for runway MI
invent_runways_stocks['MI_high'] = invent_runways_stocks['MI'] # No uncertainty for runway MI
invent_runways_stocks['Stocks'] =      invent_runways_stocks['Area'] * invent_runways_stocks['MI']      # Calculate material stocks; stocks unit: metric tons
invent_runways_stocks['Stocks_low'] =  invent_runways_stocks['Area'] * invent_runways_stocks['MI_low']  # Low-estimate stocks
invent_runways_stocks['Stocks_high'] = invent_runways_stocks['Area'] * invent_runways_stocks['MI_high'] # High-estimate stocks
invent_runways_stocks =                invent_runways_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Length', 'Width', 'Region_MI'])
invent_runways_stocks['Area_low'] =    invent_runways_stocks['Area'] # Dummy column
invent_runways_stocks['Area_high'] =   invent_runways_stocks['Area'] # Dummy column

invent_runways_stocks = invent_runways_stocks[invent_runways_stocks['ISO3_CODE'].isin(invent_OSM_stocks_raw['ISO3_CODE'])] # Remove countries not found in OSM data
invent_runways_stocks = invent_runways_stocks.groupby(['ISO3_CODE', 'Type', 'Material']).sum().reset_index()

# %%%% Total stocks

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

stocks_base_vkm_mess.to_parquet('output/data/stocks_base_vkm_mess.parquet', index=False)

stocks_base_vkm_mess_mean = stocks_base_vkm_mess[['ISO3_CODE', 'Type', 'Material', 'Year', 'Area', 'Stocks', 'Vkm']].assign(Sensit='mean').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_mess_low =  stocks_base_vkm_mess[['ISO3_CODE', 'Type', 'Material', 'Year', 'Area_low', 'Stocks_low', 'Vkm']].rename(columns=lambda x: x.replace('_low', '')).assign(Sensit='low').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_mess_high = stocks_base_vkm_mess[['ISO3_CODE', 'Type', 'Material',
                                                  'Year', 'Area_high', 'Stocks_high', 'Vkm']].rename(columns=lambda x: x.replace('_high', '')).assign(Sensit='high').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')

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
# Global convergence to decent stock levels (stock-driven) - area-based

stocks_DSC_calc = stocks_base_vkm_mess.copy()
stocks_DSC_calc = stocks_DSC_calc.loc[:, ['ISO3_CODE', 'Year', 'Type', 'Material', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']]
stocks_DSC_calc = stocks_DSC_calc.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
stocks_DSC_calc = stocks_DSC_calc.assign(**{col: stocks_DSC_calc[col].astype('float32') for col in stocks_DSC_calc.select_dtypes(include=['float64']).columns})

for column in ['Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']:
    stocks_DSC_calc[f'{column}_cap'] = stocks_DSC_calc[column] / stocks_DSC_calc['Pop']

stocks_DSC_calc_total = stocks_DSC_calc.groupby(['ISO3_CODE', 'Year', 'Pop']).agg(
    Area_cap_total =        ('Area_cap',        'sum'),
    Area_low_cap_total =    ('Area_low_cap',    'sum'),
    Area_high_cap_total =   ('Area_high_cap',   'sum'),
    Stocks_cap_total =      ('Stocks_cap',      'sum'),
    Stocks_low_cap_total =  ('Stocks_low_cap',  'sum'),
    Stocks_high_cap_total = ('Stocks_high_cap', 'sum')).reset_index()

stocks_DSC_calc_total = stocks_DSC_calc_total[stocks_DSC_calc_total['Year'] == 2060]

stocks_DSC_calc_shares = stocks_DSC_calc.copy()
stocks_DSC_calc_shares = stocks_DSC_calc_shares[stocks_DSC_calc_shares['Year'] == 2060]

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

stocks_DSC_calc_ty = stocks_DSC_calc_total.copy()
stocks_DSC_calc_ty.loc[stocks_DSC_calc_ty['Area_cap_total'] <= conv_threshold_area, 'Area_cap_total'] = conv_threshold_area # Setting Area_cap to threshold for countries that are below threshold in reference 2060 

columns_to_scale = ['Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Stocks_cap_total', 'Stocks_low_cap_total', 'Stocks_high_cap_total'] 

for col in columns_to_scale:
    stocks_DSC_calc_ty[col] = (stocks_DSC_calc_total[col] / stocks_DSC_calc_total['Area_cap_total']) * stocks_DSC_calc_ty['Area_cap_total'] # Scale Area_cap_total 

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
average_rail_share_top = filtered_df[filtered_df['Type_main'] == 'rail'].nlargest(6, 'Vkm_share')['Vkm_share'].mean() # Average rail vkm share of all regions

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
        rail_share =  sum_shares.loc[iso_code, 'rail']  if 'rail'  in sum_shares.columns else 0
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
        
        vkm_reduct = {'HI':  0.30, 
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
wc_LT_lc = 12   # Standard wearing course lifetime based on average maintenance derived from Hoxha et al. 2021 (lower-class roads)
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


stocks_forecast_comb_aggr = stocks_forecast_comb.copy()  # Mean, aggregated across materials
stocks_forecast_comb_aggr = stocks_forecast_comb_aggr.groupby(['ISO3_CODE', 'Type', 'Scenario', 'Sensit', 'Year'])[['Flows_exp', 'Stocks', 'Flows_maint', 'Flows_total']].sum().reset_index()
stocks_forecast_comb_aggr = stocks_forecast_comb_aggr.drop(columns=['Area'], errors='ignore')

stocks_forecast_comb_aggr.to_parquet('output/data/stocks_forecast_comb_aggr.parquet', index=False)

os.makedirs('output/data', exist_ok=True)

for name, df in stocks_forecast_dict.items():
    df.to_parquet(f'output/data/{name}.parquet', index=False)
    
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

scenario_summary = stocks_forecast_comb_ssp.copy()
scenario_summary = scenario_summary[scenario_summary['Sensit'] == 'mean']
scenario_summary = scenario_summary.groupby(['Scenario', 'Year'])[['Stocks', 'Flows_maint', 'Flows_exp', 'Flows_total']].sum().reset_index()

scenario_summary.to_excel('output/data/scenario_summary.xlsx', index=False)

#%%%% Data extract for MESSAGEix-Materials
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

#%%%% Emissions data from MESSAGEix-Materials

mxm_emissions_scenarios = []

for root, dirs, files in os.walk('input/MESSAGEix-Materials'):
    
    for f in files:
        
        if f.endswith('.csv'):
            file_path = os.path.join(root, f)
            
            try:
                df = pd.read_csv(file_path)
                if 'Unnamed: 0' in df.columns:
                    df = df.drop(columns=['Unnamed: 0'])
                mxm_emissions_scenarios.append(df)
                
            except pd.errors.ParserError:
                pass

mxm_emissions = pd.concat(mxm_emissions_scenarios, ignore_index=True)

year_cols = [col for col in mxm_emissions.columns if str(col).isdigit()]

if '2020' in year_cols:
    
    mxm_emissions = mxm_emissions.drop(columns=['2020'])
    year_cols.remove('2020')

year_cols_int = sorted([int(col) for col in year_cols])

full_years = list(range(min(year_cols_int), max(year_cols_int) + 1))

non_year_cols = [col for col in mxm_emissions.columns if col not in map(str, year_cols_int)]

def interpolate_row(row):
    
    row_years = row[map(str, year_cols_int)]
    interp = row_years.astype(float).reindex(map(str, full_years)).interpolate(axis=0)
    return pd.concat([row[non_year_cols], interp], axis=0)

mxm_emissions = mxm_emissions.apply(interpolate_row, axis=1)
mxm_emissions = mxm_emissions[~mxm_emissions['Unit'].str.contains('Mt/yr', na=False)]
mxm_emissions = mxm_emissions.drop(columns=[col for col in mxm_emissions.columns if col.isdigit() and int(col) > 2060])

scenario_map = { # '_1000f' denotes climate policy (2°C) and emission constraints
    'baseline_DEFAULT_baseline_default_':                   'Reference',            # Reference scenario
    'baseline_DEFAULT_ScP2_default_':                       'StockConv',            # Stock convergence
    'baseline_DEFAULT_ScP3_default_':                       'ShiftToRail',          # Shift to rail
    'baseline_DEFAULT_ScP4_default_':                       'MobReduct',            # Mobility reduction
    'baseline_DEFAULT_ScP5_default_':                       'CarSharing',           # Increased car sharing
    'baseline_DEFAULT_ScP6_default_':                       'FleetElect',           # Fleet electrification
    'baseline_DEFAULT_ScP7_default_':                       'DemandAll',            # All demand-side measures
    
    'baseline_DEFAULT_baseline_fuel_switching_':            'FuelSwitch',           # Reference + fuel switching
    'baseline_DEFAULT_baseline_recycling_':                 'IncrRecycl',           # Reference + increased recycling
    'baseline_DEFAULT_baseline_substitution_':              'Substitute',           # Reference + material substitution
    
    'baseline_DEFAULT_baseline_all__1000f':                 'Supply_Reference',     # Reference scenario + all supply-side measures
    'baseline_DEFAULT_ScP2_all__1000f':                     'Supply_StockConv',     # Stock convergence + all supply-side measures
    'baseline_DEFAULT_ScP3_all__1000f':                     'Supply_ShiftToRail',   # Shift to rail + all supply-side measures
    'baseline_DEFAULT_ScP4_all__1000f':                     'Supply_MobReduct',     # Mobility reduction + all supply-side measures
    'baseline_DEFAULT_ScP5_all__1000f':                     'Supply_CarSharing',    # Increased car sharing + all supply-side measures
    'baseline_DEFAULT_ScP6_all__1000f':                     'Supply_FleetElect',    # Fleet electrification + all supply-side measures
    'baseline_DEFAULT_ScP7_all__1000f':                     'Supply_DemandAll'}     # All demand-side measures + all supply-side measures

mxm_emissions = mxm_emissions[mxm_emissions['Scenario'].isin(scenario_map.keys())].copy()
mxm_emissions['Scenario_short'] = mxm_emissions['Scenario'].map(scenario_map)

cols = list(mxm_emissions.columns)
scenario_idx = cols.index('Scenario')

if 'Scenario_short' in cols:
    cols.remove('Scenario_short')
    
cols.insert(scenario_idx + 1, 'Scenario_short')
mxm_emissions = mxm_emissions[cols]

mxm_emissions = mxm_emissions[mxm_emissions["Region"] != "World"]

year_cols = sorted([col for col in mxm_emissions.columns if col.isdigit()], key=int)
meta_cols = [col for col in mxm_emissions.columns if col not in year_cols]

mxm_emissions_cum = mxm_emissions.copy()
mxm_emissions_cum[year_cols] = mxm_emissions[year_cols].cumsum(axis=1)

def extract_material(v):
    
    s, e = "Emissions|CO2|", "|Infrastructure"
    start = v.find(s)
    return v[start+len(s):v.find(e, start)] if start != -1 and v.find(e, start) != -1 else None

mxm_emissions_cum.insert(mxm_emissions_cum.columns.get_loc('Variable') + 1, 'Material', mxm_emissions_cum['Variable'].apply(extract_material))

mxm_emissions_cum.to_excel('output/data/mxm_emissions_cum.xlsx', index=False)

#%% Analysis
#%%% Visualisation

#%%%% Import dataframes

stocks_forecast_comb_ssp = pd.read_parquet('output/data/stocks_forecast_comb_ssp.parquet') 
stocks_forecast_comb_aggr = pd.read_parquet('output/data/stocks_forecast_comb_aggr.parquet') 
stocks_forecast_ScP1 = pd.read_parquet('output/data/stocks_forecast_ScP1.parquet')
stocks_forecast_ScP2 = pd.read_parquet('output/data/stocks_forecast_ScP2.parquet')
stocks_forecast_ScP3 = pd.read_parquet('output/data/stocks_forecast_ScP3.parquet')
stocks_forecast_ScP4 = pd.read_parquet('output/data/stocks_forecast_ScP4.parquet')
stocks_forecast_ScP5 = pd.read_parquet('output/data/stocks_forecast_ScP5.parquet')
stocks_forecast_ScP6 = pd.read_parquet('output/data/stocks_forecast_ScP6.parquet')
stocks_forecast_ScP7 = pd.read_parquet('output/data/stocks_forecast_ScP7.parquet')
stocks_base_vkm_mess = pd.read_parquet('output/data/stocks_base_vkm_mess.parquet')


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
            'Charging_station':    '#8304FF'}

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
            'HI':       '#387CE1',
            'UMI':      '#2AB957',
            'LMI':      '#FBFBB5',
            'LI':       '#E5695E'}

ord_inc = ['HI', 'UMI', 'LMI', 'LI']

# Geographical regions (SSP)
col_ssp = {
            'R12_PAO':  '#2D77AF',
            'R12_WEU':  '#4393CF',
            'R12_EEU':  '#6DAEE2',
            'R12_NAM':  '#6CAFC0',
            'R12_FSU':  '#4BABA3',
            'R12_LAM':  '#66B695',
            'R12_PAS':  '#60AE48',
            'R12_MEA':  '#B7BB5D',
            'R12_CHN':  '#B79C49',
            'R12_RCPA': '#E19153',
            'R12_AFR':  '#EC8585',
            'R12_SAS':  '#E26767'}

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
              'Reference':              '#0084B9',
              'StockConv':              '#FF9B39',
              'ShiftToRail':            '#38BA55',
              'MobReduct':              '#F25058',
              'CarSharing':             '#66ABC4',
              'FleetElect':             '#60EAEE',
              'DemandAll':              '#B58AD2',
              
              'FuelSwitch':             '#000000',
              'IncrRecycl':             '#555555',
              'Substitute':             '#999999',
              
              'Supply_Reference':       '#0084B9',
              'Supply_StockConv':       '#FF9B39',
              'Supply_ShiftToRail':     '#38BA55',
              'Supply_MobReduct':       '#F25058',
              'Supply_CarSharing':      '#66ABC4',
              'Supply_FleetElect':      '#50B9BC',
              'Supply_DemandAll':       '#B58AD2'}

linetype_scen = {
              'Reference':              '-',
              'StockConv':              '-',
              'ShiftToRail':            '-',
              'MobReduct':              '-',
              'CarSharing':             '-',
              'FleetElect':             '-',
              'DemandAll':              '-',
              
              'FuelSwitch':             '--',
              'Substitute':             '--',
              'IncrRecycl':             '--',
              
              'Supply_Reference':       '--',
              'Supply_StockConv':       '--',
              'Supply_ShiftToRail':     '--',
              'Supply_MobReduct':       '--',
              'Supply_CarSharing':      '--',
              'Supply_FleetElect':      '--',
              'Supply_DemandAll':       '--'}

# Additional figure settings

select_sensit = 'low' # Select sensitivity: low, mean, high

fig_width = 10
fig_height = 6

font_size_norm =  12  # Standard figure font size
font_size_small = 17.5  # Smaller figure font size

sensit_levels = ['low', 'mean', 'high'] # Sensitivities

scenarios_to_plot = ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP7'] # Select which scenarios to show
scenarios_to_plot_all = ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6', 'ScP7'] # All scenarios

scenario_labels = { # Select names for scenarios
    'ScP1': 'Reference',
    'ScP2': 'StockConv',
    'ScP3': 'ShiftToRail',
    'ScP4': 'MobReduct',
    'ScP5': 'CarSharing',
    'ScP6': 'FleetElect',
    'ScP7': 'DemandAll'}

emiss_scn_order = ['Reference', 
                    'StockConv', 
                    'ShiftToRail', 
                    'MobReduct', 
                    'CarSharing', 
                    'FleetElect', 
                    'DemandAll', 
                    'FuelSwitch', 
                    'IncrRecycl', 
                    'Substitute',
                    'Supply_Reference', 
                    'Supply_StockConv', 
                    'Supply_ShiftToRail', 
                    'Supply_MobReduct', 
                    'Supply_CarSharing', 
                    'Supply_FleetElect', 
                    'Supply_DemandAll']

#%%%% Material stocks

#%%%%% Total stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_aggr.copy()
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
plt.ylim(200, 1400)

plt.savefig('output/figures/scenario_comp/global_mobility_stocks_total.svg', format='svg', bbox_inches='tight')
plt.show()

# Small version

plt.figure(figsize=(8, 10.65))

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
plt.xticks([2024, 2030, 2040, 2050, 2060], fontsize=font_size_small)
plt.yticks(fontsize=font_size_small)
plt.legend(loc='upper left', fontsize=font_size_small)
plt.grid(True)
plt.ylim(0, 1400)


plt.savefig('output/figures/analysis/fig_stocks_sc.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_2a = stocks_forecast_comb_aggr.copy()
SI_data_fig_2a = SI_data_fig_2a.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
SI_data_fig_2a = SI_data_fig_2a.pivot_table(index=['Year', 'Scenario'], columns='Sensit', values='Stocks').reset_index()
SI_data_fig_2a = SI_data_fig_2a.rename(columns={'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
SI_data_fig_2a['Scenario'] = SI_data_fig_2a['Scenario'].replace(scenario_labels)
SI_data_fig_2a = SI_data_fig_2a[~SI_data_fig_2a['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_fig_2a = SI_data_fig_2a[['Scenario', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

#%%%%% Total stocks (multiplot: disaggregated by SSP region)

vkm_indexed = input_vkm_mess.copy()
vkm_indexed['region'] = vkm_indexed['region'].str.replace('R12_', '')
vkm_indexed = vkm_indexed[vkm_indexed['variable'] != 'Energy Service|Transportation']
vkm_indexed = vkm_indexed[~vkm_indexed['Year'].isin([2020, 2021, 2022, 2023])]
vkm_indexed = vkm_indexed.groupby(['region', 'Year'])['Vkm'].sum().reset_index()
vkm_indexed = vkm_indexed.pivot(index='Year', columns='region', values='Vkm')
vkm_indexed = vkm_indexed / vkm_indexed.loc[2024]
vkm_indexed = vkm_indexed.reset_index().melt(id_vars='Year', var_name='region', value_name='Vkm_indexed')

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

def plot_region_data(ISO3_CODE, ax, vkm_indexed, remove_y_title=False, show_y_title=False, show_x_labels=False, show_tick_labels=False, remove_x_label=False, plot_vkm_dotted=True): # vkm dotted line: if False, reference vkm is shown as dotted line
    
    merged_df = index_data(df_dict[ISO3_CODE]['mean'], scenarios_to_plot)
    
    for scenario in scenarios_to_plot:
        scenario_data = merged_df[['Year', scenario]].copy()
        ax.plot(scenario_data['Year'], scenario_data[scenario], linewidth=3)
    
    if plot_vkm_dotted:
        vkm_data = vkm_indexed[vkm_indexed['region'] == ISO3_CODE]
        if not vkm_data.empty:
            ax.plot(vkm_data['Year'], vkm_data['Vkm_indexed'], linestyle='--', linewidth=2, color='black')
    
    ax.set_title(f'{ISO3_CODE}', fontsize=font_size_norm + 8)
    
    if show_y_title:
        ax.set_ylabel('Stocks', fontsize=font_size_norm + 7)
    
    ax.tick_params(axis='both', labelsize=font_size_norm + 7)
    ax.grid(True)

    if show_x_labels:
        ax.set_xlabel('Year', fontsize=font_size_norm + 7)
    else:
        ax.set_xlabel('')

    if not show_tick_labels:
        ax.set_xticklabels([])
        ax.set_yticklabels([])

    if remove_x_label:
        ax.set_xlabel('')

    ax.legend().set_visible(False)
    ax.get_legend().set_visible(False)

fig, axs = plt.subplots(4, 3, figsize=(10, 10))
axs = axs.flatten()

for i, ISO3_CODE in enumerate(regions): 
    
    show_y_title = (i % 3 == 0)
    show_x_labels = (i >= 9)
    show_tick_labels = (i >= 9)
    remove_x_label = (i >= 9)
    
    plot_region_data(
        ISO3_CODE,
        axs[i],
        vkm_indexed,
        remove_y_title=(i % 3 != 0),
        show_y_title=show_y_title,
        show_x_labels=show_x_labels,
        show_tick_labels=show_tick_labels,
        remove_x_label=remove_x_label,
        plot_vkm_dotted=False)

    axs[i].yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x:.2f}'))

fig.suptitle('b) Indexed regional material stocks change (2024 = 1)', fontsize=font_size_norm + 10, y=1.01)

plt.tight_layout()
plt.savefig('output/figures/analysis/fig_stocks_sc_SSP_index.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_2b = stocks_forecast_comb_ssp.copy()  
SI_data_fig_2b = SI_data_fig_2b.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
SI_data_fig_2b = SI_data_fig_2b[~SI_data_fig_2b['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_fig_2b = SI_data_fig_2b.pivot_table(index=['ISO3_CODE', 'Scenario', 'Year'], columns='Sensit', values='Stocks').reset_index()
SI_data_fig_2b = SI_data_fig_2b.rename(columns={'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
SI_data_fig_2b['Scenario'] = SI_data_fig_2b['Scenario'].replace(scenario_labels)
SI_data_fig_2b['SSP_region'] = SI_data_fig_2b['ISO3_CODE'].str.replace('R12_', '', regex=False)
SI_data_fig_2b = SI_data_fig_2b.drop(columns='ISO3_CODE')
SI_data_fig_2b = SI_data_fig_2b[['SSP_region', 'Scenario', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

scenario_order = SI_data_fig_2b['Scenario'].astype('category').cat.categories if SI_data_fig_2b['Scenario'].dtype.name == 'category' else SI_data_fig_2b['Scenario'].drop_duplicates().tolist()
SI_data_fig_2b = SI_data_fig_2b.sort_values(by=['SSP_region', 'Scenario', 'Year'])

def index_to_2024(group):
    
    base = group.loc[group['Year'] == 2024, 'Stocks_mean']
    
    if base.empty or base.values[0] == 0:
        group['Stocks_mean_indexed'] = float('nan')
    else:
        group['Stocks_mean_indexed'] = group['Stocks_mean'] / base.values[0]
    return group

SI_data_fig_2b = SI_data_fig_2b.groupby(['SSP_region', 'Scenario'], group_keys=False).apply(index_to_2024)
SI_data_fig_2b['Scenario'] = pd.Categorical(SI_data_fig_2b['Scenario'], categories=scenario_order, ordered=True)
SI_data_fig_2b = SI_data_fig_2b.sort_values(by=['SSP_region', 'Scenario', 'Year'])

#%%%%% Total stocks (multiplot: disaggregated by income region)
 
stocks_forecast_comb_income = stocks_forecast_comb_aggr.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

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
        df_dict[region_code][key] = df_dict[region_code][key][
            ~df_dict[region_code][key]['Year'].isin([2020, 2021, 2022, 2023])]

def index_data(df):
    df = df.copy()
    scenario_cols = [col for col in df.columns if col not in ['Sensit', 'Year']]
    for scenario in scenario_cols:
        base_value = df.loc[df['Year'] == 2024, scenario].values[0]
        df[scenario] = df[scenario] / base_value
    return df

def plot_region_data(region_code, ax, remove_y_title=False):
    merged_df = index_data(df_dict[region_code]['mean'])

    handles, labels = [], []
    for scenario in scenarios_to_plot:
        scenario_data = merged_df[['Year', scenario]].copy()
        label = scenario_labels.get(scenario, scenario)  # Use mapped label or default
        line, = ax.plot(scenario_data['Year'], scenario_data[scenario], linewidth=4, label=label)
        handles.append(line)
        labels.append(label)
    
    ax.set_title(f'{region_code}', fontsize=font_size_norm + 10)
    
    if not remove_y_title:
        ax.set_ylabel('Indexed material stocks (2024=1)', fontsize=font_size_norm + 7)
        
    ax.tick_params(axis='both', labelsize=font_size_norm + 7)
    ax.grid(True)
    ax.set_xlabel('')
    
    yticks = ax.get_yticks()
    if 1 not in yticks:
        yticks = np.append(yticks, 1)
        yticks = np.sort(yticks)
    yticks = yticks[(yticks >= 1) & (yticks <= 8)]
    ax.set_yticks(yticks)
    ax.set_yticklabels([f'{tick:.2f}' for tick in yticks])
    
    ax.legend().set_visible(False)
    return handles, labels

fig, axs = plt.subplots(2, 2, figsize=(14.5, 10))  
axs = axs.flatten()

handles, labels = None, None

for i, region_code in enumerate(['HI', 'UMI', 'LMI', 'LI']):
    remove_y_title = (i % 2 == 1)
    h, l = plot_region_data(region_code, axs[i], remove_y_title=remove_y_title)
    if handles is None:
        handles, labels = h, l

fig.legend(handles, labels, loc='lower center', ncol=len(labels), fontsize=font_size_norm + 7)

plt.tight_layout(rect=[0, 0.05, 1, 1])  
plt.savefig('output/figures/scenario_comp/global_mobility_stocks_total_disagg_income.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total road-based infrastructure stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_aggr.copy()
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
plt.ylim(0, 1200)

plt.savefig('output/figures/scenario_comp/global_mobility_stocks_road.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total rail-based infrastructure stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_aggr.copy()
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
plt.ylim(0, 270)

plt.savefig('output/figures/scenario_comp/global_mobility_stocks_rail.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Material flows
#%%%%% Total flows

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_aggr.copy()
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
plt.ylim(0, 60)

plt.savefig('output/figures/scenario_comp/global_mobility_flows_total.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total flows (cumulative)

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_aggr.copy()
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
plt.ylim(0, 1450)

plt.savefig('output/figures/scenario_comp/global_mobility_flows_total_cum.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Expansion flows 

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_aggr.copy()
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
plt.ylim(0, 40)

plt.savefig('output/figures/scenario_comp/global_mobility_flows_exp.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Maintenance/replacement flows 

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb_ssp.copy()
    df = df[df['Sensit'] == sensit]
    df_maint = df.groupby(['Scenario', 'ISO3_CODE', 'Sensit', 'Year'])['Flows_maint'].sum().groupby(level=['Scenario', 'ISO3_CODE', 'Sensit']).cumsum().reset_index()
    df_exp = df.groupby(['Scenario', 'ISO3_CODE', 'Sensit', 'Year'])['Flows_exp'].sum().groupby(level=['Scenario', 'ISO3_CODE', 'Sensit']).cumsum().reset_index()
    df_combined = pd.merge(df_maint, df_exp, on=['Scenario', 'ISO3_CODE', 'Sensit', 'Year'], how='inner', suffixes=('_maint', '_exp'))
    df_combined = df_combined[df_combined['Year'].isin([2024, 2060])]
    df_dict[sensit] = df_combined

merged_df = df_dict['mean'].copy()
merged_df['Scenario'] = merged_df['Scenario'].map(scenario_labels)

merged_df['ratio'] = merged_df['Flows_maint'] / merged_df['Flows_exp']

global_df = merged_df.groupby(['Scenario', 'Year'], as_index=False)[['Flows_maint', 'Flows_exp']].sum()
global_df['ISO3_CODE'] = 'Global'
global_df['ratio'] = global_df['Flows_maint'] / global_df['Flows_exp']
merged_df = pd.concat([merged_df, global_df], ignore_index=True)

merged_df_2024 = merged_df[merged_df['Year'] == 2024]
pivot_2024 = merged_df_2024.pivot(index='Scenario', columns='ISO3_CODE', values='ratio')

merged_df_2060 = merged_df[merged_df['Year'] == 2060]
pivot_2060 = merged_df_2060.pivot(index='Scenario', columns='ISO3_CODE', values='ratio')

scenario_order = ['Reference', 'StockConv', 'ShiftToRail', 'MobReduct', 'CarSharing', 'FleetElect', 'DemandAll']
iso3_order = ['PAO', 'NAM', 'WEU', 'CHN', 'EEU', 'FSU', 'PAS', 'LAM', 'MEA', 'SAS', 'RCPA', 'AFR', 'Global']

pivot_2024.columns = pivot_2024.columns.str.replace('R12_', '', regex=False)
pivot_2060.columns = pivot_2060.columns.str.replace('R12_', '', regex=False)

pivot_2024 = pivot_2024.reindex(scenario_order)
pivot_2060 = pivot_2060.reindex(scenario_order)

cols_2024 = [col for col in iso3_order if col in pivot_2024.columns]
cols_2060 = [col for col in iso3_order if col in pivot_2060.columns]

pivot_2024 = pivot_2024[cols_2024]
pivot_2060 = pivot_2060[cols_2060]

data_2024 = pivot_2024.values
data_2060 = pivot_2060.values

vmin = min(data_2024.min(), data_2060.min())
vmax = max(data_2024.max(), data_2060.max())

fig = plt.figure(figsize=(20, 10))
gs = gridspec.GridSpec(3, 2, width_ratios=[1, 1], height_ratios=[10, 1, 0.5], hspace=0.02, wspace=0.05)

ax1 = plt.subplot(gs[0, 0])
ax2 = plt.subplot(gs[0, 1])
title_ax = plt.subplot(gs[1, :])
cbar_ax = plt.subplot(gs[2, :])

fig.suptitle("Ratio of maintenance/replacement to expansion flows", fontsize=25, y=0.98)

title_ax.axis('off')

from matplotlib.colors import LinearSegmentedColormap

colors = ["#88CCEE", "#DDCC77", "#CC6677"]
custom_cb_cmap = LinearSegmentedColormap.from_list("custom_cb", colors, N=256)
norm = plt.Normalize(vmin=vmin, vmax=vmax)

def get_text_color(val):
    norm_val = norm(val)
    return 'white' if norm_val > 0.5 else 'black'

def is_global_row(i, pivot):
    return pivot.index[i] in ['Reference', 'StockConv', 'ShiftToRail', 'MobReduct', 'CarSharing', 'FleetElect', 'DemandAll'] and 'Global' in pivot.columns

im1 = ax1.imshow(data_2024, cmap=custom_cb_cmap, vmin=vmin, vmax=vmax)
for i in range(data_2024.shape[0]):
    for j in range(data_2024.shape[1]):
        color = get_text_color(data_2024[i, j])
        weight = 'bold' if pivot_2024.columns[j] == 'Global' else 'normal'
        ax1.text(j, i, f"{data_2024[i, j]:.2f}", ha='center', va='center', color=color, fontsize=16, fontweight=weight)

ax1.set_xticks(np.arange(data_2024.shape[1]))
ax1.set_xticklabels(pivot_2024.columns, rotation=45, ha='center', fontsize=19)
ax1.set_yticks(np.arange(data_2024.shape[0]))
ax1.set_yticklabels(pivot_2024.index, fontsize=19)
ax1.set_title('2024', fontsize=24, pad=12)

im2 = ax2.imshow(data_2060, cmap=custom_cb_cmap, vmin=vmin, vmax=vmax)
for i in range(data_2060.shape[0]):
    for j in range(data_2060.shape[1]):
        color = get_text_color(data_2060[i, j])
        weight = 'bold' if pivot_2060.columns[j] == 'Global' else 'normal'
        ax2.text(j, i, f"{data_2060[i, j]:.2f}", ha='center', va='center', color=color, fontsize=16, fontweight=weight)

ax2.set_xticks(np.arange(data_2060.shape[1]))
ax2.set_xticklabels(pivot_2060.columns, rotation=45, ha='center', fontsize=19)
ax2.set_yticks([])
ax2.set_yticklabels([])
ax2.set_title('2060', fontsize=24, pad=12)

cbar = fig.colorbar(im2, cax=cbar_ax, orientation='horizontal')
cbar.set_label('Stock maintenance/replacment to expansion ratio', fontsize=21)
cbar.ax.tick_params(labelsize=19)

plt.subplots_adjust(top=0.92, bottom=0.25, left=0.08, right=0.95, hspace=0.1)

plt.savefig('output/figures/analysis/fig_global_mobility_flow_ratio.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%% Disaggregated stocks and flows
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
   
#%%%%%% Line chart (indexed)  
        
def plot_stocks_global_ssp_line(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp_index'):
    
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
    
    target_ticks = [2025, 2030, 2035, 2040, 2045, 2050, 2055, 2060]
    plt.xticks(ticks=target_ticks, labels=target_ticks, fontsize=font_size_norm)
    
    plt.yticks(fontsize=font_size_norm)
    plt.grid(True)

    filename = os.path.join(output_folder, f"{df_name}_ssp_index.svg")
    plt.savefig(filename, format='svg', bbox_inches='tight')
    plt.close()

for scenario_suffix in scenarios_to_plot:
    
    scenario_name = f'stocks_forecast_{scenario_suffix}'
    stocks_forecast_p = globals().get(scenario_name, None)
    
    if stocks_forecast_p is not None:
        
        global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
        plot_stocks_global_ssp_line(global_ssp_stocks_p, scenario_name)
       
#%%%% Analytical figures        
#%%%%% Boxplot: t/cap per income level and SSP region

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
boxplot = sns.boxplot(
    x='region_code', y='Stocks_cap', 
    data=stocks_2024_data_pop_inc, 
    order=ord_inc, 
    palette=['gray', 'gray', 'gray', 'gray'],  
    showfliers=False, width=0.6, ax=ax1)

for patch in boxplot.patches:
    patch.set_alpha(0.6)

x_jitter = 0.2  
x_positions = stocks_2024_data_pop_inc['region_code'].cat.codes + np.random.uniform(-x_jitter, x_jitter, size=len(stocks_2024_data_pop_inc))
ax1.scatter(x_positions, stocks_2024_data_pop_inc['Stocks_cap'], color='black', alpha=0.4, edgecolor='k', linewidth=0.5, s=30)

ax1.set_xticks(range(len(ord_inc)))
ax1.set_xticklabels(ord_inc)
ax1.set_ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
ax1.set_title('b) Stocks per income region', fontsize=font_size_norm + 3)
ax1.tick_params(axis='both', labelsize=font_size_norm + 2)
ax1.set_ylim(0, 300)
ax1.grid(axis='y', linestyle='--')
ax1.set_xlabel('')

ax2 = plt.subplot(gs[0:1, 1:3])
boxplot = sns.boxplot(
    x='SSP_R12', y='Stocks_cap', 
    data=stocks_2024_data_pop_ssp, 
    order=sorted_ssp, 
    palette=new_palette,
    showfliers=False, width=0.6, ax=ax2)

for patch in boxplot.patches:
    patch.set_alpha(0.8)

x_jitter = 0.2
x_positions = stocks_2024_data_pop_ssp['SSP_R12'].cat.codes + np.random.uniform(-x_jitter, x_jitter, size=len(stocks_2024_data_pop_ssp))
scatter_colors = stocks_2024_data_pop_ssp['SSP_R12'].map(new_palette)  

ax2.scatter(x_positions, stocks_2024_data_pop_ssp['Stocks_cap'], color=scatter_colors, alpha=0.7, edgecolor='k', linewidth=0.5, s=30)

ax2.set_xticks(range(len(sorted_ssp)))
ax2.set_xticklabels(sorted_ssp)
ax2.set_ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
ax2.set_title('c) Stocks per SSP region', fontsize=font_size_norm + 3)
ax2.tick_params(axis='both', labelsize=font_size_norm + 2)
ax2.set_ylim(0, 300)
ax2.grid(axis='y', linestyle='--')
ax2.set_xlabel('')

plt.tight_layout(rect=[0, 0, 1, 0.96])
plt.savefig('output/figures/analysis/boxplots.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_1bc = stocks_2024_data_pop_inc.copy()
SI_data_fig_1bc = SI_data_fig_1bc.merge(stocks_2024_data_pop_ssp[['ISO3_CODE', 'SSP_R12']], on=['ISO3_CODE'], how='left')
SI_data_fig_1bc = SI_data_fig_1bc.drop(columns=['Year', 'Pop', 'Stocks'])
SI_data_fig_1bc = SI_data_fig_1bc.dropna(subset=['Stocks_cap'])
SI_data_fig_1bc = SI_data_fig_1bc.rename(columns={'ISO3_CODE': 'Country', 'region_code': 'Income_level', 'SSP_R12': 'SSP_region', 'Stocks': 'Stocks_t'})
SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('UMI', 'Upper middle-income', regex=True)
SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('LMI', 'Lower middle-income', regex=True)
SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('HI', 'High-income', regex=True)
SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('LI', 'Low-income', regex=True)
SI_data_fig_1bc = SI_data_fig_1bc[['Country', 'SSP_region', 'Income_level', 'Stocks_cap']]

#%%%%% Lorenz curve with Gini indicators plus country bars (main drivers of change) – Refeference, StockConv, ShiftToRail

# Gini 

stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr.copy()
stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.groupby(['ISO3_CODE', 'Year', 'Scenario'])['Stocks'].sum().reset_index()
stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.dropna(subset=['Pop'])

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
    
    data = stocks_forecast_comb_aggr_sum[((stocks_forecast_comb_aggr_sum['Year'] == year) & (stocks_forecast_comb_aggr_sum['Scenario'] == scenario))]
    data = data[['ISO3_CODE', 'Stocks', 'Pop']]
    
    return compute_gini(data)

lorenz_ScP1_2024, gini_ScP1_2024 = process_data(2024, 'ScP1')
lorenz_ScP1_2060, gini_ScP1_2060 = process_data(2060, 'ScP1')
lorenz_ScP2_2060, gini_ScP2_2060 = process_data(2060, 'ScP2')
lorenz_ScP3_2060, gini_ScP3_2060 = process_data(2060, 'ScP3')

# Country bars ScP2

stocks_filtered_ScP2 = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]
stocks_summary_ScP2 = stocks_filtered_ScP2.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
stocks_summary_ScP2 = stocks_summary_ScP2.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

stocks_pivot_ScP2 = stocks_summary_ScP2.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()
stocks_pivot_ScP2.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060']
stocks_pivot_ScP2 = stocks_pivot_ScP2.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
stocks_pivot_ScP2['Percentage_Change'] = ((stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']) / stocks_pivot_ScP2['Stocks_2024']) * 100

stocks_pivot_ScP2['Absolute_Change'] = stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']
top_countries_ScP2 = stocks_pivot_ScP2.nlargest(20, 'Absolute_Change') 

averages_ScP2 = stocks_pivot_ScP2.groupby('region_code')['Percentage_Change'].mean()
hi_avg_ScP2 =   averages_ScP2.get('HI', 0)
umi_avg_ScP2 =  averages_ScP2.get('UMI', 0)
lmi_avg_ScP2 =  averages_ScP2.get('LMI', 0)
li_avg_ScP2 =   averages_ScP2.get('LI', 0)

stocks_pivot_filtered_ScP2 = stocks_pivot_ScP2[stocks_pivot_ScP2['Percentage_Change'] >= 800]

# Country bars ScP3

stocks_filtered_ScP3 = stocks_forecast_ScP3[stocks_forecast_ScP3['Year'].isin([2024, 2060])]
stocks_summary_ScP3 = stocks_filtered_ScP3.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
stocks_summary_ScP3 = stocks_summary_ScP3.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

stocks_pivot_ScP3 = stocks_summary_ScP3.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()
stocks_pivot_ScP3.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060']
stocks_pivot_ScP3 = stocks_pivot_ScP3.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
stocks_pivot_ScP3['Percentage_Change'] = ((stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']) / stocks_pivot_ScP3['Stocks_2024']) * 100

stocks_pivot_ScP3['Absolute_Change'] = stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']
top_countries_ScP3 = stocks_pivot_ScP3.nlargest(20, 'Absolute_Change') # Set number of countries listed

averages_ScP3 = stocks_pivot_ScP3.groupby('region_code')['Percentage_Change'].mean()
hi_avg_ScP3 =   averages_ScP3.get('HI', 0)
umi_avg_ScP3 =  averages_ScP3.get('UMI', 0)
lmi_avg_ScP3 =  averages_ScP3.get('LMI', 0)
li_avg_ScP3 =   averages_ScP3.get('LI', 0)

stocks_pivot_filtered_ScP3 = stocks_pivot_ScP3[stocks_pivot_ScP3['Percentage_Change'] >= 840]
stocks_pivot_filtered_ScP3

# Plot

def plot_combined_multiplot_flipped_full_height(width=20, height=12):
    
    fig = plt.figure(figsize=(width, height))
    gs = fig.add_gridspec(2, 3, width_ratios=[2.9, 1.4, 1.4], height_ratios=[1, 1])

    title_fontsize  = 26
    axis_fontsize   = 24
    tick_fontsize   = 24
    legend_fontsize = 24
    label_fontsize  = 24

    ax_lorenz = fig.add_subplot(gs[:, 0])
    ax_lorenz.plot(lorenz_ScP1_2024['cumShare_Pop'], lorenz_ScP1_2024['cumShare_Stocks'], label=f'2024 - Reference (Gini: {gini_ScP1_2024:.2f})', color='black', linewidth=5)
    ax_lorenz.plot(lorenz_ScP1_2060['cumShare_Pop'], lorenz_ScP1_2060['cumShare_Stocks'], label=f'2060 - Reference (Gini: {gini_ScP1_2060:.2f})', color='#43A1D3', linewidth=5)
    ax_lorenz.plot(lorenz_ScP2_2060['cumShare_Pop'], lorenz_ScP2_2060['cumShare_Stocks'], label=f'2060 - StockConv (Gini: {gini_ScP2_2060:.2f})', color='#FF982F', linewidth=5)
    ax_lorenz.plot(lorenz_ScP3_2060['cumShare_Pop'], lorenz_ScP3_2060['cumShare_Stocks'], label=f'2060 - ShiftToRail (Gini: {gini_ScP3_2060:.2f})', color='#2BA02B', linewidth=5)
    ax_lorenz.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=3)

    ax_lorenz.set_xlabel('Cumulative share of population (%)', fontsize=axis_fontsize)
    ax_lorenz.set_ylabel('Cumulative share of material stocks (%)', fontsize=axis_fontsize)
    ax_lorenz.set_title('a) Lorenz curve of material stocks', fontsize=title_fontsize)
    ax_lorenz.tick_params(axis='both', labelsize=tick_fontsize)
    ax_lorenz.legend(fontsize=legend_fontsize)
    ax_lorenz.grid(True)
    ax_lorenz.set_aspect('equal', 'box')
    
    ax_lorenz.xaxis.set_major_locator(ticker.MultipleLocator(0.25))
    ax_lorenz.yaxis.set_major_locator(ticker.MultipleLocator(0.25))

    ax_bar1 = fig.add_subplot(gs[0, 1])
    
    if not stocks_pivot_filtered_ScP2.empty:
        
        bar1 = sns.barplot(
            data=stocks_pivot_filtered_ScP2.sort_values(by='Percentage_Change', ascending=False),
            x='ISO3_CODE',
            y='Percentage_Change',
            hue='region_code',
            palette=col_inc,
            dodge=False,
            ax=ax_bar1,
            width=1)
        
        for patch in bar1.patches:
            patch.set_edgecolor('black')
            patch.set_linewidth(0.5)

        ax_bar1.axhline(y=hi_avg_ScP2, color=col_inc['HI'], linewidth=4)  
        ax_bar1.axhline(y=hi_avg_ScP2 + 0.5, color='black', linewidth=1)  

        ax_bar1.axhline(y=umi_avg_ScP2, color=col_inc['UMI'], linewidth=4)  
        ax_bar1.axhline(y=umi_avg_ScP2 + 0.5, color='black', linewidth=1)  

        ax_bar1.axhline(y=lmi_avg_ScP2, color=col_inc['LMI'], linewidth=4)  
        ax_bar1.axhline(y=lmi_avg_ScP2 + 0.5, color='black', linewidth=1)  

        ax_bar1.axhline(y=li_avg_ScP2, color=col_inc['LI'], linewidth=4)  
        ax_bar1.axhline(y=li_avg_ScP2 + 0.5, color='black', linewidth=1)  
        
        ax_bar1.set_title('b) Percentage change (StockConv)', fontsize=title_fontsize)
        ax_bar1.set_ylabel('Percentage change (%)', fontsize=axis_fontsize)
        ax_bar1.set_xlabel('')
        ax_bar1.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
        ax_bar1.tick_params(axis='y', labelsize=tick_fontsize)
        ax_bar1.grid(True, which='both', linestyle='--', linewidth=0.7)
        ax_bar1.legend_.remove()
        
    else:
        ax_bar1.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

    ax_bar2 = fig.add_subplot(gs[1, 1])
    
    bar2 = sns.barplot(
        data=top_countries_ScP2.sort_values(by='Absolute_Change', ascending=False),
        x='ISO3_CODE',
        y='Absolute_Change',
        hue='region_code',
        palette=col_inc,
        dodge=False,
        ax=ax_bar2,
        width=1)

    for patch in bar2.patches:
        patch.set_edgecolor('black')
        patch.set_linewidth(0.5)
    
    ax_bar2.set_title('c) Absolute change (StockConv)', fontsize=title_fontsize)
    ax_bar2.set_ylabel('Material added (Gt)', fontsize=axis_fontsize)
    ax_bar2.set_xlabel('')
    ax_bar2.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
    ax_bar2.tick_params(axis='y', labelsize=tick_fontsize)
    ax_bar2.grid(True, which='both', linestyle='--', linewidth=0.7)
    
    handles, labels = ax_bar2.get_legend_handles_labels()
    order = ['HI', 'UMI', 'LMI', 'LI']
    sorted_handles_labels = sorted(zip(handles, labels), key=lambda x: order.index(x[1]))
    handles, labels = zip(*sorted_handles_labels)
    ax_bar2.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')

    ax_bar3 = fig.add_subplot(gs[0, 2])
    
    if not stocks_pivot_filtered_ScP3.empty:
        
        bar3 = sns.barplot(
            data=stocks_pivot_filtered_ScP3.sort_values(by='Percentage_Change', ascending=False),
            x='ISO3_CODE',
            y='Percentage_Change',
            hue='region_code',
            palette=col_inc,
            dodge=False,
            ax=ax_bar3,
            width=1)
        
        for patch in bar3.patches:
            patch.set_edgecolor('black')
            patch.set_linewidth(0.5)

        ax_bar3.axhline(y=hi_avg_ScP3, color=col_inc['HI'], linewidth=4)  
        ax_bar3.axhline(y=hi_avg_ScP3 + 0.5, color='black', linewidth=1)  

        ax_bar3.axhline(y=umi_avg_ScP3, color=col_inc['UMI'], linewidth=4)  
        ax_bar3.axhline(y=umi_avg_ScP3 + 0.5, color='black', linewidth=1)  

        ax_bar3.axhline(y=lmi_avg_ScP3, color=col_inc['LMI'], linewidth=4)  
        ax_bar3.axhline(y=lmi_avg_ScP3 + 0.5, color='black', linewidth=1)  

        ax_bar3.axhline(y=li_avg_ScP3, color=col_inc['LI'], linewidth=4)  
        ax_bar3.axhline(y=li_avg_ScP3 + 0.5, color='black', linewidth=1)  
        
        ax_bar3.set_title('d) Percentage change (ShiftToRail)', fontsize=title_fontsize)
        ax_bar3.set_ylabel('Percentage change (%)', fontsize=axis_fontsize)
        ax_bar3.set_xlabel('')
        ax_bar3.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
        ax_bar3.tick_params(axis='y', labelsize=tick_fontsize)
        ax_bar3.grid(True, which='both', linestyle='--', linewidth=0.7)
        ax_bar3.legend_.remove()
        
    else:
        ax_bar3.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

    ax_bar4 = fig.add_subplot(gs[1, 2])
    
    bar4 = sns.barplot(
        data=top_countries_ScP3.sort_values(by='Absolute_Change', ascending=False),
        x='ISO3_CODE',
        y='Absolute_Change',
        hue='region_code',
        palette=col_inc,
        dodge=False,
        ax=ax_bar4,
        width=1)

    for patch in bar4.patches:
        patch.set_edgecolor('black')
        patch.set_linewidth(0.5)
    
    ax_bar4.set_title('e) Absolute change (ShiftToRail)', fontsize=title_fontsize)
    ax_bar4.set_ylabel('Material added (Gt)', fontsize=axis_fontsize)
    ax_bar4.set_xlabel('')
    ax_bar4.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
    ax_bar4.tick_params(axis='y', labelsize=tick_fontsize)
    ax_bar4.grid(True, which='both', linestyle='--', linewidth=0.7)

    def format_gigatons(x, pos):
        return f'{x * 1e-9:.0f}'

    ax_bar1.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar2.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar2.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    
    ax_bar3.set_ylim(ax_bar1.get_ylim()) 
    ax_bar4.set_ylim(ax_bar2.get_ylim()) 

    ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar3.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

    ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    
    handles, labels = ax_bar4.get_legend_handles_labels()
    sorted_handles_labels = sorted(zip(handles, labels), key=lambda x: order.index(x[1]))
    handles, labels = zip(*sorted_handles_labels)
    ax_bar4.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')
    ax_bar4.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')

    plt.tight_layout(rect=[0, 0, 0.9, 1])

    plt.savefig('output/figures/analysis/lorenz_country_bars.svg', format='svg', bbox_inches='tight')
    plt.show()

plot_combined_multiplot_flipped_full_height(width=27.5, height=12)

#%%%%% Lorenz curve with Gini indicators plus SSP region bars (main drivers of change) – Refeference, StockConv, ShiftToRail

# Gini 

stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr.copy()
stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.groupby(['ISO3_CODE', 'Year', 'Scenario'])['Stocks'].sum().reset_index()
stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.dropna(subset=['Pop'])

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
    
    data = stocks_forecast_comb_aggr_sum[((stocks_forecast_comb_aggr_sum['Year'] == year) & (stocks_forecast_comb_aggr_sum['Scenario'] == scenario))]
    data = data[['ISO3_CODE', 'Stocks', 'Pop']]
    
    return compute_gini(data)

lorenz_ScP1_2024, gini_ScP1_2024 = process_data(2024, 'ScP1')
lorenz_ScP1_2060, gini_ScP1_2060 = process_data(2060, 'ScP1')
lorenz_ScP2_2060, gini_ScP2_2060 = process_data(2060, 'ScP2')
lorenz_ScP3_2060, gini_ScP3_2060 = process_data(2060, 'ScP3')

# Country bars ScP2

spatial_resolution = 'SSP_R12' # Select country (ISO3_CODE) or regional (SSP_R12) resolution

stocks_filtered_ScP2 = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]
stocks_filtered_ScP2 = stocks_filtered_ScP2.merge(corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')

stocks_summary_ScP2 = stocks_filtered_ScP2.groupby([spatial_resolution, 'Year'])['Stocks'].sum().reset_index() 

stocks_summary_ScP2_inc = stocks_filtered_ScP2.groupby(['region_code', 'Year'])['Stocks'].sum().reset_index()

stocks_pivot_ScP2 = stocks_summary_ScP2.pivot(index=spatial_resolution, columns='Year', values='Stocks').reset_index()
stocks_pivot_ScP2.columns = [spatial_resolution, 'Stocks_2024', 'Stocks_2060']
stocks_pivot_ScP2['Percentage_Change'] = ((stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']) / stocks_pivot_ScP2['Stocks_2024']) * 100

stocks_pivot_ScP2_inc = stocks_summary_ScP2_inc.pivot(index='region_code', columns='Year', values='Stocks').reset_index()
stocks_pivot_ScP2_inc.columns = ['region_code', 'Stocks_2024', 'Stocks_2060']
stocks_pivot_ScP2_inc['Percentage_Change'] = ((stocks_pivot_ScP2_inc['Stocks_2060'] - stocks_pivot_ScP2_inc['Stocks_2024']) / stocks_pivot_ScP2_inc['Stocks_2024']) * 100

stocks_pivot_ScP2['Absolute_Change'] = stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']
top_countries_ScP2 = stocks_pivot_ScP2.nlargest(12, 'Absolute_Change') 
top_countries_ScP2

averages_ScP2 = stocks_pivot_ScP2_inc.groupby('region_code')['Percentage_Change'].mean()
hi_avg_ScP2 =   averages_ScP2.get('HI', 0)
umi_avg_ScP2 =  averages_ScP2.get('UMI', 0)
lmi_avg_ScP2 =  averages_ScP2.get('LMI', 0)
li_avg_ScP2 =   averages_ScP2.get('LI', 0)

stocks_pivot_filtered_ScP2 = stocks_pivot_ScP2[stocks_pivot_ScP2['Percentage_Change'] >= 0]

# Country bars ScP3

spatial_resolution = 'SSP_R12' # Select country (ISO3_CODE) or regional (SSP_R12) resolution

stocks_filtered_ScP3 = stocks_forecast_ScP3[stocks_forecast_ScP3['Year'].isin([2024, 2060])]
stocks_filtered_ScP3 = stocks_filtered_ScP3.merge(corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')

stocks_summary_ScP3 = stocks_filtered_ScP3.groupby([spatial_resolution, 'Year'])['Stocks'].sum().reset_index()

stocks_summary_ScP3_inc = stocks_filtered_ScP3.groupby(['region_code', 'Year'])['Stocks'].sum().reset_index()

stocks_pivot_ScP3 = stocks_summary_ScP3.pivot(index=spatial_resolution, columns='Year', values='Stocks').reset_index()
stocks_pivot_ScP3.columns = [spatial_resolution, 'Stocks_2024', 'Stocks_2060']
stocks_pivot_ScP3['Percentage_Change'] = ((stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']) / stocks_pivot_ScP3['Stocks_2024']) * 100

stocks_pivot_ScP3_inc = stocks_summary_ScP3_inc.pivot(index='region_code', columns='Year', values='Stocks').reset_index()
stocks_pivot_ScP3_inc.columns = ['region_code', 'Stocks_2024', 'Stocks_2060']
stocks_pivot_ScP3_inc['Percentage_Change'] = ((stocks_pivot_ScP3_inc['Stocks_2060'] - stocks_pivot_ScP3_inc['Stocks_2024']) / stocks_pivot_ScP3_inc['Stocks_2024']) * 100

stocks_pivot_ScP3['Absolute_Change'] = stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']
top_countries_ScP3 = stocks_pivot_ScP3.nlargest(12, 'Absolute_Change') 
top_countries_ScP3

averages_ScP3 = stocks_pivot_ScP3_inc.groupby('region_code')['Percentage_Change'].mean()
hi_avg_ScP3 =   averages_ScP3.get('HI', 0)
umi_avg_ScP3 =  averages_ScP3.get('UMI', 0)
lmi_avg_ScP3 =  averages_ScP3.get('LMI', 0)
li_avg_ScP3 =   averages_ScP3.get('LI', 0)

stocks_pivot_filtered_ScP3 = stocks_pivot_ScP3[stocks_pivot_ScP3['Percentage_Change'] >= 0]

# Plot

def plot_combined_multiplot_flipped_full_height(width=20, height=12):
    
    fig = plt.figure(figsize=(width, height))
    gs = fig.add_gridspec(2, 3, width_ratios=[2.9, 1.3, 1.3], height_ratios=[1, 1])

    title_fontsize  = 32
    axis_fontsize   = 28
    tick_fontsize   = 26
    legend_fontsize = 26
    label_fontsize  = 26

    ax_lorenz = fig.add_subplot(gs[:, 0])
    ax_lorenz.plot(lorenz_ScP1_2024['cumShare_Pop'], lorenz_ScP1_2024['cumShare_Stocks'], label=f'2024 - Reference (Gini: {gini_ScP1_2024:.2f})', color='black', linewidth=5)
    ax_lorenz.plot(lorenz_ScP1_2060['cumShare_Pop'], lorenz_ScP1_2060['cumShare_Stocks'], label=f'2060 - Reference (Gini: {gini_ScP1_2060:.2f})', color='#43A1D3', linewidth=5)
    ax_lorenz.plot(lorenz_ScP2_2060['cumShare_Pop'], lorenz_ScP2_2060['cumShare_Stocks'], label=f'2060 - StockConv (Gini: {gini_ScP2_2060:.2f})', color='#FF982F', linewidth=5)
    ax_lorenz.plot(lorenz_ScP3_2060['cumShare_Pop'], lorenz_ScP3_2060['cumShare_Stocks'], label=f'2060 - ShiftToRail (Gini: {gini_ScP3_2060:.2f})', color='#2BA02B', linewidth=5)
    ax_lorenz.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=3)

    ax_lorenz.set_xlabel('Cumulative share of population (%)', fontsize=axis_fontsize)
    ax_lorenz.set_ylabel('Cumulative share of material stocks (%)', fontsize=axis_fontsize)
    ax_lorenz.set_title('a) Lorenz curve of material stocks', fontsize=title_fontsize)
    ax_lorenz.tick_params(axis='both', labelsize=tick_fontsize)
    ax_lorenz.legend(fontsize=legend_fontsize)
    ax_lorenz.grid(True)
    ax_lorenz.set_aspect('equal', 'box')
    
    ax_lorenz.xaxis.set_major_locator(ticker.MultipleLocator(0.25))
    ax_lorenz.yaxis.set_major_locator(ticker.MultipleLocator(0.25))

    ax_bar1 = fig.add_subplot(gs[0, 1])
    
    if not stocks_pivot_filtered_ScP2.empty:
        
        bar1 = sns.barplot(
            data=stocks_pivot_filtered_ScP2.sort_values(by='Percentage_Change', ascending=False),
            x=spatial_resolution,
            y='Percentage_Change',
            dodge=False,
            ax=ax_bar1,
            width=1,
            palette=col_ssp)
        
        for patch in bar1.patches:
            patch.set_edgecolor('black')
            patch.set_linewidth(0.5)

        ax_bar1.axhline(y=hi_avg_ScP2, color=col_inc['HI'], linewidth=4)  
        ax_bar1.axhline(y=hi_avg_ScP2 + 0.5, color='black', linewidth=1)  
        ax_bar1.text(x=11.72, y=hi_avg_ScP2, s='HI', color='black', fontsize=label_fontsize, va='center', ha='left')

        ax_bar1.axhline(y=umi_avg_ScP2, color=col_inc['UMI'], linewidth=4)  
        ax_bar1.axhline(y=umi_avg_ScP2 + 0.5, color='black', linewidth=1)  
        ax_bar1.text(x=11.72, y=umi_avg_ScP2, s='UMI', color='black', fontsize=label_fontsize, va='center', ha='left')

        ax_bar1.axhline(y=lmi_avg_ScP2, color=col_inc['LMI'], linewidth=4)  
        ax_bar1.axhline(y=lmi_avg_ScP2 + 0.5, color='black', linewidth=1)  
        ax_bar1.text(x=11.72, y=lmi_avg_ScP2, s='LMI', color='black', fontsize=label_fontsize, va='center', ha='left')

        ax_bar1.axhline(y=li_avg_ScP2, color=col_inc['LI'], linewidth=4)  
        ax_bar1.axhline(y=li_avg_ScP2 + 0.5, color='black', linewidth=1)  
        ax_bar1.text(x=11.72, y=li_avg_ScP2, s='LI', color='black', fontsize=label_fontsize, va='center', ha='left')
        
        ax_bar1.set_title('b) StockConv change', fontsize=title_fontsize)
        ax_bar1.set_ylabel('Percentage increase (%)', fontsize=axis_fontsize)
        ax_bar1.set_xlabel('')
        ax_bar1.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
        ax_bar1.tick_params(axis='y', labelsize=tick_fontsize)
        ax_bar1.grid(True, which='both', linestyle='--', linewidth=0.7)
        
        ax_bar1.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar1.get_xticklabels()])
        
    else:
        ax_bar1.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

    ax_bar2 = fig.add_subplot(gs[1, 1])
    
    bar2 = sns.barplot(
        data=top_countries_ScP2.sort_values(by='Absolute_Change', ascending=False),
        x=spatial_resolution,
        y='Absolute_Change',
        dodge=False,
        ax=ax_bar2,
        width=1,
        palette=col_ssp)

    for patch in bar2.patches:
        patch.set_edgecolor('black')
        patch.set_linewidth(0.5)
    
    ax_bar2.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar2.get_xticklabels()])

    ax_bar2.set_title('', fontsize=title_fontsize)
    ax_bar2.set_ylabel('Material added (Gt)', fontsize=axis_fontsize, labelpad=7.5)
    ax_bar2.set_xlabel('')
    ax_bar2.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
    ax_bar2.tick_params(axis='y', labelsize=tick_fontsize)
    ax_bar2.grid(True, which='both', linestyle='--', linewidth=0.7)

    ax_bar3 = fig.add_subplot(gs[0, 2])
    
    if not stocks_pivot_filtered_ScP3.empty:
        
        bar3 = sns.barplot(
            data=stocks_pivot_filtered_ScP3.sort_values(by='Percentage_Change', ascending=False),
            x=spatial_resolution,
            y='Percentage_Change',
            dodge=False,
            ax=ax_bar3,
            width=1,
            palette=col_ssp)
        
        for patch in bar3.patches:
            patch.set_edgecolor('black')
            patch.set_linewidth(0.5)

        ax_bar3.axhline(y=hi_avg_ScP3, color=col_inc['HI'], linewidth=4)  
        ax_bar3.axhline(y=hi_avg_ScP3 + 0.5, color='black', linewidth=1)  
        ax_bar3.text(x=11.72, y=hi_avg_ScP3, s='HI', color='black', fontsize=label_fontsize, va='center', ha='left')

        ax_bar3.axhline(y=umi_avg_ScP3, color=col_inc['UMI'], linewidth=4)  
        ax_bar3.axhline(y=umi_avg_ScP3 + 0.5, color='black', linewidth=1)  
        ax_bar3.text(x=11.72, y=umi_avg_ScP3, s='UMI', color='black', fontsize=label_fontsize, va='center', ha='left')

        ax_bar3.axhline(y=lmi_avg_ScP3, color=col_inc['LMI'], linewidth=4)  
        ax_bar3.axhline(y=lmi_avg_ScP3 + 0.5, color='black', linewidth=1)  
        ax_bar3.text(x=11.72, y=lmi_avg_ScP3, s='LMI', color='black', fontsize=label_fontsize, va='center', ha='left')

        ax_bar3.axhline(y=li_avg_ScP3, color=col_inc['LI'], linewidth=4)  
        ax_bar3.axhline(y=li_avg_ScP3 + 0.5, color='black', linewidth=1)  
        ax_bar3.text(x=11.72, y=li_avg_ScP3, s='LI', color='black', fontsize=label_fontsize, va='center', ha='left')
        
        ax_bar3.set_title('c) ShiftToRail change', fontsize=title_fontsize)
        ax_bar3.set_xlabel('')
        ax_bar3.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
        ax_bar3.grid(True, which='both', linestyle='--', linewidth=0.7)
        
        ax_bar3.set_ylabel('')
        ax_bar3.tick_params(axis='y', left=False, labelleft=False)
        
        ax_bar3.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar3.get_xticklabels()])
        
    else:
        ax_bar3.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

    ax_bar4 = fig.add_subplot(gs[1, 2])
    
    bar4 = sns.barplot(
        data=top_countries_ScP3.sort_values(by='Absolute_Change', ascending=False),
        x=spatial_resolution,
        y='Absolute_Change',
        dodge=False,
        ax=ax_bar4,
        width=1,
        palette=col_ssp)

    for patch in bar4.patches:
        patch.set_edgecolor('black')
        patch.set_linewidth(0.5)
    
    ax_bar4.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar4.get_xticklabels()])

    ax_bar4.set_title('', fontsize=title_fontsize)
    ax_bar4.set_ylabel('Cum. material added (Gt)', fontsize=axis_fontsize)
    ax_bar4.set_xlabel('')
    ax_bar4.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
    ax_bar4.grid(True, which='both', linestyle='--', linewidth=0.7)
    
    ax_bar4.set_ylabel('')
    ax_bar4.tick_params(axis='y', left=False, labelleft=False)

    def format_gigatons(x, pos):
        return f'{x * 1e-9:.0f}'

    ax_bar1.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar2.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar2.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    
    ax_bar3.set_ylim(ax_bar1.get_ylim()) 
    ax_bar4.set_ylim(ax_bar2.get_ylim()) 

    ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar3.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

    ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
    ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

    plt.tight_layout(rect=[0, 0, 0.95, 1])

    plt.savefig('output/figures/analysis/lorenz_country_bars_ssp.svg', format='svg', bbox_inches='tight')
    plt.show()

plot_combined_multiplot_flipped_full_height(width=27.5, height=12)

#%%%%% World map – SSP regions

world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
world = world[world['SOV_A3'] != 'ATA']

world['SSP_R12'] = world['SSP_R12'].str.replace('R12_', '', regex=False)

fig, ax = plt.subplots(1, 1, figsize=(15, 10))

world.plot(
    column='SSP_R12',
    ax=ax,
    legend=True,
    cmap='Set3',
    edgecolor='black',
    missing_kwds={"color": "white", "label": "_nolegend_"},
    legend_kwds={
        'loc': 'lower center',
        'bbox_to_anchor': (0.5, -0.1),
        'ncol': world['SSP_R12'].nunique(),
        'frameon': False,
        'handletextpad': 0.3,
        'columnspacing': 0.5,
        'handlelength': 1})

ax.set_title("SSP regions", fontsize=16)
ax.axis('off')

leg = ax.get_legend()

plt.savefig('output/figures/analysis/map_SSP.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% World map (Per capita stocks) – Reference

map_pie_data = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
map_pie_data = map_pie_data[map_pie_data['Year'] == 2024]
map_pie_data = map_pie_data[map_pie_data['Scenario'] == 'ScP1']
map_pie_data = map_pie_data.merge(corresp_types[['Type_new', 'Type_main']], left_on='Type', right_on='Type_new', how='left')
map_pie_data = map_pie_data.groupby(['ISO3_CODE', 'Scenario', 'Year', 'Type_main'])[['Stocks']].sum().reset_index()

map_pie_data.to_excel("output/figures/analysis/fig_pie_chart_data.xlsx", index=False)

input_pop_2024 = input_pop[input_pop['Year'] == 2024]
input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

map_data_cap = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2024]
map_data_cap = map_data_cap[map_data_cap['Scenario'] == 'ScP1']
map_data_cap = map_data_cap[map_data_cap['Sensit'] == 'mean']
map_data_cap = map_data_cap.groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

input_pop_2024 = input_pop[input_pop['Year'] == 2024]
input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

map_data_cap = pd.merge(map_data_cap, input_pop_2024, on=['ISO3_CODE'], how='inner')
map_data_cap['Stocks_cap'] = map_data_cap['Stocks'] / map_data_cap['Pop_2024'] 

stocks_cap_dnk = map_data_cap.loc[map_data_cap['ISO3_CODE'] == 'DNK', 'Stocks_cap'].values[0]
map_data_cap = pd.concat([map_data_cap, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap': [stocks_cap_dnk]})], ignore_index=True)

world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
world = world.merge(map_data_cap, on="ISO3_CODE", how="left")

vmin = world['Stocks_cap'].min()  
vmax = world['Stocks_cap'].quantile(0.95)  

fig, ax = plt.subplots(1, 1, figsize=(12, 8))
world.plot(column='Stocks_cap', cmap='OrRd', legend=True, ax=ax, edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)  

ax.set_axis_off()

plt.savefig('output/figures/analysis/map_stocks_ScP1_2024.svg', format='svg', bbox_inches='tight')
plt.show()

# Legend separate

vmin = world['Stocks_cap'].min()  
vmax = world['Stocks_cap'].quantile(0.95)  

cmap = mpl.cm.OrRd  
norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)  

fig, ax = plt.subplots(figsize=(0.5, 7))  
fig.subplots_adjust(bottom=0.5)

cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation='vertical')
cbar.set_label('Metric tons per capita', fontsize=16)  
cbar.ax.tick_params(labelsize=15)  

plt.savefig('output/figures/analysis/map_stocks_legend_ScP1_2024.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_1a_1 = map_data_cap.copy()
SI_data_fig_1a_1 = SI_data_fig_1a_1.drop(columns=['Year', 'Pop_2024'])
SI_data_fig_1a_1 = SI_data_fig_1a_1.rename(columns={'ISO3_CODE': 'Country', 'Stocks': 'Stocks_t', 'Stocks_cap': 'Stocks_t_cap'})

SI_data_fig_1a_2 = map_pie_data.copy()
SI_data_fig_1a_2 = SI_data_fig_1a_2.drop(columns=['Year', 'Scenario'])
SI_data_fig_1a_2 = SI_data_fig_1a_2.rename(columns={'ISO3_CODE': 'SSP_Region', 'Stocks': 'Stocks_t', 'Type_main': 'Class'})
SI_data_fig_1a_2['SSP_Region'] = SI_data_fig_1a_2['SSP_Region'].str.replace('^R12_', '', regex=True)

#%%%%% World map (Per capita stocks) – StockConv

input_pop_2024 = input_pop[input_pop['Year'] == 2060]
input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2060'})

map_data_cap = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2060]
map_data_cap = map_data_cap[map_data_cap['Scenario'] == 'ScP2']
map_data_cap = map_data_cap[map_data_cap['Sensit'] == 'mean']
map_data_cap = map_data_cap.groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

input_pop_2024 = input_pop[input_pop['Year'] == 2060]
input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2060'})

map_data_cap = pd.merge(map_data_cap, input_pop_2024, on=['ISO3_CODE'], how='inner')
map_data_cap['Stocks_cap'] = map_data_cap['Stocks'] / map_data_cap['Pop_2060'] 

stocks_cap_dnk = map_data_cap.loc[map_data_cap['ISO3_CODE'] == 'DNK', 'Stocks_cap'].values[0]
map_data_cap = pd.concat([map_data_cap, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap': [stocks_cap_dnk]})], ignore_index=True)

world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
world = world.merge(map_data_cap, on="ISO3_CODE", how="left")

vmin = world['Stocks_cap'].min()  
vmax = world['Stocks_cap'].quantile(0.95)  

fig, ax = plt.subplots(1, 1, figsize=(12, 8))
world.plot(column='Stocks_cap', cmap='OrRd', legend=True, ax=ax, edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)  

ax.set_axis_off()

plt.savefig('output/figures/analysis/map_stocks_ScP2_2060_diff.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% World map (Per capita stocks additions) – Reference diff 2060 to 2024

map_2024 = stocks_forecast_comb_aggr[
    (stocks_forecast_comb_aggr['Year'] == 2024) &
    (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
    (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

pop_2024 = input_pop[input_pop['Year'] == 2024].rename(columns={'Pop': 'Pop_2024'})
map_2024 = pd.merge(map_2024, pop_2024, on='ISO3_CODE', how='inner')
map_2024['Stocks_cap_2024'] = map_2024['Stocks'] / map_2024['Pop_2024']
map_2024 = map_2024[['ISO3_CODE', 'Stocks_cap_2024']]

map_2060 = stocks_forecast_comb_aggr[
    (stocks_forecast_comb_aggr['Year'] == 2060) &
    (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
    (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

pop_2060 = input_pop[input_pop['Year'] == 2060].rename(columns={'Pop': 'Pop_2060'})
map_2060 = pd.merge(map_2060, pop_2060, on='ISO3_CODE', how='inner')
map_2060['Stocks_cap_2060'] = map_2060['Stocks'] / map_2060['Pop_2060']
map_2060 = map_2060[['ISO3_CODE', 'Stocks_cap_2060']]

diff_map = pd.merge(map_2024, map_2060, on='ISO3_CODE', how='inner')
diff_map['Stocks_cap_diff'] = diff_map['Stocks_cap_2060'] - diff_map['Stocks_cap_2024']

stocks_cap_diff_dnk = diff_map.loc[diff_map['ISO3_CODE'] == 'DNK', 'Stocks_cap_diff'].values[0]
diff_map = pd.concat([diff_map, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap_diff': [stocks_cap_diff_dnk]})], ignore_index=True)

world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
world = world.merge(diff_map[['ISO3_CODE', 'Stocks_cap_diff']], on="ISO3_CODE", how="left")

vmin = world['Stocks_cap_diff'].min()
vmax = world['Stocks_cap_diff'].quantile(0.95)

fig, ax = plt.subplots(1, 1, figsize=(12, 8))

world.plot(
    column='Stocks_cap_diff', cmap='OrRd', legend=True, ax=ax,
    edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)

ax.set_axis_off()

plt.savefig('output/figures/analysis/map_stocks_ScP1_2060_2024_diff.svg', format='svg', bbox_inches='tight')
plt.show()

# Legend seperate

vmin = world['Stocks_cap_diff'].min()
vmax = world['Stocks_cap_diff'].quantile(0.95)

cmap = mpl.cm.OrRd  # match the color map used in the map
norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)

fig, ax = plt.subplots(figsize=(0.5, 7))
fig.subplots_adjust(bottom=0.5)

cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation='vertical')
cbar.set_label('Change in stocks (t/cap)', fontsize=16)
cbar.ax.tick_params(labelsize=15)

plt.savefig('output/figures/analysis/map_stocks_legend_ScP1_2024_2060_diff.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% World map (Per capita stocks additions) – Reference diff 2060 to 2024

map_2024 = stocks_forecast_comb_aggr[
    (stocks_forecast_comb_aggr['Year'] == 2024) &
    (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
    (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

pop_2024 = input_pop[input_pop['Year'] == 2024].rename(columns={'Pop': 'Pop_2024'})
map_2024 = pd.merge(map_2024, pop_2024, on='ISO3_CODE', how='inner')
map_2024['Stocks_cap_2024'] = map_2024['Stocks'] / map_2024['Pop_2024']
map_2024 = map_2024[['ISO3_CODE', 'Stocks_cap_2024']]

map_2060 = stocks_forecast_comb_aggr[
    (stocks_forecast_comb_aggr['Year'] == 2060) &
    (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
    (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

pop_2060 = input_pop[input_pop['Year'] == 2060].rename(columns={'Pop': 'Pop_2060'})
map_2060 = pd.merge(map_2060, pop_2060, on='ISO3_CODE', how='inner')
map_2060['Stocks_cap_2060'] = map_2060['Stocks'] / map_2060['Pop_2060']
map_2060 = map_2060[['ISO3_CODE', 'Stocks_cap_2060']]

diff_map_1 = pd.merge(map_2024, map_2060, on='ISO3_CODE', how='inner')
diff_map_1['Stocks_cap_diff'] = diff_map_1['Stocks_cap_2060'] - diff_map_1['Stocks_cap_2024']
stocks_cap_diff_dnk = diff_map_1.loc[diff_map_1['ISO3_CODE'] == 'DNK', 'Stocks_cap_diff'].values[0]
diff_map_1 = pd.concat([diff_map_1, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap_diff': [stocks_cap_diff_dnk]})], ignore_index=True)

map_2060_scp2 = stocks_forecast_comb_aggr[
    (stocks_forecast_comb_aggr['Year'] == 2060) &
    (stocks_forecast_comb_aggr['Scenario'] == 'ScP2') &
    (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

pop_2060_scp2 = input_pop[input_pop['Year'] == 2060].rename(columns={'Pop': 'Pop_2060'})
map_2060_scp2 = pd.merge(map_2060_scp2, pop_2060_scp2, on='ISO3_CODE', how='inner')
map_2060_scp2['Stocks_cap_2060'] = map_2060_scp2['Stocks'] / map_2060_scp2['Pop_2060']
map_2060_scp2 = map_2060_scp2[['ISO3_CODE', 'Stocks_cap_2060']]

diff_map_2 = pd.merge(map_2024, map_2060_scp2, on='ISO3_CODE', how='inner')
diff_map_2['Stocks_cap_diff'] = diff_map_2['Stocks_cap_2060'] - diff_map_2['Stocks_cap_2024']
stocks_cap_diff_dnk = diff_map_2.loc[diff_map_2['ISO3_CODE'] == 'DNK', 'Stocks_cap_diff'].values[0]
diff_map_2 = pd.concat([diff_map_2, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap_diff': [stocks_cap_diff_dnk]})], ignore_index=True)

# Shared scale

combined_diff = pd.concat([diff_map_1[['ISO3_CODE', 'Stocks_cap_diff']], diff_map_2[['ISO3_CODE', 'Stocks_cap_diff']]])
vmin = combined_diff['Stocks_cap_diff'].min()
vmax = combined_diff['Stocks_cap_diff'].quantile(0.95)

# Plot Reference Scenario Map

world_1 = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world_1 = world_1.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
world_1 = world_1.merge(diff_map_1[['ISO3_CODE', 'Stocks_cap_diff']], on="ISO3_CODE", how="left")

fig, ax = plt.subplots(1, 1, figsize=(12, 8))
world_1.plot(
    column='Stocks_cap_diff', cmap='OrRd', legend=True, ax=ax,
    edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)
ax.set_axis_off()
plt.savefig('output/figures/analysis/fig_map_stocks_ScP1_2060_2024_diff.svg', format='svg', bbox_inches='tight')
plt.show()

# Plot StockConv Scenario Map

world_2 = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
world_2 = world_2.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
world_2 = world_2.merge(diff_map_2[['ISO3_CODE', 'Stocks_cap_diff']], on="ISO3_CODE", how="left")

fig, ax = plt.subplots(1, 1, figsize=(12, 8))
world_2.plot(
    column='Stocks_cap_diff', cmap='OrRd', legend=True, ax=ax,
    edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)
ax.set_axis_off()
plt.savefig('output/figures/analysis/fig_map_stocks_ScP2_2024_2060_diff.svg', format='svg', bbox_inches='tight')
plt.show()

# Shared Legend

cmap = mpl.cm.get_cmap('OrRd')
norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)

fig, ax = plt.subplots(figsize=(0.5, 7))
fig.subplots_adjust(bottom=0.5)
cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation='vertical')
cbar.set_label('Change in stocks (t/cap)', fontsize=16)
cbar.ax.tick_params(labelsize=15)
plt.savefig('output/figures/analysis/fig_map_stocks_legend_shared_ScP1_ScP2_diff.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Cumulative emissions (material shares)

data_emissions_mat = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
data_emissions_mat = data_emissions_mat[['Scenario_short', 'Material', '2060']].copy()
data_emissions_mat = data_emissions_mat.groupby(['Scenario_short', 'Material'])['2060'].sum().reset_index()
data_emissions_mat = data_emissions_mat.pivot(index='Scenario_short', columns='Material', values='2060').reset_index()
data_emissions_mat = data_emissions_mat.rename(columns={'Scenario_short': 'Scenario'})
data_emissions_mat = data_emissions_mat.rename(columns={'Bitumen': 'Asphalt'})
data_emissions_mat = data_emissions_mat.rename(columns={'Aluminium': 'Aluminum'})
data_emissions_mat.set_index("Scenario", inplace=True)

data_emissions_mat[['Aluminum', 'Asphalt', 'Steel', 'Concrete']] = data_emissions_mat[['Aluminum', 'Asphalt', 'Steel', 'Concrete']].div(data_emissions_mat[['Aluminum', 'Asphalt', 'Steel', 'Concrete']].sum(axis=1), axis=0).fillna(0)

custom_colors = {
    'Asphalt':  '#454545',
    'Concrete': '#717171',
    'Steel':    '#882725',  
    'Aluminum': '#E36669'}

ordered_materials = ['Asphalt', 'Concrete', 'Steel', 'Aluminum']

data_emissions_mat = data_emissions_mat[ordered_materials]

colors = [custom_colors[mat] for mat in ordered_materials]

data_emissions_mat = data_emissions_mat.loc[emiss_scn_order]

fig, ax = plt.subplots(figsize=(4.5, 4.8))

bars = data_emissions_mat.plot(
    kind='bar', 
    stacked=True, 
    color=colors, 
    ax=ax, 
    width=0.9, 
    edgecolor='black', 
    zorder=3, 
    alpha=0.75)

ax.set_xticks([])  
ax.set_xlabel("")

for i, label in enumerate(data_emissions_mat.index):
    total_height = sum(data_emissions_mat.iloc[i])  
    ax.text(i, 0.02, label, ha='center', va='bottom', rotation=90, fontsize=13.5, color='white', zorder=5)

ax.set_ylabel("Share in cum. embodied emissions", fontsize=15)
ax.set_ylim(0, 1)
ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
ax.set_yticklabels(["0%", "20%", "40%", "60%", "80%", "100%"], fontsize=14.5)  
ax.set_title("b) Emissions composition", fontsize=18.5, pad=20)
ax.grid(axis='y', linestyle='--', alpha=1, zorder=0)  
ax.set_xlim(-0.5, len(data_emissions_mat) - 0.5)

legend = ax.legend(
    loc='upper center', 
    bbox_to_anchor=(0.5, 0.01), 
    ncol=4, 
    frameon=False, 
    fontsize=13, 
    labelspacing=0,
    columnspacing=0.3,
    handletextpad=0.2,
    handlelength=1)

legend.set_title(None)

plt.savefig('output/figures/analysis/cum_emiss_mat_share.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Cumulative emissions (material shares, absolute)

data_emissions_mat = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
data_emissions_mat = data_emissions_mat[['Scenario_short', 'Material', '2060']].copy()
data_emissions_mat = data_emissions_mat.groupby(['Scenario_short', 'Material'])['2060'].sum().reset_index()
data_emissions_mat = data_emissions_mat.pivot(index='Scenario_short', columns='Material', values='2060').reset_index()
data_emissions_mat = data_emissions_mat.rename(columns={'Scenario_short': 'Scenario'})
data_emissions_mat = data_emissions_mat.rename(columns={'Bitumen': 'Asphalt'})
data_emissions_mat = data_emissions_mat.rename(columns={'Aluminium': 'Aluminum'})
data_emissions_mat.set_index("Scenario", inplace=True)

custom_colors = {
    'Asphalt':  '#454545',
    'Concrete': '#717171',
    'Steel':    '#882725',  
    'Aluminum': '#E36669'}

ordered_materials = ['Asphalt', 'Concrete', 'Steel', 'Aluminum']

data_emissions_mat = data_emissions_mat[ordered_materials]

colors = [custom_colors[mat] for mat in ordered_materials]

data_emissions_mat = data_emissions_mat.loc[emiss_scn_order]

fig, ax = plt.subplots(figsize=(8, 10))

scaled_data = data_emissions_mat / 1000

bars = scaled_data.plot(
    kind='bar', 
    stacked=True, 
    color=colors, 
    ax=ax, 
    width=0.8, 
    edgecolor='black', 
    zorder=3, 
    alpha=0.75)

tick_positions = np.arange(len(scaled_data))
ax.set_xticks(tick_positions)
ax.set_xticklabels(scaled_data.index, rotation=90, fontsize=16.5, color='black', fontname='Arial Narrow')
ax.set_xlabel("")

ax.set_ylabel("Cumulative embodied emissions (GtCO$_2$)", fontsize=16)  
ax.set_title("b) Material sources of embodied emissions", fontsize=18.5, pad=18)
ax.grid(axis='y', linestyle='--', alpha=1, zorder=0)  
ax.set_xlim(-0.5, len(scaled_data) - 0.5)


ax.axhline(y=((250-37.3-37.6)*0.1), color='black', linewidth=1.8, zorder=0) # Correct budget for 2023/24 emissions

ax.bar(
    range(len(scaled_data)), 
    height=((250-37.3-37.6)*0.1), # Correct budget for 2023/24 emissions
    width=0.8, 
    edgecolor='black', 
    facecolor='#FFFFFF',  
    linewidth=1.1, 
    zorder=2)

ax.tick_params(axis='y', labelsize=16.5)

handles, labels = ax.get_legend_handles_labels()
legend = ax.legend(
    handles[::-1], labels[::-1], 
    loc='upper right',  
    # bbox_to_anchor=(0.55, 0.95),  
    bbox_to_anchor=(1, 1.01),  
    ncol=1,  
    frameon=False, 
    fontsize=15.5, 
    labelspacing=0,
    columnspacing=0.3,
    handletextpad=0.2,
    handlelength=1)

legend.set_title(None)

plt.savefig('output/figures/analysis/cum_emiss_mat_share_absolute.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_3b = scaled_data.copy()
SI_data_fig_3b = SI_data_fig_3b.reset_index()
SI_data_fig_3b['Total'] = SI_data_fig_3b['Asphalt'] + SI_data_fig_3b['Concrete'] + SI_data_fig_3b['Aluminum'] + SI_data_fig_3b['Steel']

#%%%%% Cumulative emissions

data_emissions = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
data_emissions = data_emissions[['Scenario_short'] + [str(y) for y in range(2025, 2061)]].copy()
data_emissions = data_emissions.groupby('Scenario_short').sum(numeric_only=True).reset_index()
data_emissions = data_emissions.rename(columns={'Scenario_short': 'Scenario'})
data_emissions.iloc[:, 1:] = data_emissions.iloc[:, 1:] / 1000  

data_emissions = data_emissions[~data_emissions['Scenario'].str.contains('CarSharing|FleetElect', case=False, na=False)]

emiss_scn_order_alt = emiss_scn_order.copy()
emiss_scn_order_alt = [s for s in emiss_scn_order if 'CarSharing' not in s and 'FleetElect' not in s]

plt.figure(figsize=(6.5, 6.5))

for scenario in emiss_scn_order_alt:
    subset = data_emissions[data_emissions["Scenario"] == scenario]
    line_width = 3.5 if scenario in ['Reference'] else 2.5
    
    if scenario.startswith('Supply_'):
        linestyle = ':'
    else:
        linestyle = '-' 
    
    plt.plot(subset.columns[1:], subset.iloc[0, 1:], 
             label=scenario, 
             color=col_scen.get(scenario, "black"), 
             linestyle=linestyle,
             linewidth=line_width)

plt.axhline(y=((250-37.3-37.6)*0.1), color='black', linestyle='-', linewidth=1.2)
plt.text(x=subset.columns[-21], y=25.6, s='', color='black', fontsize=7)
plt.text(x=subset.columns[-21], y=23.7, s='', color='black', fontsize=7)

plt.ylabel("Cumulative embodied emissions (GtCO$_2$)")
plt.title("a) Cumulative embodied emissions (2025-2060)", pad=10)
plt.grid(True)
plt.xticks(ticks=['2025', '2030', '2035', '2040', '2045', '2050', '2055', '2060'], labels=['2025', '2030', '2035', '2040', '2045', '2050', '2055', '2060'])

handles, labels = plt.gca().get_legend_handles_labels()
try:
    split_index = labels.index('Substitute') + 1
except ValueError:
    split_index = len(labels)

handles1 = handles[:split_index]
labels1 = labels[:split_index]
handles2 = handles[split_index:]
labels2 = labels[split_index:]

leg1 = plt.legend(handles1, labels1,
                  fontsize=10.7, labelspacing=0.1,
                  handlelength=1.1, ncol=1,
                  columnspacing=0.5, loc='upper left',
                  bbox_to_anchor=(0.01, 1), frameon=True)

leg2 = plt.legend(handles2, labels2,
                  fontsize=10.7, labelspacing=0.1,
                  handlelength=1.1, ncol=1,
                  columnspacing=0.5, loc='upper left',
                  bbox_to_anchor=(0.25, 1), frameon=True)

leg1.get_frame().set_edgecolor('none')
leg2.get_frame().set_edgecolor('none')

plt.gca().add_artist(leg1)

plt.savefig('output/figures/analysis/cum_emissions.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_3a = data_emissions.copy()

#%%%%% Heatmap of change per scenario (relative to 2024)

filtered_df = stocks_forecast_comb_ssp[(stocks_forecast_comb_ssp['Sensit'] == 'mean') & (stocks_forecast_comb_ssp['Year'].isin([2024, 2060]))]

filtered_df = filtered_df[['ISO3_CODE', 'Type', 'Material', 'Year', 'Scenario', 'Stocks']]

grouped_df = filtered_df.groupby(['ISO3_CODE', 'Type', 'Material', 'Year', 'Scenario'], as_index=False)['Stocks'].sum()

df_material = grouped_df.groupby(['Scenario', 'Year', 'Material'], as_index=False)['Stocks'].sum().pivot(index=["Scenario", "Material"], columns="Year", values="Stocks")
df_material['Percentage_change'] = ((df_material[2060] - df_material[2024]) / df_material[2024]) * 100

df_type = grouped_df.copy()
corresp_types_filt = corresp_types[['Type_new', 'Type_pub']].copy()
corresp_types_filt.rename(columns={'Type_new': 'Type'}, inplace=True)
df_type = pd.merge(df_type, corresp_types_filt[['Type', 'Type_pub']], on='Type', how='left')
df_type = df_type.groupby(['Scenario', 'Year', 'Type_pub'], as_index=False)['Stocks'].sum().pivot(index=["Scenario", "Type_pub"], columns="Year", values="Stocks")
df_type['Percentage_change'] = ((df_type[2060] - df_type[2024]) / df_type[2024]) * 100

df_region = grouped_df.groupby(['Scenario', 'Year', 'ISO3_CODE'], as_index=False)['Stocks'].sum().pivot(index=["Scenario", "ISO3_CODE"], columns="Year", values="Stocks")
df_region['Percentage_change'] = ((df_region[2060] - df_region[2024]) / df_region[2024]) * 100

df_comb = pd.concat([df_material, df_type, df_region]).reset_index()

df_comb['level_1'] = df_comb['level_1'].str.replace('R12_', '', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('Fueling infrastructure', 'Fueling/charging', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('Road bridges and tunnels', 'Roads B&T', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('High-class roads', 'Roads (HC)', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('Low-class roads', 'Roads (LC)', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('aggregates', 'Aggregates', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('asphalt', 'Asphalt', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('concrete', 'Concrete', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('glass', 'Glass', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('iron_steel', 'Iron/steel', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('aluminum', 'Aluminum', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('copper', 'Copper', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('other_metals', 'Other metals', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('timber', 'Timber', regex=False)
df_comb['level_1'] = df_comb['level_1'].str.replace('plastic', 'Plastic', regex=False)
df_comb['Scenario'] = df_comb['Scenario'].map(scenario_labels)
df_pivoted = df_comb.pivot(index='level_1', columns='Scenario', values='Percentage_change')

custom_row_order = ['EEU', 
                    'WEU', 
                    'NAM', 
                    'PAO', 
                    'FSU', 
                    'CHN', 
                    'LAM', 
                    'PAS', 
                    'MEA', 
                    'SAS', 
                    'RCPA', 
                    'AFR', 
                    'Roads (HC)', 
                    'Roads (LC)', 
                    'Roads B&T', 
                    'Rail', 
                    'Parking', 
                    'Fueling/charging', 
                    'Runways', 
                    'Aggregates', 
                    'Asphalt', 
                    'Concrete', 
                    'Glass', 
                    'Iron/steel', 
                    'Aluminum', 
                    'Copper', 
                    'Other metals', 
                    'Timber', 
                    'Plastic']

df_pivoted = df_pivoted.reindex(custom_row_order)

custom_column_order = ["Reference", "StockConv", "ShiftToRail", "MobReduct", "CarSharing", "FleetElect", "DemandAll"]  
df_pivoted = df_pivoted[custom_column_order]

colors = ["#88CCEE", "#DDCC77", "#CC6677"]
custom_cb_cmap = LinearSegmentedColormap.from_list("custom_cb", colors, N=256)

df_clipped = df_pivoted.copy()
df_clipped[df_clipped > 500] = 500

plt.figure(figsize=(10, 7))

ax = sns.heatmap(df_clipped, annot=False, cmap=custom_cb_cmap, vmin=0, vmax=500)

for i in range(df_pivoted.shape[0]):
    for j in range(df_pivoted.shape[1]):
        plt.text(j + 0.5, i + 0.5, f"{df_pivoted.iloc[i, j]:.0f}",  
                  ha="center", va="center", color="black", fontsize=9)

rect = plt.Rectangle((0, 0), 1, df_pivoted.shape[0], fill=False, edgecolor='black', linewidth=1)
ax.add_patch(rect)

ax.hlines([12, 19], *ax.get_xlim(), color='black', linewidth=1)

ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=10)

plt.title('c) Percentage change in stocks', fontsize=12)
plt.xlabel('')
plt.ylabel('')

cbar = ax.collections[0].colorbar
cbar.set_ticks([0, 100, 200, 300, 400, 500])  
cbar.set_ticklabels([f"0%", f"100%", f"200%", f"300%", f"400%", "≥500%"])  

plt.savefig('output/figures/analysis/heatmap_change.svg', format='svg', bbox_inches='tight')
plt.show()

SI_data_fig_2c = df_comb.copy()
SI_data_fig_2c = SI_data_fig_2c.rename(columns={'Percentage_change': 'Change'})

materials = ['Aggregates', 'Aluminum', 'Asphalt', 'Concrete', 'Copper', 'Glass', 'Iron/steel', 'Other metals', 'Plastic', 'Timber']
infrastructure_classes = ['Fueling/charging', 'Roads (HC)', 'Roads (LC)', 'Parking', 'Rail', 'Roads B&T', 'Runways']

def categorize_level_1(val):
    
    if val in materials:
        return 'Material'
    elif val in infrastructure_classes:
        return 'Infrastructure class'
    else:
        return 'SSP region'

SI_data_fig_2c.insert(loc=1, column='Category_lv1', value=SI_data_fig_2c['level_1'].apply(categorize_level_1))
SI_data_fig_2c = SI_data_fig_2c.rename(columns={'level_1': 'Category_lv2'})
SI_data_fig_2c = SI_data_fig_2c.rename(columns={2024: 'Stocks_2024', 2060: 'Stocks_2060'})

SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Aggregates', 'aggregates', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Asphalt', 'asphalt', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Concrete', 'concrete', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Glass', 'glass', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Iron/steel', 'iron_steel', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Aluminum', 'aluminum', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Copper', 'copper', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Other metals', 'other_metals', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Timber', 'timber', regex=False)
SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Plastic', 'plastic', regex=False)


#%%%%% Bitumen consumption 

# Filter bitumen per country

flows_bitumen_filt = stocks_forecast_ScP1.copy()
flows_bitumen_filt = flows_bitumen_filt[(flows_bitumen_filt['Year'] == 2024) & (flows_bitumen_filt['Material'].str.lower() == 'asphalt')]
flows_bitumen_filt = flows_bitumen_filt[(flows_bitumen_filt['ISO3_CODE'] == "CHN")]
flows_bitumen_filt = flows_bitumen_filt.groupby(['Material', 'Sensit', 'Year'])[['Flows_total']].sum().reset_index() 
flows_bitumen_filt['Flows_total'] = flows_bitumen_filt['Flows_total'] * 0.05 / 1000000 # Asphalt to bitumen, t to Mt
flows_bitumen_filt['Material'] = 'bitumen'
flows_bitumen_filt

flows_bitumen = stocks_forecast_ScP1.copy()
flows_bitumen = flows_bitumen[(flows_bitumen['Year'] == 2024) & (flows_bitumen['Material'].str.lower() == 'asphalt')]
flows_bitumen = flows_bitumen.groupby(['ISO3_CODE', 'region_code', 'Material', 'Sensit', 'Year'])[['Flows_total']].sum().reset_index() 
flows_bitumen['Flows_total'] = flows_bitumen['Flows_total'] * 0.05 / 1000000 # Asphalt to bitumen, t to Mt
flows_bitumen['Material'] = 'bitumen'
flows_bitumen =  pd.merge(flows_bitumen, corresp_regions[['ISO3_CODE', 'SSP_R12']], on=['ISO3_CODE'], how='inner')
flows_bitumen = flows_bitumen.pivot_table(index=['ISO3_CODE', 'region_code', 'SSP_R12', 'Material', 'Year'], columns='Sensit', values='Flows_total', aggfunc='first').reset_index()
flows_bitumen

flows_bitumen_merged =  pd.merge(flows_bitumen, undata_bitumen[['ISO3_CODE', 'UN_Data']], on=['ISO3_CODE'], how='inner') # Set to 'left' to see which countries are not included in UN data
flows_bitumen_merged['UN_Data'] = flows_bitumen_merged['UN_Data'] / 1000 # kt to Mt (UN data: 2022 data)
flows_bitumen_merged['Perc_diff'] = flows_bitumen_merged['mean'] / flows_bitumen_merged['UN_Data']
flows_bitumen_merged

factors = {
    'HI':   0.50,   
    'UMI':  0.75,
    'LMI':  0.90,
    'LI':   1.00}

for region, factor in factors.items():
    mask = flows_bitumen_merged['region_code'] == region
    flows_bitumen_merged.loc[mask, ['mean', 'low', 'high']] = flows_bitumen_merged.loc[mask, ['mean', 'low', 'high']] * factor
    

df = flows_bitumen_merged.copy()
df = df[(df['UN_Data'] > 0) & (df['mean'] > 0)]

plt.figure(figsize=(8, 6))

sns.scatterplot(data=df, x='UN_Data', y='mean', hue='SSP_R12', palette='tab10')

plt.xscale('log')
plt.yscale('log')

min_val = min(df['UN_Data'].min(), df['mean'].min()) * 0.9
max_val = max(df['UN_Data'].max(), df['mean'].max()) * 1.1
x_vals = np.linspace(min_val, max_val, 100)

plt.plot(x_vals, x_vals, ls="--", color="red", label="Equality line")
plt.plot(x_vals, x_vals * 1.5, ls=":", color="gray", label="+50% diff")
plt.plot(x_vals, x_vals * 0.5, ls=":", color="gray", label="-50% diff")

plt.xlabel('UNSD bitumen consumption in 2022 (log10)')
plt.ylabel('This study (mean bitumen flows in 2024) (log10)')
plt.title('Comparison of modelled and reported bitumen consumption')
plt.legend(title='SSP_R12')
plt.grid(True, which="both", ls="--", lw=0.5)

plt.tight_layout()
plt.savefig('output/figures/analysis/bitumen_consumption.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Relationship stocks and services

num_materials = stocks_base_vkm_mess['Material'].nunique()
stocks_ref = stocks_base_vkm_mess[['region', 'Type', 'Year', 'Area', 'Stocks']].copy()
stocks_ref = stocks_ref.groupby(['region', 'Type', 'Year'], as_index=False).agg({'Area': 'sum', 'Stocks': 'sum'})
stocks_ref['Area'] = stocks_ref['Area'] / num_materials

stocks_ref = stocks_ref.merge(corresp_types[['Type_new', 'Type_main']], left_on='Type', right_on='Type_new', how='left')
stocks_ref.drop(columns='Type_new', inplace=True)
stocks_ref['Type_main'] = stocks_ref['Type_main'].replace({'Fueling': 'Roads', 'Parking': 'Roads', 'Runways': 'Air'})
stocks_ref = stocks_ref.groupby(['region', 'Type_main', 'Year'], as_index=False).agg({'Area': 'sum', 'Stocks': 'sum'})

conditions = [
    input_vkm_mess['variable'].isin([
        "Energy Service|Transportation|F Rail",
        "Energy Service|Transportation|Transport Vehicle Rail"]),
    
    input_vkm_mess['variable'].isin([
        "Energy Service|Transportation|LDV",
        "Energy Service|Transportation|Transport Vehicle 2W",
        "Energy Service|Transportation|Transport Vehicle Bus",
        "Energy Service|Transportation|Truck"]),
    
    input_vkm_mess['variable'] == "Energy Service|Transportation|Transport Vehicle Air"]

input_vkm_mess_grouped = input_vkm_mess.copy()
input_vkm_mess_grouped['Type_main'] = np.select(conditions, ['Rail', 'Roads', 'Air'], default=np.nan)
input_vkm_mess_grouped = input_vkm_mess_grouped.groupby(['region', 'Type_main', 'Year'], as_index=False)['Vkm'].sum()
input_vkm_mess_grouped = input_vkm_mess_grouped[input_vkm_mess_grouped['Type_main'] != 'nan']

stocks_ref_vkm = pd.merge(stocks_ref, input_vkm_mess_grouped, on=['region', 'Type_main', 'Year'], how='inner')
stocks_ref_vkm['Intensity_Stocks'] = stocks_ref_vkm['Stocks'] / stocks_ref_vkm['Vkm']
stocks_ref_vkm['Intensity_Area'] = stocks_ref_vkm['Area'] / stocks_ref_vkm['Vkm']

stocks_ref_vkm_gobal = stocks_ref_vkm[stocks_ref_vkm['Year'].isin([2024, 2060])]
stocks_ref_vkm_gobal = stocks_ref_vkm_gobal.groupby(['Type_main', 'Year'], as_index=False)[['Area', 'Stocks', 'Vkm']].sum()

stocks_ref_vkm_gobal_sum = stocks_ref_vkm_gobal.groupby(['Year'], as_index=False)[['Area', 'Stocks', 'Vkm']].sum() # Units: m2 (area), metric tons (stocks), billion vehicle-km/yr (vkm)

#%%%%% Vkm projections

df_sum = input_vkm_mess.groupby(['variable', 'Year', 'region'], as_index=False)['Vkm'].sum()
df_sum = df_sum[(df_sum['Year'] >= 2024) & (df_sum['Year'] <= 2060)]
df_sum['region'] = df_sum['region'].str.replace(r'^R12_', '', regex=True)
df_sum = df_sum[~df_sum['variable'].str.contains(r'^Energy Service\|Transportation$', regex=True)]
df_sum['variable'] = df_sum['variable'].str.replace(r'^Energy Service\|Transportation\|', '', regex=True)
df_sum['variable'] = df_sum['variable'].replace({
    'Transport Vehicle 2W': 'LDV and 2W',
    'LDV': 'LDV and 2W',
    'F Rail': 'Railway (freight)',
    'Transport Vehicle Air': 'Air (freight and passenger)',
    'Transport Vehicle Bus': 'Bus',
    'Transport Vehicle Rail': 'Railway (passenger)',
    'Truck': 'Road (freight)'
})
df_sum = df_sum.groupby(['variable', 'Year', 'region'], as_index=False)['Vkm'].sum()
df_sum['Vkm_indexed'] = df_sum.groupby(['variable', 'region'])['Vkm'].transform(
    lambda x: x / x.loc[x[df_sum.loc[x.index, 'Year'] == 2024].index[0]])

legend_order = [
    'LDV and 2W',
    'Bus',
    'Road (freight)',
    'Railway (passenger)',
    'Railway (freight)',
    'Air (freight and passenger)']

colors = ["#CE3537", "#D7944F", "#D7D54F", "#4E79A7", "#5FBB61", "#CCB1F1"]

fig = plt.figure(figsize=(17, 12))
gs = fig.add_gridspec(4, 4, width_ratios=[3.5, 1, 1, 1])

# --- Main subplot (left) ---
ax_main = fig.add_subplot(gs[:, 0])
df_global = df_sum.groupby(['variable', 'Year'], as_index=False)['Vkm'].sum()
df_global['Vkm_indexed'] = df_global.groupby('variable')['Vkm'].transform(
    lambda x: x / x.loc[x[df_global.loc[x.index, 'Year'] == 2024].index[0]])

for c, var in zip(colors, legend_order):
    if var in df_global['variable'].unique():
        g = df_global[df_global['variable'] == var]
        ax_main.plot(g['Year'], g['Vkm_indexed'], label=var, color=c, linewidth=4.5)

ax_main.set_title('Global', fontsize=18)  
ax_main.set_ylabel('VKM (Indexed to 2024 = 1)', fontsize=16)
ax_main.tick_params(axis='both', labelsize=16)
ax_main.grid(True)
ax_main.legend(fontsize=16)

# --- Small regional subplots ---
regions = sorted(df_sum['region'].unique())
y_ticks_fixed = [1, 5, 10, 15]

for i, r in enumerate(regions):
    row, col = divmod(i, 3)
    ax = fig.add_subplot(gs[row, col + 1])
    df_r = df_sum[df_sum['region'] == r]
    for c, var in zip(colors, legend_order):
        if var in df_r['variable'].unique():
            g = df_r[df_r['variable'] == var]
            ax.plot(g['Year'], g['Vkm_indexed'], color=c, linewidth=4.5)
    ax.set_title(r, fontsize=18)
    ax.set_ylim(y_ticks_fixed[0], y_ticks_fixed[-1])
    ax.set_yticks(y_ticks_fixed)
    ax.tick_params(axis='both', labelsize=16)
    ax.grid(True)
    ax.set_xticks([2024, 2040, 2060])
    if row < 3:
        ax.set_xticklabels([])

fig.suptitle('MESSAGEix-Transport vehicle-km projections 2024 to 2060', fontsize=20, y=1.02, ha='center')

plt.tight_layout()
plt.savefig('output/figures/analysis/vkm_projection_multiplot.svg', format='svg', bbox_inches='tight')
plt.show()

#%%% Data SI for publication

# Additional results for SI

SI_data_results_stocks_mat = stocks_forecast_comb_ssp.copy()  
SI_data_results_stocks_mat = SI_data_results_stocks_mat[['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year', 'Stocks']]
SI_data_results_stocks_mat = SI_data_results_stocks_mat.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year'])['Stocks'].sum().reset_index()
SI_data_results_stocks_mat = SI_data_results_stocks_mat.pivot_table(index=['ISO3_CODE', 'Scenario', 'Material', 'Year'], columns='Sensit', values='Stocks').reset_index()
SI_data_results_stocks_mat = SI_data_results_stocks_mat.rename(columns={'ISO3_CODE': 'SSP_region', 'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
SI_data_results_stocks_mat['Scenario'] = SI_data_results_stocks_mat['Scenario'].replace(scenario_labels)
SI_data_results_stocks_mat['SSP_region'] = SI_data_results_stocks_mat['SSP_region'].str.replace('R12_', '', regex=False)
SI_data_results_stocks_mat = SI_data_results_stocks_mat[~SI_data_results_stocks_mat['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_results_stocks_mat = SI_data_results_stocks_mat[['SSP_region', 'Scenario', 'Material', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

SI_data_results_stocks_type = stocks_forecast_comb_ssp.copy()  
SI_data_results_stocks_type = SI_data_results_stocks_type[['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year', 'Stocks']]
SI_data_results_stocks_type = SI_data_results_stocks_type.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year'])['Stocks'].sum().reset_index()
SI_data_results_stocks_type = SI_data_results_stocks_type.pivot_table(index=['ISO3_CODE', 'Scenario', 'Type', 'Year'], columns='Sensit', values='Stocks').reset_index()
SI_data_results_stocks_type = SI_data_results_stocks_type.rename(columns={'ISO3_CODE': 'SSP_region', 'Type': 'Class', 'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
SI_data_results_stocks_type['Scenario'] = SI_data_results_stocks_type['Scenario'].replace(scenario_labels)
SI_data_results_stocks_type['SSP_region'] = SI_data_results_stocks_type['SSP_region'].str.replace('R12_', '', regex=False)
SI_data_results_stocks_type = SI_data_results_stocks_type[~SI_data_results_stocks_type['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_results_stocks_type = SI_data_results_stocks_type[['SSP_region', 'Scenario', 'Class', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

SI_data_results_flows_exp_mat = stocks_forecast_comb_ssp.copy()  
SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat[['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year', 'Flows_exp']]
SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year'])['Flows_exp'].sum().reset_index()
SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat.pivot_table(index=['ISO3_CODE', 'Scenario', 'Material', 'Year'], columns='Sensit', values='Flows_exp').reset_index()
SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat.rename(columns={'ISO3_CODE': 'SSP_region', 'mean': 'Flows_exp_mean', 'low': 'Flows_exp_low', 'high': 'Flows_exp_high'})
SI_data_results_flows_exp_mat['Scenario'] = SI_data_results_flows_exp_mat['Scenario'].replace(scenario_labels)
SI_data_results_flows_exp_mat['SSP_region'] = SI_data_results_flows_exp_mat['SSP_region'].str.replace('R12_', '', regex=False)
SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat[~SI_data_results_flows_exp_mat['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat[['SSP_region', 'Scenario', 'Material', 'Year', 'Flows_exp_mean', 'Flows_exp_low', 'Flows_exp_high']]

SI_data_results_flows_exp_type = stocks_forecast_comb_ssp.copy()  
SI_data_results_flows_exp_type = SI_data_results_flows_exp_type[['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year', 'Flows_exp']]
SI_data_results_flows_exp_type = SI_data_results_flows_exp_type.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year'])['Flows_exp'].sum().reset_index()
SI_data_results_flows_exp_type = SI_data_results_flows_exp_type.pivot_table(index=['ISO3_CODE', 'Scenario', 'Type', 'Year'], columns='Sensit', values='Flows_exp').reset_index()
SI_data_results_flows_exp_type = SI_data_results_flows_exp_type.rename(columns={'ISO3_CODE': 'SSP_region', 'Type': 'Class', 'mean': 'Flows_exp_mean', 'low': 'Flows_exp_low', 'high': 'Flows_exp_high'})
SI_data_results_flows_exp_type['Scenario'] = SI_data_results_flows_exp_type['Scenario'].replace(scenario_labels)
SI_data_results_flows_exp_type['SSP_region'] = SI_data_results_flows_exp_type['SSP_region'].str.replace('R12_', '', regex=False)
SI_data_results_flows_exp_type = SI_data_results_flows_exp_type[~SI_data_results_flows_exp_type['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_results_flows_exp_type = SI_data_results_flows_exp_type[['SSP_region', 'Scenario', 'Class', 'Year', 'Flows_exp_mean', 'Flows_exp_low', 'Flows_exp_high']]

SI_data_results_flows_maint_mat = stocks_forecast_comb_ssp.copy()  
SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat[['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year', 'Flows_maint']]
SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year'])['Flows_maint'].sum().reset_index()
SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat.pivot_table(index=['ISO3_CODE', 'Scenario', 'Material', 'Year'], columns='Sensit', values='Flows_maint').reset_index()
SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat.rename(columns={'ISO3_CODE': 'SSP_region', 'mean': 'Flows_maint_mean', 'low': 'Flows_maint_low', 'high': 'Flows_maint_high'})
SI_data_results_flows_maint_mat['Scenario'] = SI_data_results_flows_maint_mat['Scenario'].replace(scenario_labels)
SI_data_results_flows_maint_mat['SSP_region'] = SI_data_results_flows_maint_mat['SSP_region'].str.replace('R12_', '', regex=False)
SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat[~SI_data_results_flows_maint_mat['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat[['SSP_region', 'Scenario', 'Material', 'Year', 'Flows_maint_mean', 'Flows_maint_low', 'Flows_maint_high']]

SI_data_results_flows_maint_type = stocks_forecast_comb_ssp.copy()  
SI_data_results_flows_maint_type = SI_data_results_flows_maint_type[['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year', 'Flows_maint']]
SI_data_results_flows_maint_type = SI_data_results_flows_maint_type.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year'])['Flows_maint'].sum().reset_index()
SI_data_results_flows_maint_type = SI_data_results_flows_maint_type.pivot_table(index=['ISO3_CODE', 'Scenario', 'Type', 'Year'], columns='Sensit', values='Flows_maint').reset_index()
SI_data_results_flows_maint_type = SI_data_results_flows_maint_type.rename(columns={'ISO3_CODE': 'SSP_region', 'Type': 'Class', 'mean': 'Flows_maint_mean', 'low': 'Flows_maint_low', 'high': 'Flows_maint_high'})
SI_data_results_flows_maint_type['Scenario'] = SI_data_results_flows_maint_type['Scenario'].replace(scenario_labels)
SI_data_results_flows_maint_type['SSP_region'] = SI_data_results_flows_maint_type['SSP_region'].str.replace('R12_', '', regex=False)
SI_data_results_flows_maint_type = SI_data_results_flows_maint_type[~SI_data_results_flows_maint_type['Year'].isin([2020, 2021, 2022, 2023])]
SI_data_results_flows_maint_type = SI_data_results_flows_maint_type[['SSP_region', 'Scenario', 'Class', 'Year', 'Flows_maint_mean', 'Flows_maint_low', 'Flows_maint_high']]

SI_data_results_emiss = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
SI_data_results_emiss = SI_data_results_emiss[['Scenario_short', 'Region', 'Material', 'Unit'] + [str(year) for year in range(2025, 2061)]]
SI_data_results_emiss = SI_data_results_emiss.rename(columns={'Scenario_short': 'Scenario'})
SI_data_results_emiss['Region'] = SI_data_results_emiss['Region'].str.replace('R12_', '', regex=False)

SI_data_results_emiss = SI_data_results_emiss[SI_data_results_emiss['Region'] != 'World']

SI_data_results_emiss['Scenario'] = pd.Categorical(SI_data_results_emiss['Scenario'], categories=emiss_scn_order, ordered=True)
SI_data_results_emiss = SI_data_results_emiss.sort_values('Scenario')

SI_corresp = corresp_regions.copy()
SI_corresp = SI_corresp[['ISO3_CODE', 'country', 'region_code', 'SSP_Region']]
SI_corresp = SI_corresp.rename(columns={'ISO3_CODE': 'Country_ISO', 'country': 'Country_name', 'region_code': 'Income_level', 'SSP_Region': 'SSP_region'})
SI_corresp = SI_corresp.dropna()

sheets = [
    {
        "df": SI_data_fig_1a_1,
        "sheet_name": "Fig_1a_World_map",
        "title": "County-level total material stocks in mobility infrastructure  in 2024, absolute and per capita",
        "subtitle": "Unit: metric tons, metric tons per capita"
    },
    {
        "df": SI_data_fig_1a_2,
        "sheet_name": "Fig_1a_SSP_stocks",
        "title": "Absolute material stocks in mobility infrastructure in 2024, per infrastructure class and SSP region",
        "subtitle": "Unit: metric tons"
    },
    {
        "df": SI_data_fig_1bc,
        "sheet_name": "Fig_1bc_Boxplots",
        "title": "Country-level material stocks in mobility infrastructure in 2024",
        "subtitle": "Unit: metric tons per capita"
    },
    {
        "df": SI_data_fig_2a,
        "sheet_name": "Fig_2a_Global_stocks",
        "title": "Global material stocks in mobility infrastructure from 2024 to 2060 including uncertainty",
        "subtitle": "Unit: metric tons"    
        },
    {
        "df": SI_data_fig_2b,
        "sheet_name": "Fig_2b_SSP_index",
        "title": "Indexed material stocks in mobility infrastructure from 2024 to 2060 per SSP region",
        "subtitle": "Unit: metric tons, indexed (1 = 2024)"    
        },
    {
        "df": SI_data_fig_2c,
        "sheet_name": "Fig_2c_Stocks_change",
        "title": "Change in material stocks in mobility infrastructure in 2024 and 2060 per scenario, SSP region, material category and infrastructure class",
        "subtitle": "Unit: metric tons, percentage change (relative to 2024)"    
        },
    {
        "df": SI_data_fig_3a,
        "sheet_name": "Fig_3a_Cum_emiss",
        "title": "Cumulative embodied CO2 emissions in global mobility infrastructure stocks from 2024 to 2060 per scenario",
        "subtitle": "Unit: GtCO2"    
        },
    {
        "df": SI_data_fig_3b,
        "sheet_name": "Fig_3b_Cum_emiss_mat",
        "title": "Cumulative embodied CO2 emissions in global mobility infrastructure stocks from 2024 to 2060 per scenario and material contribution",
        "subtitle": "Unit: GtCO2"    
        },
    {
        "df": SI_data_results_stocks_mat,
        "sheet_name": "Rslt_Stocks_mat",
        "title": "Results: Material stocks in mobility infrastructure per SSP region and material category",
        "subtitle": "Unit: metric tons"    
        },
    {
        "df": SI_data_results_stocks_type,
        "sheet_name": "Rslt_Stocks_class",
        "title": "Results: Material stocks in mobility infrastructure per SSP region and infrastructure class",
        "subtitle": "Unit: metric tons"    
        },
    {
        "df": SI_data_results_flows_exp_mat,
        "sheet_name": "Rslt_Flows_exp_mat",
        "title": "Results: Material flows of mobility infrastructure expansion per SSP region and material category",
        "subtitle": "Unit: metric tons per annum"    
        },
    {
        "df": SI_data_results_flows_exp_type,
        "sheet_name": "Rslt_Flows_exp_class",
        "title": "Results: Material flows of mobility infrastructure expansion per SSP region and infrastructure class",
        "subtitle": "Unit: metric tons per annum"    
        },
    {
        "df": SI_data_results_flows_maint_mat,
        "sheet_name": "Rslt_Flows_maint_mat",
        "title": "Results: Material flows of mobility infrastructure maintenance and replacement per SSP region and material category",
        "subtitle": "Unit: metric tons per annum"    
        },
    {
        "df": SI_data_results_flows_maint_type,
        "sheet_name": "Rslt_Flows_maint_class",
        "title": "Results: Material flows of mobility infrastructure maintenance and replacement per SSP region and infrastructure class",
        "subtitle": "Unit: metric tons per annum"    
        },
    {
        "df": SI_data_results_emiss,
        "sheet_name": "Rslt_Emissions",
        "title": "Results: Global embodied CO2 emissions of mobility infrastructure per material category",
        "subtitle": "Unit: GtCO2 per annum"    
        },
    {
        "df": SI_corresp,
        "sheet_name": "Corresp_region",
        "title": "Correspondence table of country codes to country names and allocation to income level and SSP region",
        "subtitle": ""    
        }
]

output_path = "output/data/SI_fig_data.xlsx"

with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
    
    for sheet in sheets:
        pd.DataFrame().to_excel(writer, sheet_name=sheet["sheet_name"], index=False, header=False)

wb = load_workbook(output_path)

for sheet in sheets:
    
    df = sheet["df"]
    ws = wb[sheet["sheet_name"]]

    ws.cell(row=1, column=1, value=sheet["title"]).font = Font(bold=True)
    ws.cell(row=2, column=1, value=sheet["subtitle"])

    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), start=4):
        for c_idx, value in enumerate(row, start=1):
            ws.cell(row=r_idx, column=c_idx, value=value)

    ws.freeze_panes = 'A5'

wb.save(output_path)

#%% Clean-up and notes
#%%% Clean-up
# Delete redundant intermediate variables

variables_to_keep = { 
    'scenarios_overview_stocks',
    'scenarios_overview_stocks_roads',
    'scenarios_overview_stocks_rail',
    'scenarios_overview_flows',
    'scenarios_overview_flows_exp',
    'scenarios_overview_flows_maint',
    'stocks_forecast_comb_aggr',
    'stocks_forecast_comb_ssp',
    'stocks_forecast_MESSAGE',
    'stocks_forecast_ScP1', 
    'stocks_forecast_ScP2',
    'stocks_forecast_ScP3',
    'stocks_forecast_ScP4',
    'stocks_forecast_ScP5',
    'stocks_forecast_ScP6',
    'stocks_forecast_ScP7',
    'corresp_regions',
    'corresp_types',
    'input_pop',
    'scenario_labels',
    'col_mat',
    'ord_mat',
    'col_typ',
    'col_typ_aggr',
    'ord_typ',
    'ord_typ_aggr',
    'col_inc',
    'ord_inc',
    'col_ssp',
    'ord_ssp',
    'ord_ssp_box',
    'col_scen',
    'linetype_scen',
    'select_sensit',
    'fig_width',
    'fig_height',
    'font_size_norm',
    'font_size_small',
    'sensit_levels',
    'scenarios_to_plot',
    'scenario_labels',
    'os',
    'np',
    'pd',
    'plt',
    'ticker',
    'gridspec',
    'LinearSegmentedColormap',
    'sns',
    'gpd'}

current_globals = globals().copy()

for var_name in current_globals:
    if var_name not in variables_to_keep and var_name not in {'__name__', '__doc__', '__builtins__'}:
        del globals()[var_name]

#%%% Data filter

# Scenario-specific filter

# # Scenario comparison (total)

# zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Scenario'] == 'ScP1']
# zfilt = zfilt[zfilt['Year'] == 2060]
# zfilt = zfilt.groupby(['Scenario', 'Year', 'Sensit'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# # Region

# zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# zfilt = zfilt[zfilt['ISO3_CODE'] == 'R12_SAS']
# zfilt = zfilt[zfilt['Scenario'] == 'ScP2']
# zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# # Material

# zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# zfilt = zfilt[zfilt['Material'] == 'iron_steel']
# zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt.groupby(['Material', 'Scenario', 'Year', 'Type'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# # Type

# # stocks_forecast_comb_ssp['Type'].unique()

# zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'high']
# zfilt = zfilt[zfilt['Type'].isin(['Subway_underground', 'Subway_elevated', 'Subway_groundlevel', 'Subway_station'])]
# zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt.groupby(['Scenario', 'Year'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# Material/Type_pub filter (calcultate share)

# zfilt_corresp = corresp_types[['Type_new', 'Type_pub']]
# zfilt_corresp = zfilt_corresp.rename(columns={'Type_new': 'Type'})

# zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt[zfilt['Material'].isin(['iron_steel'])]
# zfilt = pd.merge(zfilt, zfilt_corresp, on=['Type'], how='inner')
# zfilt = zfilt[zfilt['Type_pub'].isin(['Rail'])]
# zfilt = zfilt.groupby(['Scenario', 'Year', 'Material', 'Type_pub'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt[zfilt['Material'].isin(['iron_steel'])]
# zfilt = zfilt.groupby(['Scenario', 'Year', 'Material'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# # Country filter

stocks_forecast_comb_aggr['Type'].unique()

zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Sensit'] == 'mean']
zfilt = zfilt[zfilt['ISO3_CODE'] == 'FJI']
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt[zfilt['Type'] == 'Railway_station']
zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
print(zfilt)


# # Scenario comparison filter

# zfilt = stocks_forecast_comb[stocks_forecast_comb['Sensit'] == 'mean']
# zfilt = zfilt[zfilt['ISO3_CODE'] == 'IND']
# zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# zfilt = zfilt[zfilt['Year'] == 2024]
# zfilt = zfilt[zfilt['Type'] == 'rail_railway']
# zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# print(zfilt)

# # Scenario comparison filter (per capita)

input_pop_2024 = input_pop[input_pop['Year'] == 2024]
input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Sensit'] == 'mean']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt.groupby(['ISO3_CODE', 'Sensit', 'Year'])[['Stocks']].sum().reset_index()
zfilt = pd.merge(zfilt, input_pop_2024, on=['ISO3_CODE', 'Year'], how='inner')
zfilt['Stocks_cap'] = zfilt['Stocks'] / zfilt['Pop_2024'] 
print(zfilt)

# # Top 10 countries with most change in material stocks (2024-2060)

# zfilt_2024 = stocks_forecast_comb[(stocks_forecast_comb['Year'] == 2024) & (stocks_forecast_comb['Scenario'] == 'ScP2')]
# zfilt_2060 = stocks_forecast_comb[(stocks_forecast_comb['Year'] == 2060) & (stocks_forecast_comb['Scenario'] == 'ScP2')]
# stocks_2024 = zfilt_2024.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# stocks_2060 = zfilt_2060.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# stocks_comparison = pd.merge(stocks_2024, stocks_2060, on=['ISO3_CODE', 'Scenario'], suffixes=('_2024', '_2060'))
# stocks_comparison['Stock_Change_Gt'] = (stocks_comparison['Stocks_2060'] - stocks_comparison['Stocks_2024']) / 1e9
# stocks_comparison['Unit'] = 'Gt'
# stocks_comparison_sorted = stocks_comparison.sort_values(by='Stock_Change_Gt', ascending=False)
# top_10_countries = stocks_comparison_sorted[['ISO3_CODE', 'Scenario', 'Stocks_2024', 'Stocks_2060', 'Stock_Change_Gt', 'Unit']].head(10)
# print(top_10_countries)

# # Total stocks and flows in year X (per scenario)

# rslt_global_total_yr = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# rslt_global_total_yr = rslt_global_total_yr[rslt_global_total_yr['Year'] == 2060]
# rslt_global_total_yr = rslt_global_total_yr.groupby(['Scenario', 'Year', 'Sensit'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# rslt_global_total_yr['Flows_total'] = rslt_global_total_yr['Flows_exp'] + rslt_global_total_yr['Flows_maint'] 
# rslt_global_total_yr.to_excel('output/data/filter/rslt_global_total_yr.xlsx', index=False)
# print(rslt_global_total_yr)

# # Stocks percentage change

# rslt_global_total_change = stocks_forecast_comb_ssp[(stocks_forecast_comb_ssp['Scenario'] == 'ScP7') & (stocks_forecast_comb_ssp['Sensit'] == 'mean')] 
# rslt_global_total_change = rslt_global_total_change[rslt_global_total_change['Year'].isin([2024, 2060])].groupby(['Year'])[['Stocks']].sum().reset_index()
# rslt_global_total_change = rslt_global_total_change.set_index('Year').T
# rslt_global_total_change['Percentage Change'] = ((rslt_global_total_change[2060] - rslt_global_total_change[2024]) / rslt_global_total_change[2024] * 100)
# rslt_global_total_change = rslt_global_total_change.reset_index(drop=True)
# print(rslt_global_total_change)

# # Stocks and flows per material in 2024

# rslt_global_mat_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# rslt_global_mat_2024 = rslt_global_mat_2024[rslt_global_mat_2024['Year'] == 2024]
# rslt_global_mat_2024 = rslt_global_mat_2024.groupby(['Scenario', 'Year', 'Sensit', 'Material'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# rslt_global_mat_2024.to_excel('output/data/filter/rslt_global_mat_2024.xlsx', index=False)

# # Stocks and flows per type in 2024

# rslt_global_type_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# rslt_global_type_2024 = rslt_global_type_2024[rslt_global_type_2024['Year'] == 2024]
# rslt_global_type_2024 = rslt_global_type_2024.groupby(['Scenario', 'Year', 'Sensit', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# rslt_global_type_2024.to_excel('output/data/filter/rslt_global_type_2024.xlsx', index=False)

# # Stocks and flows per material in 2060

# rslt_global_mat_2060 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Year'] == 2060]
# rslt_global_mat_2060 = rslt_global_mat_2060.groupby(['Scenario', 'Year', 'Sensit', 'Material'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# rslt_global_mat_2060.to_excel('output/data/filter/rslt_global_mat_2060.xlsx', index=False)

# # Stocks and flows per type in 2060

# rslt_global_type_2060 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Year'] == 2060]
# rslt_global_type_2060 = rslt_global_type_2060.groupby(['Scenario', 'Year', 'Sensit', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# rslt_global_type_2060.to_excel('output/data/filter/rslt_global_type_2060.xlsx', index=False)

# # Dataframe comparison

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

#%%% Notes

# Limitations
## Sc3: Pop density: Low because national 2024 stocks aggregated across bins mostly lower than national 2060 stocks (currently, if lower, ref 2060 are used): issue is that convergence occurs within a year (2024) as no bins are available for 2060 (consequently, ref 2060 will almost always be higher) - leave out for now?
## Sc4: If OECD-ITF data is availably at country-level, then modal shifts can be modelled properly; currently only change in shares of stocks per type in total stocks can be depicted
## Sc5: Assumes a standard incraese in lifetime due to reduced traffic volume
## Sc5: Roads are first reduced due to lower traffic volume, so lifetime increase should not be necessary because traffic remains the same on existing roads (limitation due to using vkm for forecasting road stocks)
## Sc5: Prospective stocks in 2060 are set (If set to zero, we would have active demolition) - check
## Sc5: Reduction threshold is 2025 levels (no absolute reduction in parking stocks): Can be changed to active demolition - check if viable
## Currently, only global MI factors are varied for uncertainty (national factors not varied)
## Check ScP7 and 8 too low for visualisation in stocks -> check if relevant for emissions, otherwise leave out

# Literature to cite:
## Funke et al. 2019 How much charging infrastructure do electric vehicles need? A review of the evidence and international comparison
## Next steps: additional asphalt technologies https://www.sciencedirect.com/science/article/abs/pii/S0921344924006700
## Next steps: derive relationship of past network expansion and vehicle-km and use in projections (delay in construction)