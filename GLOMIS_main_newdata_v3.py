# !/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jun  4 09:16:27 2024
GLOBAL MOBILTIY INFRASTRUCTURE STOCKS (GLOMIS)
MAIN MODEL CODE
@author: andrebaumgart
"""
# Update March 2026: once new categories are added, use new area data and intensities (input_MI_new) -> # If Value = nan, use default instead. 
# Remove airports from OurAirports once combined with OSM update
# Chang model: If MobReduct is combined with LTI, disable vkm_reduct-induced LT extension and use LTI extension instead

#%% Packages

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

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
    country_data = country_data.set_index('Year').reindex(full_years)
    
    numeric_cols = country_data.select_dtypes(include=['number']).columns
    country_data[numeric_cols] = country_data[numeric_cols].interpolate(method='linear')

    country_data = country_data.reset_index()
    country_data['ISO3_CODE'] = code
    
    input_pop = pd.concat([input_pop, country_data])

input_pop = input_pop.rename(columns={'index': 'Year', 'Population': 'Pop'})
input_pop['Pop'] = input_pop['Pop'] * 1e6

#%% Data inputs 
#%%% Inventory data 

input_OSM_areas_mean = pd.read_parquet(os.path.join(main_path, 'input/OSM_inputs/global_mobility_infrastructure_by_region.parquet'), engine='pyarrow') # OpenStreetMaps areas 
input_invent_runways = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/runways.xlsx'), sheet_name='runways') # OurAirports inventory data 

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

input_MI = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs.xlsx'), sheet_name='MI_GLOMIS', dtype={'Value': 'float32'}) # Material intensity factors: t/m2 

def reshape_input_MI(df):
    
    surfaces =  df.iloc[0]
    materials = df.iloc[1]
    data_df =   df.iloc[2:].reset_index(drop=True)
    
    id_vars =    ['ISO3_CODE', 'category_OSM']
    id_vars =    [col for col in id_vars if col in data_df.columns]
    value_vars = [col for col in data_df.columns if col not in id_vars]

    melted = pd.melt(data_df, id_vars=id_vars, value_vars=value_vars, var_name='original_col', value_name='value')
    
    melted['Surface'] =  melted['original_col'].map(surfaces)
    melted['Material'] = melted['original_col'].map(materials)
    
    melted['Uncertainty'] = melted['original_col'].apply(
        lambda x: 'mean' if x == 'mean' or x.startswith('mean.') else 
                  ('low'  if x == 'low'  or x.startswith('low.')  else 
                  ('high' if x == 'high' or x.startswith('high.') else None)))
    
    melted = melted.dropna(subset=['Uncertainty']).drop('original_col', axis=1)
    
    return melted[id_vars + ['Uncertainty', 'Surface', 'Material', 'value']]

input_MI = reshape_input_MI(input_MI)
input_MI = input_MI.rename(columns={'value': 'MI'})

input_MI = input_MI.pivot_table(index=['ISO3_CODE', 'category_OSM', 'Surface', 'Material'], columns='Uncertainty', values='MI').reset_index()
input_MI.columns.name = None
input_MI = input_MI.rename(columns={'mean': 'MI', 'low': 'MI_low', 'high': 'MI_high'})

input_MI.to_excel('input/input_MI.xlsx', index=False)

## OLD - REMOVE START (IF REMOVED; IMPLEMENT SURFACE CORRECTLY BELOW: SEE BACKUP WHERE ALREADY INSTALLED)

input_MI = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs_alt.xlsx'), sheet_name='Input_MI', dtype={'Value': 'float32'}) # Material intensity factors: t/m2 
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

## OLD - REMOVE END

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

scenario_select = 'BAU-SSP2-baseline-SSP2-CT-BAU' # MESSAGEix-Transport scenario used as reference

# The new MESSAGEix-Transport output uses new names for freight; rename them to the names used throughout this script
vkm_var_rename = {'Energy Service|Transportation|Vehicle|Transport F Road Vehicle': 'Energy Service|Transportation|Truck',
                  'Energy Service|Transportation|Vehicle|Transport F Rail Vehicle': 'Energy Service|Transportation|F Rail'}

input_vkm_mess = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis_alt.xlsx')) # MESSAGEix-Transport data
input_vkm_mess = input_vkm_mess[input_vkm_mess['scenario'] == scenario_select]
input_vkm_mess['variable'] = input_vkm_mess['variable'].replace(vkm_var_rename)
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

input_vkm_mess

input_vkm_mess_proxy = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis_alt.xlsx'), sheet_name='Proxy') # Forecasting proxies (infrastructure-specific OECD-ITF indicator combinations)

for _new, _old in vkm_var_rename.items(): # Same renaming in the proxy definitions (in case the Proxy sheet already uses the new names)
    input_vkm_mess_proxy['variable'] = input_vkm_mess_proxy['variable'].astype(str).str.replace(_new, _old, regex=False)

# Check: every variable named in the Proxy sheet must exist in the vkm data (otherwise it is silently ignored)
_proxy_vars = {x.strip().replace('"', '') for v in input_vkm_mess_proxy['variable'].dropna() for x in str(v).split(';')}
_missing = sorted(_proxy_vars - set(input_vkm_mess['variable'].unique()))
if _missing:
    print('WARNING: Proxy variables not found in vkm data (ignored):', _missing)

# Electric mobility (e-vkm)

input_vkm_e = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis_alt.xlsx')) # MESSAGEix-Transport electric vkm data
input_vkm_e = input_vkm_e[input_vkm_e['scenario'] == scenario_select]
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

input_MI_runways = input_MI[['Region_MI', 'ISO3_CODE', 'Type', 'Material', 'MI', 'MI_low', 'MI_high']]

invent_runways_trans =  pd.merge(invent_runways_trans, corresp_regions[['ISO3_CODE', 'Region_MI']], on=['ISO3_CODE'], how='inner')
invent_runways_stocks = pd.merge(invent_runways_trans, input_MI_runways, on=['Region_MI', 'ISO3_CODE', 'Type'], how='inner')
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

used_global = invent_OSM_stocks_MI['MI'].isna()   # rows that will fall back to Global MI

invent_OSM_stocks_MI['MI'] =      invent_OSM_stocks_MI['MI'].fillna(invent_OSM_stocks_MI['MI_global'])
invent_OSM_stocks_MI['MI_low'] =  invent_OSM_stocks_MI['MI_low'].fillna(invent_OSM_stocks_MI['MI_low_global'])
invent_OSM_stocks_MI['MI_high'] = invent_OSM_stocks_MI['MI_high'].fillna(invent_OSM_stocks_MI['MI_high_global'])

# >>> CHANGE A: Unpaved-share correction of Global asphalt MI for AFR, LAM and all low-income (LI) countries
paved_share = {'motorway': 0.5, 'primary': 0.4, 'secondary': 0.3, 'tertiary': 0.2,
               'local': 0.1, 'track': 0.0}   # share of paved (asphalt) road area by OSM category

unpaved_iso = corresp_regions.loc[corresp_regions['SSP_R12'].isin(['R12_AFR', 'R12_LAM'])
                                  | (corresp_regions['region_code'] == 'LI'), 'ISO3_CODE']

adj = (used_global
       & invent_OSM_stocks_MI['ISO3_CODE'].isin(unpaved_iso)
       & (invent_OSM_stocks_MI['Material'] == 'asphalt'))
factor = invent_OSM_stocks_MI['Type'].map(paved_share).fillna(1.0)   # unlisted types unchanged

for c in ['MI', 'MI_low', 'MI_high']:
    invent_OSM_stocks_MI.loc[adj, c] = (invent_OSM_stocks_MI.loc[adj, c] * factor[adj]).astype(invent_OSM_stocks_MI[c].dtype)
# <<< END CHANGE A

invent_OSM_stocks_MI['Stocks_parquet'] = invent_OSM_stocks_MI['Stocks']   # keep old value for comparison (optional)

invent_OSM_stocks_MI['Stocks']      = invent_OSM_stocks_MI['Area']      * invent_OSM_stocks_MI['MI']
invent_OSM_stocks_MI['Stocks_low']  = invent_OSM_stocks_MI['Area_low']  * invent_OSM_stocks_MI['MI_low']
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
    aggregated = filtered_vkm_mess.groupby(['Year', 'region'])['Vkm'].sum().reset_index() # FIX: use the proxy-filtered vkm (was: all variables summed)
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

# >>> CHANGE B: Construction/planning delay between vkm growth and infrastructure expansion.
# First-order exponential filter on vkm per (ISO3_CODE, Type, Material), time constant by income group.
# The filter runs from 2020 and is then rescaled so that Vkm_eff(2024) = Vkm(2024), i.e. 2024 stocks match the inventory.

lag_years = {'HI': 15, 'UMI': 10, 'LMI': 10, 'LI': 5}   # years
lag_country_override = {'CHN': 5}                        # China: fast, state-led expansion (UMI default: 10)

stocks_base_vkm_mess = stocks_base_vkm_mess.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
stocks_base_vkm_mess['lag'] = stocks_base_vkm_mess['region_code'].map(lag_years).fillna(0)
stocks_base_vkm_mess['lag'] = stocks_base_vkm_mess['ISO3_CODE'].map(lag_country_override).fillna(stocks_base_vkm_mess['lag']).astype('float32')

stocks_base_vkm_mess = stocks_base_vkm_mess.sort_values(['ISO3_CODE', 'Type', 'Material', 'Year']).reset_index(drop=True)

def _lag_filter(v, yrs, lag):
    # Steady-state start: assume the 2020-2025 vkm growth rate also applied before 2020, so the delayed path
    # already lags actual vkm in 2020 (otherwise expansion starts near zero and ramps up over the first years).
    v = v.astype('float64')
    out = v.copy()
    if lag > 0 and len(v) > 1:
        i0 = np.where(yrs == 2020)[0]
        i5 = np.where(yrs == 2025)[0]
        g = 0.0
        if len(i0) and len(i5) and v[i0[0]] > 0 and v[i5[0]] > 0:
            g = max((v[i5[0]] / v[i0[0]]) ** (1 / 5) - 1, 0.0)   # annual growth 2020-2025 (no negative growth)
        start = i0[0] if len(i0) else 0
        out[start] = v[start] * (1 + g) / (1 + lag * g)            # steady-state ratio of delayed to actual vkm
        for t in range(start + 1, len(out)):
            out[t] = out[t-1] + (v[t] - out[t-1]) / lag
    return out

_grp_cols = ['ISO3_CODE', 'Type', 'Material']
_vkm_eff = np.empty(len(stocks_base_vkm_mess))
_vkm_arr = stocks_base_vkm_mess['Vkm'].to_numpy()
_yrs_arr = stocks_base_vkm_mess['Year'].to_numpy()
for _, idx in stocks_base_vkm_mess.groupby(_grp_cols, sort=False).indices.items():
    _vkm_eff[idx] = _lag_filter(_vkm_arr[idx], _yrs_arr[idx], float(stocks_base_vkm_mess['lag'].iloc[idx[0]]))
stocks_base_vkm_mess['Vkm_eff'] = _vkm_eff

# Re-anchor to 2024 inventory
_is24 = stocks_base_vkm_mess['Year'] == 2024
_keys = [stocks_base_vkm_mess[c] for c in _grp_cols]
_v24 =   stocks_base_vkm_mess['Vkm'].where(_is24).groupby(_keys).transform('max')
_eff24 = stocks_base_vkm_mess['Vkm_eff'].where(_is24).groupby(_keys).transform('max')
_anchor = (_v24 / _eff24).replace([np.inf, -np.inf], np.nan).fillna(1.0)
stocks_base_vkm_mess['Vkm_eff'] = (stocks_base_vkm_mess['Vkm_eff'] * _anchor).astype('float32')

stocks_base_vkm_mess['Area'] =        stocks_base_vkm_mess['Vkm_eff'] * stocks_base_vkm_mess['Area_ratio']
stocks_base_vkm_mess['Area_low'] =    stocks_base_vkm_mess['Vkm_eff'] * stocks_base_vkm_mess['Area_low_ratio']
stocks_base_vkm_mess['Area_high'] =   stocks_base_vkm_mess['Vkm_eff'] * stocks_base_vkm_mess['Area_high_ratio']
stocks_base_vkm_mess['Stocks'] =      stocks_base_vkm_mess['Vkm_eff'] * stocks_base_vkm_mess['Stocks_ratio']
stocks_base_vkm_mess['Stocks_low'] =  stocks_base_vkm_mess['Vkm_eff'] * stocks_base_vkm_mess['Stocks_low_ratio']
stocks_base_vkm_mess['Stocks_high'] = stocks_base_vkm_mess['Vkm_eff'] * stocks_base_vkm_mess['Stocks_high_ratio']

stocks_base_vkm_mess = stocks_base_vkm_mess.drop(columns=['lag', 'Vkm_eff', 'region_code'])
del _is24, _keys, _v24, _eff24, _anchor, _vkm_eff
# <<< END CHANGE B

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

epsilon = 1e-10
stocks_DSC_calc_shares['Area_cap_share'] =        stocks_DSC_calc_shares['Area_cap']        / (stocks_DSC_calc_shares['Area_cap_total']        + epsilon)
stocks_DSC_calc_shares['Area_low_cap_share'] =    stocks_DSC_calc_shares['Area_low_cap']    / (stocks_DSC_calc_shares['Area_low_cap_total']    + epsilon)
stocks_DSC_calc_shares['Area_high_cap_share'] =   stocks_DSC_calc_shares['Area_high_cap']   / (stocks_DSC_calc_shares['Area_high_cap_total']   + epsilon)
stocks_DSC_calc_shares['Stocks_cap_share'] =      stocks_DSC_calc_shares['Stocks_cap']      / (stocks_DSC_calc_shares['Stocks_cap_total']      + epsilon)
stocks_DSC_calc_shares['Stocks_low_cap_share'] =  stocks_DSC_calc_shares['Stocks_low_cap']  / (stocks_DSC_calc_shares['Stocks_low_cap_total']  + epsilon)
stocks_DSC_calc_shares['Stocks_high_cap_share'] = stocks_DSC_calc_shares['Stocks_high_cap'] / (stocks_DSC_calc_shares['Stocks_high_cap_total'] + epsilon)

stocks_DSC_calc_shares = stocks_DSC_calc_shares.loc[:, ['ISO3_CODE', 'Year', 'Pop', 'Type', 'Material', 'Area_cap_share', 'Area_low_cap_share', 'Area_high_cap_share', 'Stocks_cap_share', 'Stocks_low_cap_share', 'Stocks_high_cap_share']]

stocks_DSC_calc_ty = stocks_DSC_calc_total.copy()
stocks_DSC_calc_ty[['Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Stocks_cap_total', 'Stocks_low_cap_total', 'Stocks_high_cap_total']] = stocks_DSC_calc_ty[['Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Stocks_cap_total', 'Stocks_low_cap_total', 'Stocks_high_cap_total']].astype('float64') # avoid float32 assignment error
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

input_vkm_mess_sc['Mod'] = pd.NA
condition = (input_vkm_mess_sc['Year'] == 2060) & (input_vkm_mess_sc['Vkm'] != input_vkm_mess_sc['Vkm_sc'])
input_vkm_mess_sc.loc[condition, 'Mod'] = 'sc'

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

stocks_base_vkm_mess_sc['Vkm'] = pd.to_numeric(stocks_base_vkm_mess_sc['Vkm'], errors='coerce').astype('float32')

condition = stocks_base_vkm_mess_sc['Year'] == 2060

assignments = [
    ('Area',        'Area_ratio'),
    ('Area_low',    'Area_low_ratio'),
    ('Area_high',   'Area_high_ratio'),
    ('Stocks',      'Stocks_ratio'),
    ('Stocks_low',  'Stocks_low_ratio'),
    ('Stocks_high', 'Stocks_high_ratio')]

for target, ratio in assignments:
    stocks_base_vkm_mess_sc.loc[condition, target] = (
        stocks_base_vkm_mess_sc.loc[condition, ratio] * 
        stocks_base_vkm_mess_sc.loc[condition, 'Vkm']).astype('float32').values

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

#%%%%%% Lifetime Extension (Independent) - ScP8

# Define lifetime extension factors

lifetime_multiplier = {
    ('Motorway',            'asphalt'):     1.10,
    ('Motorway',            'concrete'):    1.10,
    ('Motorway_bridge',     'asphalt'):     1.10,
    ('Motorway_tunnel',     'asphalt'):     1.10,
    
    ('Primary',             'asphalt'):     1.20,
    ('Primary',             'concrete'):    1.20,
    ('Secondary',           'asphalt'):     1.20,
    ('Secondary',           'concrete'):    1.20,
    ('Tertiary',            'asphalt'):     1.20,
    ('Tertiary',            'concrete'):    1.20,
    ('Local',               'asphalt'):     1.20,
    ('Local',               'concrete'):    1.20,
    ('Rural',               'asphalt'):     1.20,
    ('Rural',               'concrete'):    1.20,
    ('Primary_bridge',      'asphalt'):     1.20,
    ('Secondary_bridge',    'asphalt'):     1.20,
    ('Tertiary_bridge',     'asphalt'):     1.20,
    ('Local_bridge',        'asphalt'):     1.20,
    ('Rural_bridge',        'asphalt'):     1.20,
    ('Primary_tunnel',      'asphalt'):     1.20,
    ('Secondary_tunnel',    'asphalt'):     1.20,
    ('Tertiary_tunnel',     'asphalt'):     1.20,
    ('Local_tunnel',        'asphalt'):     1.20,
    ('Rural_tunnel',        'asphalt'):     1.20,
    
    ('Parking_surface',     'asphalt'):     1.25,
    ('Parking_surface',     'concrete'):    1.25,
    ('Parking_building',    'asphalt'):     1.25,
    ('Parking_underground', 'asphalt'):     1.25,
    
    ('Railway',             'steel'):       1.15,
}

# Define wearing course multipliers

wc_LT_hc_multiplier = 1.10

# >>> CHANGE C: Income-group-specific lifetime multiplier (longer maintenance intervals), applies to body and
# wearing-course lifetimes of all materials and all sensitivities: +50% HI/UMI, +25% LMI/LI; China: no extension
lt_income_multiplier = {'HI': 1.5, 'UMI': 1.5, 'LMI': 1.25, 'LI': 1.25}   # missing region codes default to 1.0
lt_country_override = {'CHN': 1.0}   # China: young, heavily loaded network with short resurfacing cycles

def lt_region_mult(df):
    mult = df['region_code'].map(lt_income_multiplier).fillna(1.0)
    return df['ISO3_CODE'].map(lt_country_override).fillna(mult)
# <<< END CHANGE C
wc_LT_lc_multiplier = 1.20

def apply_lifetime_extension_to_scenario(df, input_LT_base, corresp_regions, wc_ratio, wc_LT_lc, wc_LT_hc):

    df = df.copy()
    df['Year'] = df['Year'].astype(int)
    df = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on='ISO3_CODE', how='left')
    
    input_LT_extended = input_LT_base.copy()
    
    extended_types = set()
    
    for idx, row in input_LT_extended.iterrows():
        type_name = row['Type']
        material = row['Material']
        key = (type_name, material)
        
        if key in lifetime_multiplier:
            multiplier = lifetime_multiplier[key]
            input_LT_extended.loc[idx, 'LT']      *= multiplier
            input_LT_extended.loc[idx, 'LT_low']  *= multiplier
            input_LT_extended.loc[idx, 'LT_high'] *= multiplier
            extended_types.add(type_name) 
    
    wc_LT_lc_extended = wc_LT_lc
    wc_LT_hc_extended = wc_LT_hc
    
    # Analogous wearing course
    
    if any(t in extended_types for t in ['Motorway', 'Motorway_bridge', 'Motorway_tunnel']):
        multiplier = lifetime_multiplier.get(('Motorway', 'asphalt'), wc_LT_hc_multiplier) 
        wc_LT_hc_extended = wc_LT_hc * multiplier
        print(f"  Extended high-class wearing course lifetime: {wc_LT_hc} → {wc_LT_hc_extended:.1f} years")
    
    if any(t in extended_types for t in ['Primary', 'Secondary', 'Tertiary', 'Primary_bridge', 'Secondary_bridge', 'Tertiary_bridge', 'Primary_tunnel', 'Secondary_tunnel', 'Tertiary_tunnel', 'Local', 'Rural', 'Local_bridge', 'Rural_bridge', 'Parking_surface', 'Parking_building', 'Parking_underground']):
        multiplier = lifetime_multiplier.get(('Local', 'asphalt'), wc_LT_lc_multiplier)
        wc_LT_lc_extended = wc_LT_lc * multiplier
        print(f"  Extended low-class wearing course lifetime: {wc_LT_lc} → {wc_LT_lc_extended:.1f} years")
    
    def select_lt(row):
        if row['Sensit'] == 'low':
            return row['LT_high']
        elif row['Sensit'] == 'high':
            return row['LT_low']  # Low-flow bound: low stocks + long lifetimes; high-flow bound: high stocks + short lifetimes
        else:
            return row['LT']
    
    list_lc = ['Primary', 'Secondary', 'Tertiary', 'Local', 'Rural', 'Primary_bridge', 'Secondary_bridge', 'Tertiary_bridge', 'Local_bridge', 'Rural_bridge', 'Primary_tunnel', 'Secondary_tunnel', 'Tertiary_tunnel', 'Local_tunnel', 'Rural_tunnel', 'Parking_surface', 'Parking_building', 'Parking_underground']
    list_hc = ['Motorway', 'Motorway_bridge', 'Motorway_tunnel']
    
    # Process low class asphalt with extended wearing course lifetime
    asph_lc = df[(df['Material'] == 'asphalt') & (df['Type'].isin(list_lc))].copy()
    if not asph_lc.empty:
        asph_lc = pd.merge(asph_lc, input_LT_extended, on=['Region_LT', 'Type', 'Material'], how='inner')
        asph_lc['LT_mult'] = lt_region_mult(asph_lc) # CHANGE C
        asph_lc['Adjusted_LT'] = asph_lc.apply(select_lt, axis=1) * asph_lc['LT_mult'] # CHANGE C
        asph_lc['Flows_maint'] = (((asph_lc['Stocks'] - asph_lc['Flows_exp']) * (1 - wc_ratio)) * (1 / asph_lc['Adjusted_LT'])) + \
                                  (((asph_lc['Stocks'] - asph_lc['Flows_exp']) * (wc_ratio)) * (1 / (wc_LT_lc_extended * asph_lc['LT_mult']))) # CHANGE C  
        asph_lc = asph_lc.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT', 'Region_LT', 'LT_mult'])
    
    # Process high class asphalt with extended wearing course lifetime
    asph_hc = df[(df['Material'] == 'asphalt') & (df['Type'].isin(list_hc))].copy()
    if not asph_hc.empty:
        asph_hc = pd.merge(asph_hc, input_LT_extended, on=['Region_LT', 'Type', 'Material'], how='inner')
        asph_hc['LT_mult'] = lt_region_mult(asph_hc) # CHANGE C
        asph_hc['Adjusted_LT'] = asph_hc.apply(select_lt, axis=1) * asph_hc['LT_mult'] # CHANGE C
        asph_hc['Flows_maint'] = (((asph_hc['Stocks'] - asph_hc['Flows_exp']) * (1 - wc_ratio)) * (1 / asph_hc['Adjusted_LT'])) + \
                                  (((asph_hc['Stocks'] - asph_hc['Flows_exp']) * (wc_ratio)) * (1 / (wc_LT_hc_extended * asph_hc['LT_mult']))) # CHANGE C  
        asph_hc = asph_hc.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT', 'Region_LT', 'LT_mult'])
    
    # Keep other materials unchanged
    other = df[df['Material'] != 'asphalt'].copy()
    if not other.empty:
        other = pd.merge(other, input_LT_extended, on=['Region_LT', 'Type', 'Material'], how='inner')
        other['LT_mult'] = lt_region_mult(other) # CHANGE C
        other['Adjusted_LT'] = other.apply(select_lt, axis=1) * other['LT_mult'] # CHANGE C
        other['Flows_maint'] = (other['Stocks'] - other['Flows_exp']) * (1 / other['Adjusted_LT'])
        other = other.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT', 'Region_LT', 'LT_mult'])
    
    # Combine results
    result = pd.concat([asph_lc, asph_hc, other], ignore_index=True)
    result['Flows_maint'] = result['Flows_maint'].fillna(0)
    result['Flows_total'] = result['Flows_exp'] + result['Flows_maint']
    
    return result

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
            return row['LT_high']
        
        elif row['Sensit'] == 'high':
            return row['LT_low']  # Low-flow bound: low stocks + long lifetimes; high-flow bound: high stocks + short lifetimes
        
        else:  
            return row['LT']
    
    # Low class
    stocks_forecast_asph_lc = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph_lc = stocks_forecast_asph_lc[stocks_forecast_asph_lc['Material'] == 'asphalt']
    stocks_forecast_asph_lc = stocks_forecast_asph_lc[stocks_forecast_asph_lc['Type'].isin(list_lc)]
    stocks_forecast_asph_lc = pd.merge(stocks_forecast_asph_lc, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    
    stocks_forecast_asph_lc['LT_mult'] = lt_region_mult(stocks_forecast_asph_lc) # CHANGE C
    stocks_forecast_asph_lc['Adjusted_LT'] = stocks_forecast_asph_lc.apply(select_lt, axis=1) * stocks_forecast_asph_lc['LT_mult'] # CHANGE C
    stocks_forecast_asph_lc['Flows_maint'] = (((stocks_forecast_asph_lc['Stocks'] - stocks_forecast_asph_lc['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph_lc['Adjusted_LT'])) + (((stocks_forecast_asph_lc['Stocks'] - stocks_forecast_asph_lc['Flows_exp']) * (wc_ratio)) * (1 / (wc_LT_lc * stocks_forecast_asph_lc['LT_mult']))) # CHANGE C
    stocks_forecast_asph_lc = stocks_forecast_asph_lc.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT', 'LT_mult'])
    
    # High class
    stocks_forecast_asph_hc = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_asph_hc = stocks_forecast_asph_hc[stocks_forecast_asph_hc['Material'] == 'asphalt']
    stocks_forecast_asph_hc = stocks_forecast_asph_hc[stocks_forecast_asph_hc['Type'].isin(list_hc)]
    stocks_forecast_asph_hc = pd.merge(stocks_forecast_asph_hc, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    
    stocks_forecast_asph_hc['LT_mult'] = lt_region_mult(stocks_forecast_asph_hc) # CHANGE C
    stocks_forecast_asph_hc['Adjusted_LT'] = stocks_forecast_asph_hc.apply(select_lt, axis=1) * stocks_forecast_asph_hc['LT_mult'] # CHANGE C
    stocks_forecast_asph_hc['Flows_maint'] = (((stocks_forecast_asph_hc['Stocks'] - stocks_forecast_asph_hc['Flows_exp']) * (1 - wc_ratio)) * (1 / stocks_forecast_asph_hc['Adjusted_LT'])) + (((stocks_forecast_asph_hc['Stocks'] - stocks_forecast_asph_hc['Flows_exp']) * (wc_ratio)) * (1 / (wc_LT_hc * stocks_forecast_asph_hc['LT_mult']))) # CHANGE C
    stocks_forecast_asph_hc = stocks_forecast_asph_hc.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT', 'LT_mult'])
    
    # Other materials
    stocks_forecast_oth_mat = pd.merge(df, corresp_regions[['ISO3_CODE', 'Region_LT']], on=['ISO3_CODE'], how='inner')
    stocks_forecast_oth_mat = stocks_forecast_oth_mat[stocks_forecast_oth_mat['Material'] != 'asphalt']
    stocks_forecast_oth_mat = pd.merge(stocks_forecast_oth_mat, input_LT, on=['Region_LT', 'Type', 'Material'], how='inner').drop(columns=['Region_LT'])
    
    stocks_forecast_oth_mat['LT_mult'] = lt_region_mult(stocks_forecast_oth_mat) # CHANGE C
    stocks_forecast_oth_mat['Adjusted_LT'] = stocks_forecast_oth_mat.apply(select_lt, axis=1) * stocks_forecast_oth_mat['LT_mult'] # CHANGE C
    stocks_forecast_oth_mat['Flows_maint'] = (stocks_forecast_oth_mat['Stocks'] - stocks_forecast_oth_mat['Flows_exp']) * (1 / stocks_forecast_oth_mat['Adjusted_LT'])
    stocks_forecast_oth_mat = stocks_forecast_oth_mat.drop(columns=['LT', 'LT_low', 'LT_high', 'Adjusted_LT', 'LT_mult'])
    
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

# Modified maintenance flows loop that includes LTI parameter check
for key in stocks_forecast_dict: 
    
    scenario_suffix = key.split('_')[-1]
    scenario_column = f'{scenario_suffix}'
    
    stocks_forecast_dict[key]['Year'] = stocks_forecast_dict[key]['Year'].astype(int)
    
    # Check BOTH LT and LTI parameters
    lt_value = input_para.loc[input_para['Parameter_no'] == 'LT', scenario_column].values[0]
    lti_value = input_para.loc[input_para['Parameter_no'] == 'LTI', scenario_column].values[0]
    
    df_before_2026 = stocks_forecast_dict[key][stocks_forecast_dict[key]['Year'] <= 2025]
    df_after_2026 = stocks_forecast_dict[key][stocks_forecast_dict[key]['Year'] > 2025]
    
    # LTI takes precedence if set to P7
    if lti_value == 'P7':
        
        # Use the LTI function with multipliers defined above
        result_before_2026 = apply_lifetime_extension_to_scenario(
            df_before_2026, input_LT, corresp_regions, wc_ratio, wc_LT_lc, wc_LT_hc)
        result_after_2026 = apply_lifetime_extension_to_scenario(
            df_after_2026, input_LT, corresp_regions, wc_ratio, wc_LT_lc, wc_LT_hc)
    
    elif lt_value == 'P1':
        # Standard lifetimes (no extension)
        input_lt_to_use_before = input_LT
        wc_LT_lc_to_use_before = wc_LT_lc
        wc_LT_hc_to_use_before = wc_LT_hc

        result_before_2026 = calc_flows_maint(df_before_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        result_after_2026 =  calc_flows_maint(df_after_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        
    else:  # LT = P4 (income-based gradual increase)
        input_lt_to_use_before = input_LT.copy()
        wc_LT_lc_to_use_before = wc_LT_lc
        wc_LT_hc_to_use_before = wc_LT_hc

        result_before_2026 = calc_flows_maint(df_before_2026, wc_ratio, wc_LT_lc_to_use_before, wc_LT_hc_to_use_before, input_lt_to_use_before)
        
        result_after_2026_list = []
        
        for year, group in df_after_2026.groupby('Year'):
    
            group['Multiplier'] = group['region_code'].map(lambda x: gradual_increase(year, x))
    
            input_lt_to_use_year = input_LT.copy()
            input_lt_to_use_year.loc[input_lt_to_use_year['Material'] == 'asphalt', 'LT'] *= group['Multiplier'].iloc[0]
    
            wc_LT_lc_to_use_year = wc_LT_lc * group['Multiplier'].iloc[0]
            wc_LT_hc_to_use_year = wc_LT_hc * group['Multiplier'].iloc[0]
    
            result_year = calc_flows_maint(group, wc_ratio, wc_LT_lc_to_use_year, wc_LT_hc_to_use_year, input_lt_to_use_year)
            result_after_2026_list.append(result_year)

        result_after_2026 = pd.concat(result_after_2026_list, ignore_index=True)

    stocks_forecast_dict[key] = pd.concat([result_before_2026, result_after_2026], ignore_index=True)

# >>> CHANGE D: Asphalt-to-asphalt recycling (reclaimed asphalt pavement, RAP) in maintenance and new construction
# RAP milled off during maintenance is partly reused in new asphalt mixes. Only the virgin share of the asphalt
# placed is counted as material input; stocks are unchanged. Applies to asphalt only (not other materials).
#
# Recycled asphalt content of new mixes by income group (share of asphalt placed that is recycled asphalt):
#
# HI (30%): ambitious value, above current observed averages (US 22.9%, Europe lower), reflecting best practice.
#   - US: average RAP content of all asphalt mixtures produced was 22.9% in 2024 (15.6% in 2009); covers new
#     construction and maintenance. Williams, B. A., & Willis, J. R. (2025). Asphalt Pavement Industry Survey on
#     Recycled Materials and Warm-Mix Asphalt Usage: 2024 (Information Series 138). NAPA / FHWA.
#     https://trid.trb.org/View/2680123
#   - Europe: 40.0 Mt reclaimed asphalt available in the 16 countries with full reporting, of which 73% re-used in
#     new asphalt mixes (2024). EAPA (2025). Asphalt in Figures 2024. European Asphalt Pavement Association.
#     https://eapa.org/asphalt-in-figures-2024/
#
# UMI (20%), LMI (10%), LI (5%): assumptions. No national averages were found for these income groups.
# The values reflect technically feasible and permitted RAP contents rather than observed averages:
#   - China: e.g. 25% RAP in the base layer of the G220 national highway rebuild (World Highways, "Rebuilding
#     Chinese highway using RAP", https://worldhighways.com/wh5/feature/rebuilding-chinese-highway-using-rap).
#   - India: standard mix designs permit up to 30% RAP; a 60% RAP demonstration on NH-716 (CSIR-CRRI, 2026) was
#     reported as a landmark (Swarajya, 3 Sep 2026, https://swarajyamag.com/infrastructure/india-tests-60-per-cent-
#     reclaimed-asphalt-pavement-on-nh-716-in-push-for-greener-highway-construction).
#   Lower values for lower income groups reflect less milling/RAP processing equipment, more patching and surface
#   dressing, and fewer specifications for RAP use. Treat as a sensitivity-relevant assumption.
# Set all to 0.0 to switch off.
asphalt_recycling_rate = {'HI': 0.30, 'UMI': 0.20, 'LMI': 0.10, 'LI': 0.05}   # missing income group: 0.0

_rate_iso = corresp_regions.drop_duplicates('ISO3_CODE').set_index('ISO3_CODE')['region_code'].map(asphalt_recycling_rate)

for key in stocks_forecast_dict:
    _df = stocks_forecast_dict[key]
    _asph = _df['Material'] == 'asphalt'
    _rate = _df.loc[_asph, 'ISO3_CODE'].map(_rate_iso).fillna(0.0)
    # RAP availability: recycled asphalt used cannot exceed asphalt removed in maintenance (binds only where expansion > (1/rate - 1) x maintenance)
    _rap_used = np.minimum(_rate * (_df.loc[_asph, 'Flows_exp'] + _df.loc[_asph, 'Flows_maint']), _df.loc[_asph, 'Flows_maint'])
    _share = (_rap_used / (_df.loc[_asph, 'Flows_exp'] + _df.loc[_asph, 'Flows_maint'])).fillna(0.0)
    _df.loc[_asph, 'Flows_exp'] =   (_df.loc[_asph, 'Flows_exp']   * (1 - _share)).astype(_df['Flows_exp'].dtype)
    _df.loc[_asph, 'Flows_maint'] = (_df.loc[_asph, 'Flows_maint'] * (1 - _share)).astype(_df['Flows_maint'].dtype)
    _df['Flows_total'] = _df['Flows_exp'] + _df['Flows_maint']
    stocks_forecast_dict[key] = _df
# <<< END CHANGE D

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

#%%% Export Reference scenario flows for external use
# Reference scenario = ScP1 (baseline)

# Filter for Reference scenario only
reference_flows = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1'].copy()

# Pivot to get mean/low/high as separate columns
reference_flows_pivot = reference_flows.pivot_table(
    index=['ISO3_CODE', 'Scenario', 'Material', 'Type', 'Year'],
    columns='Sensit',
    values=['Flows_exp', 'Flows_maint'],
    aggfunc='sum'
).reset_index()

# Flatten column names
reference_flows_pivot.columns = [
    f"{col[0]}_{col[1]}" if col[1] else col[0] 
    for col in reference_flows_pivot.columns
]

# Rename columns to requested format
reference_flows_pivot = reference_flows_pivot.rename(columns={
    'ISO3_CODE': 'region',
    'Flows_exp_mean': 'Flows_exp_mean',
    'Flows_exp_low': 'Flows_exp_low',
    'Flows_exp_high': 'Flows_exp_high',
    'Flows_maint_mean': 'Flows_maint_mean',
    'Flows_maint_low': 'Flows_maint_low',
    'Flows_maint_high': 'Flows_maint_high'
})

# Select and order columns as requested
reference_flows_export = reference_flows_pivot[[
    'region', 'Scenario', 'Material', 'Type', 'Year',
    'Flows_exp_mean', 'Flows_exp_low', 'Flows_exp_high',
    'Flows_maint_mean', 'Flows_maint_low', 'Flows_maint_high'
]]

# Clean up region names (remove R12_ prefix if present)
reference_flows_export.loc[:, 'region'] = reference_flows_export['region'].str.replace('R12_', '', regex=False)

# Export to CSV
reference_flows_export.to_csv('output/data/reference_scenario_flows.csv', index=False)

print(f"Exported reference scenario flows: {len(reference_flows_export)} rows")
print(f"Regions: {reference_flows_export['region'].unique()}")
print(f"Years: {reference_flows_export['Year'].min()}-{reference_flows_export['Year'].max()}")

