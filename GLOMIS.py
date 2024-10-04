#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jun  4 09:16:27 2024
GLOBAL MOBILTIY INFRASTRUCTURE STOCKS (GLOMIS)
@author: andrebaumgart
"""

#%% Notes

## Sc3: Limitation: If OECD-ITF data is availably at country-level, then modal shifts can be modelled properly; currently only change in shares of stocks per type in total stocks can be depicted
## Sc4: Limitation: Currently assumes 1:1 relationship of lifetime increase and traffic volume reduction
## Sc4: Limitation: Roads are first reduced due to lower traffic volume, so lifetime increase should not be necessary because traffic remains the same on existing roads (limitation due to using vkm for forecasting road stocks)

# After report

## Describe in report what next steps are, including below

## Uncertainties: add different targets with 92 t/cap as lower bound (200 as upper bound?)

## Smoothen flows in forecast of reference (smooth ITF data using polynomial 2nd degree trends)
## Check why in some years, Total stocks - (Maint + Exp) = -512, 512, 1024 (scenario_summary)
## Identify actual MI for conventional gas stations (currently approximated)
## Back-of-the-envelope add emissions of traffic and construction (incl. transport) based on LCA factors?
## Maintenance currently doesn't use LT uncertainties: include

## Sc2: Change model so that stocks of high income countries stagnate rather than continue with reference trends - or keep current logic with continued REF growth for countries above 92 t/cap in 2060
## Sc3: To-do: Add delay in construction (unrealistic to have infrastructure and traffic grow 1:1: see stock growth for USA)
## Sc4: To-do: Vkm are reduced (-25%) leading to less wear of roads and thus longer lifetimes (+50%)
## Sc5: Currently, prospective stocks in 2060 are set (If set to zero, we would have active demolition) - check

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

input_invent_OSM =     pd.read_excel(os.path.join(main_path, 'input/GLOMIS_invent_OSM.xlsx'), sheet_name='data') # OpenStreetMaps (OSM) inventory data
input_invent_runways = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='runways') # OurAirports inventory data 
input_invent_other =   pd.read_excel(os.path.join(main_path, 'input/GLOMIS_invent_other.xlsx'), sheet_name='data') # Additional inventory data

#%%% Main model parameters 

input_para = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_parameters.xlsx'), sheet_name='data').drop(columns=['Parameter_name']) # Material intensity factors: t/m2 


input_MI = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs_NEW.xlsx'), sheet_name='Input_MI', dtype={'Value': 'float32'}) # Material intensity factors: t/m2 
input_MI = input_MI.drop(columns=['Data_name'])
input_MI = pd.melt(input_MI, id_vars=['Region', 'Type', 'Uncertainty'], var_name='Material', value_name='MI')
input_MI = input_MI.pivot_table(index=['Region', 'Type', 'Material'], columns='Uncertainty', values='MI').reset_index()
input_MI = input_MI.rename(columns={'Region': 'Region_MI'})
input_MI = input_MI.rename(columns={'mean': 'MI'})
input_MI = input_MI.rename(columns={'low': 'MI_low'})
input_MI = input_MI.rename(columns={'high': 'MI_high'})

input_MI['MI_low'] =  input_MI[['MI_low', 'MI']].apply(lambda row:  max(row['MI_low'],  0.5 * row['MI']), axis=1) # Lower limit to uncertainty: 75% of mean
input_MI['MI_high'] = input_MI[['MI_high', 'MI']].apply(lambda row: min(row['MI_high'], 1.5 * row['MI']), axis=1) # Upper limit to uncertainty: 125% of mean
input_MI =            input_MI.assign(**{col: input_MI[col].astype('float32') for col in input_MI.select_dtypes(include=['float64']).columns})

input_LT = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs_NEW.xlsx'), sheet_name='Input_LT', dtype={'Value': 'float32'}) # Lifetime assumptions
input_LT = input_LT.drop(columns=['Data_name'])
input_LT = pd.melt(input_LT, id_vars=['Region', 'Type', 'Uncertainty'], var_name='Material', value_name='LT')
input_LT = input_LT.pivot_table(index=['Region', 'Type', 'Material'], columns='Uncertainty', values='LT').reset_index()
input_LT = input_LT.rename(columns={'Region': 'Region_LT'})
input_LT = input_LT.rename(columns={'mean': 'LT'})
input_LT = input_LT.rename(columns={'low': 'LT_low'})
input_LT = input_LT.rename(columns={'high': 'LT_high'})

input_widths = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_inputs_NEW.xlsx'), sheet_name='Input_Width', dtype={'Value': 'float32'}) # Lifetime assumptions
input_widths = input_widths.drop(columns=['Data_name'])
input_widths = input_widths.pivot_table(index=['Region', 'Type'], columns='Uncertainty', values='Value').reset_index()
input_widths = input_widths.rename(columns={'Region': 'Region_widths'})
input_widths = input_widths.rename(columns={'mean': 'Width'})
input_widths = input_widths.rename(columns={'low': 'Width_low'})
input_widths = input_widths.rename(columns={'high': 'Width_high'})

input_widths['Width_low'] =  input_widths[['Width_low', 'Width']].apply(lambda row: max(row['Width_low'], 0.5 * row['Width']), axis=1) # Lower limit to uncertainty: 75% of mean
input_widths['Width_high'] = input_widths[['Width_high', 'Width']].apply(lambda row: min(row['Width_high'], 1.5 * row['Width']), axis=1) # Upper limit to uncertainty: 125% of mean
input_widths =               input_widths.assign(**{col: input_widths[col].astype('float32') for col in input_widths.select_dtypes(include=['float64']).columns})

#%%% Additional data inputs 
   
corresp_types =   pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='types') # Correspondence table for types 
corresp_regions = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='regions') # Correspondence table for regions 
    
input_runways_codes =   pd.read_csv(os.path.join(main_path, 'input/GLOMIS_runways/input/airport-codes.csv'), sep=';', usecols=['ident', 'iso_country']).rename(columns={'ident':'airport_ident'}).rename(columns={'iso_country':'ISO2'}).merge(corresp_regions[['ISO2', 'ISO3_CODE']], on=['ISO2'], how='inner').drop(columns=['ISO2'])
input_runways_surface = pd.read_excel(os.path.join(main_path, 'input/GLOMIS_runways/data/runways.xlsx'), sheet_name='pavement_types')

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

input_vkm = pd.read_excel(os.path.join(main_path, 'input/data_traffic_oecd_itf.xlsx'), sheet_name='DemandDataFull_bySector_format') # OECD-ITF data
input_vkm = input_vkm.assign(**{col: input_vkm[col].astype('float32') for col in input_vkm.select_dtypes(include=['float64']).columns})
input_vkm_proxy = pd.read_excel(os.path.join(main_path, 'input/data_traffic_oecd_itf.xlsx'), sheet_name='Proxy') # Forecasting proxies (infrastructure-specific OECD-ITF indicator combinations)

#%% Model
#%%% Baseline stocks
#%%%% OSM data

invent_OSM_trans = pd.melt(input_invent_OSM, id_vars=['ISO3_CODE'], value_vars=input_invent_OSM.columns[3:], var_name='osm_class', value_name='FU') # Length (FU) unit = m
invent_OSM_trans = pd.merge(invent_OSM_trans, corresp_types[['osm_class', 'Type']], on=['osm_class'], how='inner')
invent_OSM_trans = invent_OSM_trans[['ISO3_CODE', 'Type', 'FU']]
invent_OSM_trans = pd.merge(invent_OSM_trans, corresp_regions[['ISO3_CODE', 'Region_widths', 'Region_MI']], on=['ISO3_CODE'], how='inner')
invent_OSM_trans = invent_OSM_trans.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI', 'FU']).sum().reset_index()

invent_OSM_trans = pd.merge(invent_OSM_trans, input_widths, on=['Region_widths', 'Type'], how='inner')
invent_OSM_trans['Area'] =      invent_OSM_trans['FU'] * invent_OSM_trans['Width']      # Calculate areas by multiplying lengths (FU) and widths; area unit = m2 (redundant with OSM update)
invent_OSM_trans['Area_low'] =  invent_OSM_trans['FU'] * invent_OSM_trans['Width_low']  
invent_OSM_trans['Area_high'] = invent_OSM_trans['FU'] * invent_OSM_trans['Width_high']

invent_OSM_stocks = pd.merge(invent_OSM_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_OSM_stocks['Stocks'] =      invent_OSM_stocks['Area']      * invent_OSM_stocks['MI']      # Calculate material stocks per infrastructure type; stocks unit = metric tons
invent_OSM_stocks['Stocks_low'] =  invent_OSM_stocks['Area_low']  * invent_OSM_stocks['MI_low']  # Low-estimate stocks
invent_OSM_stocks['Stocks_high'] = invent_OSM_stocks['Area_high'] * invent_OSM_stocks['MI_high'] # High-estimate stocks
invent_OSM_stocks =                invent_OSM_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Width_low', 'Width_high', 'Region_widths', 'Region_MI'])

#%%%% OA runways

invent_runways_trans = pd.merge(input_invent_runways, input_runways_codes, on=['airport_ident'], how='inner')
invent_runways_trans = pd.merge(invent_runways_trans, input_runways_surface, on=['surface'], how='inner')
invent_runways_trans['surface_type'] = invent_runways_trans['surface_type'].replace({'Asphalt':'other_runways_asphalt', 'Concrete':'other_runways_concrete', 'Unpaved':'other_runways_unpaved'})
invent_runways_trans =                 invent_runways_trans.rename(columns={'surface_type': 'Type'})

invent_runways_trans['FU'] =    invent_runways_trans['length_ft'] * 0.3048 # Convert feet to meters
invent_runways_trans['Width'] = invent_runways_trans['width_ft']  * 0.3048 # Convert feet to meters 
invent_runways_trans =          invent_runways_trans[['ISO3_CODE', 'Type', 'FU', 'Width']]
invent_runways_trans['Area'] =  invent_runways_trans['FU'] * invent_runways_trans['Width'] # Calculate area per airport
invent_runways_trans =          invent_runways_trans.groupby(['ISO3_CODE', 'Type']).sum().reset_index()

invent_runways_trans =  pd.merge(invent_runways_trans, corresp_regions[['ISO3_CODE', 'Region_widths', 'Region_MI']], on=['ISO3_CODE'], how='inner')
invent_runways_stocks = pd.merge(invent_runways_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_runways_stocks['Stocks'] =      invent_runways_stocks['Area'] * invent_runways_stocks['MI']      # Calculate material stocks; stocks unit = metric tons
invent_runways_stocks['Stocks_low'] =  invent_runways_stocks['Area'] * invent_runways_stocks['MI_low']  # Low-estimate stocks
invent_runways_stocks['Stocks_high'] = invent_runways_stocks['Area'] * invent_runways_stocks['MI_high'] # High-estimate stocks
invent_runways_stocks =                invent_runways_stocks.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Region_widths', 'Region_MI'])
invent_runways_stocks['Area_low'] =    invent_runways_stocks['Area'] # Dummy column
invent_runways_stocks['Area_high'] =   invent_runways_stocks['Area'] # Dummy column

invent_runways_stocks = invent_runways_stocks[invent_runways_stocks['ISO3_CODE'].isin(invent_OSM_stocks['ISO3_CODE'])] # Remove countries not found in OSM data

#%%%% Additional stocks

# Define for which road types additional stocks (guardrails, road signs, road markings) are present

typ_other_gr = {'road_motorway':         'road_guardrails', 
                'road_primary':          'road_guardrails', 
                'road_secondary':        'road_guardrails', 
                'road_tertiary':         'road_guardrails', 
                'road_motorway_bridge':  'road_guardrails', 
                'road_primary_bridge':   'road_guardrails', 
                'road_secondary_bridge': 'road_guardrails',
                'road_tertiary_bridge':  'road_guardrails'}

typ_other_rm = {'road_motorway':         'road_markings', 
                'road_primary':          'road_markings', 
                'road_secondary':        'road_markings', 
                'road_tertiary':         'road_markings',  
                'road_motorway_bridge':  'road_markings', 
                'road_primary_bridge':   'road_markings', 
                'road_secondary_bridge': 'road_markings',
                'road_tertiary_bridge':  'road_markings',
                'road_motorway_tunnel':  'road_markings', 
                'road_primary_tunnel':   'road_markings', 
                'road_secondary_tunnel': 'road_markings',
                'road_tertiary_tunnel':  'road_markings'}

typ_other_rs = {'road_motorway':         'road_signs', 
                'road_primary':          'road_signs', 
                'road_secondary':        'road_signs', 
                'road_tertiary':         'road_signs', 
                'road_local':            'road_signs', 
                'road_motorway_bridge':  'road_signs', 
                'road_primary_bridge':   'road_signs', 
                'road_secondary_bridge': 'road_signs',
                'road_tertiary_bridge':  'road_signs',
                'road_local_bridge':     'road_signs',
                'road_motorway_tunnel':  'road_signs', 
                'road_primary_tunnel':   'road_signs', 
                'road_secondary_tunnel': 'road_signs',
                'road_tertiary_tunnel':  'road_signs',
                'road_local_tunnel':     'road_signs'}

invent_other_trans_gr =         invent_OSM_trans.copy()
invent_other_trans_gr =         invent_other_trans_gr[invent_other_trans_gr['Type'].isin(typ_other_gr.keys())]
invent_other_trans_gr['Type'] = 'road_guardrails'
invent_other_trans_gr =         invent_other_trans_gr.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI']).sum().reset_index()

invent_other_trans_rm =         invent_OSM_trans.copy()
invent_other_trans_rm =         invent_other_trans_rm[invent_other_trans_rm['Type'].isin(typ_other_rm.keys())]
invent_other_trans_rm['Type'] = 'road_markings'
invent_other_trans_rm =         invent_other_trans_rm.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI']).sum().reset_index()

invent_other_trans_rs =         invent_OSM_trans.copy()
invent_other_trans_rs =         invent_other_trans_rs[invent_other_trans_rs['Type'].isin(typ_other_rs.keys())]
invent_other_trans_rs['Type'] = 'road_signs'
invent_other_trans_rs =         invent_other_trans_rs.groupby(['ISO3_CODE', 'Type', 'Region_widths', 'Region_MI']).sum().reset_index()

invent_other_trans =                pd.concat([invent_other_trans_gr, invent_other_trans_rm, invent_other_trans_rs], ignore_index=True)
invent_other_trans['Width'] =       0
invent_other_trans['Area'] =        0
invent_other_trans['Area_low'] =    0
invent_other_trans['Area_high'] =   0
invent_other_trans =                pd.merge(invent_other_trans, input_MI, on=['Region_MI', 'Type'], how='inner')
invent_other_trans['Stocks'] =      invent_other_trans['FU'] * invent_other_trans['MI']      # Calculate material stocks per infrastructure type; stocks unit = metric tons
invent_other_trans['Stocks_low'] =  invent_other_trans['FU'] * invent_other_trans['MI_low']  # Low-estimate stocks
invent_other_trans['Stocks_high'] = invent_other_trans['FU'] * invent_other_trans['MI_high'] # High-estimate stocks
invent_other_trans =                invent_other_trans.drop(columns = ['MI', 'MI_low', 'MI_high', 'Width', 'Width_low', 'Width_high', 'Region_widths', 'Region_MI'])

#%%%% Total stocks

stocks_base = pd.concat([invent_OSM_stocks, invent_runways_stocks, invent_other_trans], ignore_index=True) # Merge all infrastructure types for total baseline stock estimate
stocks_base = stocks_base.assign(**{col: stocks_base[col].astype('float32') for col in stocks_base.select_dtypes(include=['float64']).columns})
print(stocks_base.dtypes)

print(f"Total stocks in roads (2024): {invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks'].sum() / 10**9:.0f} [{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks_low'].sum() / 10**9:.0f}-{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('road_', case=False, na=False)]['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in railway (2024): {invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks'].sum() / 10**9:.0f} [{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks_low'].sum() / 10**9:.0f}-{invent_OSM_stocks[invent_OSM_stocks['Type'].str.contains('rail_', case=False, na=False)]['Stocks_high'].sum() / 10**9:.0f}] Gt")
print(f"Total stocks in runways (2024): {invent_runways_stocks['Stocks'].sum() / 10**9:.2f} [{invent_runways_stocks['Stocks_low'].sum() / 10**9:.2f}-{invent_runways_stocks['Stocks_high'].sum() / 10**9:.2f}] Gt")
print(f"Total stocks in other infra (2024): {invent_other_trans['Stocks'].sum() / 10**9:.2f} [{invent_other_trans['Stocks_low'].sum() / 10**9:.2f}-{invent_other_trans['Stocks_high'].sum() / 10**9:.2f}] Gt")

#%%% Stock scenarios
#%%%% Reference scenario
# Background reference scenario (stock-driven)

from sklearn.preprocessing import PolynomialFeatures
from sklearn.linear_model import LinearRegression

def extrapolate_vkm(df, years_to_extend, start_year=2025, end_year=2050, degree=2):
    
    filtered_df = df[(df['Year'] >= start_year) & (df['Year'] <= end_year)]
    grouped = filtered_df.groupby(['OECD_ITF', 'Vehicle_type', 'Data', 'Sector', 'Scope', 'Scenario'])
    
    extended_rows = []
    for name, group in grouped:
        
        x = group['Year'].values.reshape(-1, 1)
        y = group['Vkm'].values

        poly = PolynomialFeatures(degree=degree) # Polynomial fitting: polynomial regression (2nd degree) to fit curve to historic data 
        x_poly = poly.fit_transform(x)
        model = LinearRegression().fit(x_poly, y)

        new_years = np.array(years_to_extend).reshape(-1, 1)
        new_years_poly = poly.transform(new_years)
        new_vkm = model.predict(new_years_poly)
        
        vkm_2050 = y[-1] 
        vkm_min_threshold = 0.25 * vkm_2050  

        if new_vkm[-1] < vkm_min_threshold: # Check for VKM in 2060: if less than threshold of 2050 values, set minimum value to threshold and interpolate to that value
        
            vkm_target = vkm_min_threshold
            
            for j, (inter_year, _) in enumerate(zip(years_to_extend, new_vkm)): # Linear interpolation from 2050 to 2060
                
                if inter_year >= 2051:
                    
                    factor = (inter_year - 2050) / 10
                    new_vkm[j] = vkm_2050 + factor * (vkm_target - vkm_2050)

        for year, vkm in zip(years_to_extend, new_vkm):
            extended_rows.append(list(name) + [year, vkm])

    extended_df = pd.DataFrame(extended_rows, columns=df.columns)
    result_df = pd.concat([df, extended_df], ignore_index=True)
    return result_df

extension_years = list(range(2051, 2061))
input_vkm_ext = extrapolate_vkm(input_vkm, extension_years)
input_vkm_ext = input_vkm_ext.assign(**{col: input_vkm_ext[col].astype('float32') for col in input_vkm_ext.select_dtypes(include=['float64']).columns})

stocks_base_vkm_reg = stocks_base.merge(corresp_regions[['ISO3_CODE', 'OECD_ITF']], on='ISO3_CODE', how='left') # Assign OECD-ITF regions

def parse_criteria(row): # Define OECD-ITF indicator combinations per infrastructure type
    criteria = {}
    
    for col in ['Vehicle_type', 'Data', 'Sector', 'Scope', 'Scenario']:
        criteria[col] = [x.strip().replace('"', '') for x in row[col].split(';')] 
        
    return criteria

def filter_input_vkm(input_vkm_ext, criteria): # Filter OECD-ITF data based on definitions above 
    mask = pd.Series([True] * len(input_vkm_ext))
    
    for col, values in criteria.items():
        mask &= input_vkm_ext[col].isin(values)
        
    return input_vkm_ext[mask]

aggregated_values = {} # Derive forecast data proxies by aggregating filtered OECD-ITF data per region and criteria

for _, row in input_vkm_proxy.iterrows():
    
    type_ = row['Type']
    criteria = parse_criteria(row)
    filtered_vkm = filter_input_vkm(input_vkm_ext, criteria)
    aggregated = filtered_vkm.groupby(['Year', 'OECD_ITF'])['Vkm'].sum().reset_index()
    aggregated['Type'] = type_
    aggregated_values[type_] = aggregated

final_results = pd.DataFrame(columns=['Type', 'Year', 'OECD_ITF', 'Vkm']) 

for type_, aggregated in aggregated_values.items(): # Populate stocks dataframe with forecast proxies 
    final_results = pd.concat([final_results, aggregated], ignore_index=True)
    
years_to_interpolate = [2020, 2030, 2040, 2050, 2060] # Years for interpolation
all_years = list(range(2020, 2061))

new_data = []

for (oecd_itf, type_) in final_results[['OECD_ITF', 'Type']].drop_duplicates().values:
    for year in all_years:
        new_data.append({'OECD_ITF': oecd_itf, 'Type': type_, 'Year': year})

interpolation_df = pd.DataFrame(new_data)
interpolation_df = interpolation_df.merge(final_results, on=['OECD_ITF', 'Type', 'Year'], how='left')
interpolation_df.loc[~interpolation_df['Year'].isin(years_to_interpolate), 'Vkm'] = np.nan

def polynomial_interpolation(group, degree=2): # Function to apply polynomial interpolation

    known_data = group.dropna(subset=['Vkm'])
    
    if known_data.empty:
        return group
    
    X_known = known_data[['Year']].values
    y_known = known_data['Vkm'].values
    
    poly = PolynomialFeatures(degree=degree) # Create polynomial features
    X_poly = poly.fit_transform(X_known)
    
    model = LinearRegression() # Fit the model
    model.fit(X_poly, y_known)

    X_all = poly.transform(group[['Year']])
    group['Vkm'] = model.predict(X_all)
    
    return group

interpolated_df = interpolation_df.groupby(['OECD_ITF', 'Type']).apply(polynomial_interpolation).reset_index(drop=True) # Apply polynomial interpolation for each (OECD_ITF, Type) group

stocks_base_vkm_exp = stocks_base_vkm_reg.merge(interpolated_df, on=['Type', 'OECD_ITF'], how='left') 
stocks_base_vkm_exp = stocks_base_vkm_exp[stocks_base_vkm_exp['Year'] >= 2020] 
stocks_base_vkm_exp = stocks_base_vkm_exp.dropna(subset=['Year'])

data_2024 = stocks_base_vkm_exp[stocks_base_vkm_exp['Year'] == 2024] # Extract data for the year 2024
ratios_list = []
grouped_2024 = data_2024.groupby(['ISO3_CODE', 'Type', 'Material'])

for name, group in grouped_2024: # Calculate ratios for each combination of ISO3_CODE, Type, Material

    iso3_code, type_, material = name
    vkm_2024 = group['Vkm'].values[0] # Vkm for 2024
    ratios_list.append({
        'ISO3_CODE':         iso3_code,
        'Type':              type_,
        'Material':          material,
        'FU_ratio':          group['FU'].values[0]          / vkm_2024,
        'Area_ratio':        group['Area'].values[0]        / vkm_2024,
        'Area_low_ratio':    group['Area_low'].values[0]    / vkm_2024,
        'Area_high_ratio':   group['Area_high'].values[0]   / vkm_2024,
        'Stocks_ratio':      group['Stocks'].values[0]      / vkm_2024,
        'Stocks_low_ratio':  group['Stocks_low'].values[0]  / vkm_2024,
        'Stocks_high_ratio': group['Stocks_high'].values[0] / vkm_2024})

ratios = pd.DataFrame(ratios_list)
stocks_base_vkm_exp = pd.merge(stocks_base_vkm_exp, ratios, on=['ISO3_CODE', 'Type', 'Material'], how='left')

stocks_base_vkm_exp_copy = stocks_base_vkm_exp.copy()

stocks_base_vkm_exp['FU'] =          stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['FU_ratio']
stocks_base_vkm_exp['Area'] =        stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['Area_ratio']
stocks_base_vkm_exp['Area_low'] =    stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['Area_low_ratio']
stocks_base_vkm_exp['Area_high'] =   stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['Area_high_ratio']
stocks_base_vkm_exp['Stocks'] =      stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['Stocks_ratio']
stocks_base_vkm_exp['Stocks_low'] =  stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['Stocks_low_ratio']
stocks_base_vkm_exp['Stocks_high'] = stocks_base_vkm_exp['Vkm'] * stocks_base_vkm_exp['Stocks_high_ratio']

stocks_base_vkm_exp.drop(columns=['FU_ratio', 'Area_ratio', 'Area_low_ratio', 'Area_high_ratio', 'Stocks_ratio', 'Stocks_low_ratio', 'Stocks_high_ratio'], inplace=True)

stocks_base_vkm_exp_mean = stocks_base_vkm_exp[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area', 'Stocks', 'Vkm']].assign(Sensit='mean').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_exp_low =  stocks_base_vkm_exp[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_low', 'Stocks_low', 'Vkm']].rename(columns=lambda x: x.replace('_low', '')).assign(Sensit='low').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_exp_high = stocks_base_vkm_exp[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_high', 'Stocks_high', 'Vkm']].rename(columns=lambda x: x.replace('_high', '')).assign(Sensit='high').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')

stocks_forecast = pd.concat([stocks_base_vkm_exp_mean, stocks_base_vkm_exp_low, stocks_base_vkm_exp_high], axis=0).reset_index()
stocks_forecast.rename(columns={col: str(col) for col in range(2020, 2061)}, inplace=True)
    
years = [str(year) for year in range(2020, 2061)]

# def has_decrease(row): # Identify rows with decreasing years
#     for i in range(1, len(years)):
#         if row[years[i]] < row[years[i - 1]]:
#             return True
#     return False

# rows_with_decreases = stocks_forecast.apply(has_decrease, axis=1)
# decreasing_rows = stocks_forecast[rows_with_decreases]

def enforce_non_decreasing(row): # Enforce non-decreasing values for each row (if value is decreasing, overweite with preceding year's value)

    for i in range(1, len(years)):
        
        current_year = years[i]
        previous_year = years[i - 1]
        
        if row[current_year] < row[previous_year]:
            row[current_year] = row[previous_year]
            
    return row

stocks_forecast[years] = stocks_forecast[years].apply(enforce_non_decreasing, axis=1)

stocks_forecast = stocks_forecast[stocks_forecast['Variable'] != 'Vkm']

stocks_forecast_dict = {f'stocks_forecast_ScP{i}': stocks_forecast.copy() for i in range(1, 7)} # Change last value depending on number of scenarios

for name, df in stocks_forecast_dict.items():
    globals()[name] = df

# Calculate reference vkm for road, rail, air for OECD-ITF regions
    
vkm_ref = input_vkm_ext[(input_vkm_ext['Scenario'] == 'Current Ambition') & (input_vkm_ext['Data'] == 'VKM')]
vkm_ref = vkm_ref[vkm_ref['Year'] >= 2020] 

vehicle_type_map = {
    'Passenger Cars':   'road',  # Road-based infrastructure
    '2&3Ws':            'road',
    'Road tractors':    'road',
    'LCVs':             'road',
    'Lorries':          'road',
    'Buses':            'road',
    'Passenger Trains': 'rail',  # Rail-based infrastructure
    'Freight Trains':   'rail',
    'Airplanes':        'other'} # Air traffic

vkm_ref['Type_main'] = vkm_ref['Vehicle_type'].map(vehicle_type_map)
vkm_ref = vkm_ref.dropna(subset=['Type_main'])
vkm_ref = vkm_ref.groupby(['OECD_ITF', 'Type_main', 'Year'])['Vkm'].sum().reset_index()
vkm_ref = vkm_ref.pivot_table(index=['OECD_ITF', 'Type_main'], columns='Year', values='Vkm', fill_value=0).reset_index()
vkm_ref.rename(columns={year: str(year) for year in range(2020, 2061)}, inplace=True)
vkm_ref = vkm_ref.assign(**{col: vkm_ref[col].astype('float32') for col in vkm_ref.select_dtypes(include=['float64']).columns})

#%%%% Prospective scenarios
#%%%%% Main scenarios
#%%%%%% Decent stock convergence
# Global convergence to decent stock levels (stock-driven)
# Note: Current stock composition continued 

stocks_ScP2_cap = stocks_base_vkm_exp.copy() # Calculate and export per capita mean stocks
stocks_ScP2_cap = stocks_ScP2_cap.loc[:, ['ISO3_CODE', 'Year', 'Type', 'Material', 'Stocks']]
stocks_ScP2_cap = stocks_ScP2_cap.groupby(['Year', 'ISO3_CODE'])['Stocks'].sum().reset_index()
stocks_ScP2_cap = stocks_ScP2_cap[stocks_ScP2_cap['Year'].isin([2020, 2060])]
stocks_ScP2_cap = stocks_ScP2_cap.merge(input_pop, on=['ISO3_CODE', 'Year'], how='inner')
stocks_ScP2_cap['Stocks_cap'] = stocks_ScP2_cap['Stocks'] / stocks_ScP2_cap['Pop']
    
stocks_ScP2_cap.to_excel('output/data/stocks_ScP2_cap.xlsx', index=False)

stocks_ScP2_calc = stocks_base_vkm_exp.copy()
stocks_ScP2_calc = stocks_ScP2_calc.loc[:, ['ISO3_CODE', 'Year', 'Type', 'Material', 'FU', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']]
stocks_ScP2_calc = stocks_ScP2_calc.merge(input_pop, on=['ISO3_CODE', 'Year'], how='inner')
stocks_ScP2_calc = stocks_ScP2_calc.assign(**{col: stocks_ScP2_calc[col].astype('float32') for col in stocks_ScP2_calc.select_dtypes(include=['float64']).columns})

columns = ['FU', 'Area', 'Area_low', 'Area_high', 'Stocks', 'Stocks_low', 'Stocks_high']

for column in columns:
    stocks_ScP2_calc[f'{column}_cap'] = stocks_ScP2_calc[column] / stocks_ScP2_calc['Pop']

stocks_ScP2_calc_total = stocks_ScP2_calc.groupby(['ISO3_CODE', 'Year', 'Pop']).agg(
    FU_cap_total =          ('FU_cap',          'sum'),
    Area_cap_total =        ('Area_cap',        'sum'),
    Area_low_cap_total =    ('Area_low_cap',    'sum'),
    Area_high_cap_total =   ('Area_high_cap',   'sum'),
    Stocks_cap_total =      ('Stocks_cap',      'sum'),
    Stocks_low_cap_total =  ('Stocks_low_cap',  'sum'),
    Stocks_high_cap_total = ('Stocks_high_cap', 'sum')).reset_index()

mat_no = 10 # Number of materials

stocks_ScP2_calc_total[['FU_cap_total', 'Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Pop']] /= mat_no

stocks_ScP2_calc_total = stocks_ScP2_calc_total[stocks_ScP2_calc_total['Year'] == 2060] # Set year for which threshold should be measured (use 2024 if HI should not further increase in stocks, use 2060 if HI are allowed to increase in stocks until 2060)

stocks_ScP2_calc_shares = stocks_ScP2_calc.copy()
stocks_ScP2_calc_shares = stocks_ScP2_calc_shares[stocks_ScP2_calc_shares['Year'] == 2060]
stocks_ScP2_calc_shares[['FU_cap', 'Area_cap', 'Area_low_cap', 'Area_high_cap', 'Pop']] /= mat_no

stocks_ScP2_calc_shares_t = stocks_ScP2_calc_shares.groupby('ISO3_CODE')[['FU_cap', 'Area_cap', 'Area_low_cap', 'Area_high_cap', 'Stocks_cap', 'Stocks_low_cap', 'Stocks_high_cap']].sum().reset_index()
stocks_ScP2_calc_shares_t = stocks_ScP2_calc_shares_t.rename(columns={
    'FU_cap':          'FU_cap_total',
    'Area_cap':        'Area_cap_total',
    'Area_low_cap':    'Area_low_cap_total',
    'Area_high_cap':   'Area_high_cap_total',
    'Stocks_cap':      'Stocks_cap_total',
    'Stocks_low_cap':  'Stocks_low_cap_total',
    'Stocks_high_cap': 'Stocks_high_cap_total'})

stocks_ScP2_calc_shares = pd.merge(stocks_ScP2_calc_shares, stocks_ScP2_calc_shares_t, on=['ISO3_CODE'], how='inner')

stocks_ScP2_calc_shares['FU_cap_share'] =          stocks_ScP2_calc_shares['FU_cap']          / stocks_ScP2_calc_shares['FU_cap_total']
stocks_ScP2_calc_shares['Area_cap_share'] =        stocks_ScP2_calc_shares['Area_cap']        / stocks_ScP2_calc_shares['Area_cap_total']
stocks_ScP2_calc_shares['Area_low_cap_share'] =    stocks_ScP2_calc_shares['Area_low_cap']    / stocks_ScP2_calc_shares['Area_low_cap_total']
stocks_ScP2_calc_shares['Area_high_cap_share'] =   stocks_ScP2_calc_shares['Area_high_cap']   / stocks_ScP2_calc_shares['Area_high_cap_total']
stocks_ScP2_calc_shares['Stocks_cap_share'] =      stocks_ScP2_calc_shares['Stocks_cap']      / stocks_ScP2_calc_shares['Stocks_cap_total']
stocks_ScP2_calc_shares['Stocks_low_cap_share'] =  stocks_ScP2_calc_shares['Stocks_low_cap']  / stocks_ScP2_calc_shares['Stocks_low_cap_total']
stocks_ScP2_calc_shares['Stocks_high_cap_share'] = stocks_ScP2_calc_shares['Stocks_high_cap'] / stocks_ScP2_calc_shares['Stocks_high_cap_total']

stocks_ScP2_calc_shares = stocks_ScP2_calc_shares.loc[:, ['ISO3_CODE', 'Year', 'Pop', 'Type', 'Material', 'FU_cap_share', 'Area_cap_share', 'Area_low_cap_share', 'Area_high_cap_share', 'Stocks_cap_share', 'Stocks_low_cap_share', 'Stocks_high_cap_share']]
stocks_ScP2_calc_shares = stocks_ScP2_calc_shares

stocks_ScP2_calc_ty = stocks_ScP2_calc_total.copy()

ScP2_stocks_threshold = 92 # Set decent stock level threshold (conservative estimate taken from Virág et al. 2022; doi: 10.1016/j.ecolecon.2022.107511)

stocks_ScP2_calc_ty.loc[stocks_ScP2_calc_ty['Stocks_cap_total'] <= ScP2_stocks_threshold, 'Stocks_cap_total'] = ScP2_stocks_threshold # Setting Stocks_cap to threshold for countries that are below threshold by 2060 (ref)

columns_to_scale = ['FU_cap_total', 'Area_cap_total', 'Area_low_cap_total', 'Area_high_cap_total', 'Stocks_cap_total', 'Stocks_low_cap_total', 'Stocks_high_cap_total'] 

for col in columns_to_scale:
    stocks_ScP2_calc_ty[col] = (stocks_ScP2_calc_total[col] / stocks_ScP2_calc_total['Stocks_cap_total']) * stocks_ScP2_calc_ty['Stocks_cap_total'] # Scale Stocks_cap_total 

stocks_ScP2_calc_ty_disaggr = pd.merge(stocks_ScP2_calc_shares, stocks_ScP2_calc_ty, on=['ISO3_CODE', 'Year', 'Pop'], how='left')
stocks_ScP2_calc_ty_disaggr['FU_cap'] =          stocks_ScP2_calc_ty_disaggr['FU_cap_total']          * stocks_ScP2_calc_ty_disaggr['FU_cap_share']
stocks_ScP2_calc_ty_disaggr['Area_cap'] =        stocks_ScP2_calc_ty_disaggr['Area_cap_total']        * stocks_ScP2_calc_ty_disaggr['Area_cap_share']
stocks_ScP2_calc_ty_disaggr['Area_low_cap'] =    stocks_ScP2_calc_ty_disaggr['Area_low_cap_total']    * stocks_ScP2_calc_ty_disaggr['Area_low_cap_share']
stocks_ScP2_calc_ty_disaggr['Area_high_cap'] =   stocks_ScP2_calc_ty_disaggr['Area_high_cap_total']   * stocks_ScP2_calc_ty_disaggr['Area_high_cap_share']
stocks_ScP2_calc_ty_disaggr['Stocks_cap'] =      stocks_ScP2_calc_ty_disaggr['Stocks_cap_total']      * stocks_ScP2_calc_ty_disaggr['Stocks_cap_share']
stocks_ScP2_calc_ty_disaggr['Stocks_low_cap'] =  stocks_ScP2_calc_ty_disaggr['Stocks_low_cap_total']  * stocks_ScP2_calc_ty_disaggr['Stocks_low_cap_share']
stocks_ScP2_calc_ty_disaggr['Stocks_high_cap'] = stocks_ScP2_calc_ty_disaggr['Stocks_high_cap_total'] * stocks_ScP2_calc_ty_disaggr['Stocks_high_cap_share']
stocks_ScP2_calc_ty_disaggr = stocks_ScP2_calc_ty_disaggr.loc[:, ['ISO3_CODE', 'Year', 'Pop', 'Type', 'Material', 'FU_cap', 'Area_cap', 'Area_low_cap', 'Area_high_cap', 'Stocks_cap', 'Stocks_low_cap', 'Stocks_high_cap']]

input_pop_2060 = input_pop[input_pop['Year'] == 2060]
input_pop_2060 = input_pop_2060.rename(columns={'Pop': 'Pop_2060'})

stocks_ScP2_disaggr_pop =             pd.merge(stocks_ScP2_calc_ty_disaggr, input_pop_2060, on=['ISO3_CODE'], how='inner')
stocks_ScP2_disaggr_pop['Pop'] =      stocks_ScP2_disaggr_pop['Pop_2060']
stocks_ScP2_disaggr_pop =             stocks_ScP2_disaggr_pop.drop(['Year_x', 'Year_y', 'Pop_2060'], axis=1)
stocks_ScP2_disaggr_pop =             pd.melt(stocks_ScP2_disaggr_pop, id_vars=['ISO3_CODE', 'Type', 'Material', 'Pop'], value_vars=['FU_cap', 'Area_cap', 'Area_low_cap', 'Area_high_cap', 'Stocks_cap', 'Stocks_low_cap', 'Stocks_high_cap'], var_name='Variable', value_name='2060_sc')
stocks_ScP2_disaggr_pop['2060_sc'] =  stocks_ScP2_disaggr_pop['2060_sc'] * stocks_ScP2_disaggr_pop['Pop']
stocks_ScP2_disaggr_pop =             stocks_ScP2_disaggr_pop.drop(['Pop'], axis=1)
stocks_ScP2_disaggr_pop['Variable'] = stocks_ScP2_disaggr_pop['Variable'].str.replace('_cap', '')

stocks_ScP2_disaggr_mean = stocks_ScP2_disaggr_pop[~stocks_ScP2_disaggr_pop['Variable'].str.contains('_low|_high', case=False, na=False)]
stocks_ScP2_disaggr_mean['Sensit'] = 'mean'

stocks_ScP2_disaggr_low = stocks_ScP2_disaggr_pop[(stocks_ScP2_disaggr_pop['Variable'].str.contains('_low', case=False, na=False)) | (stocks_ScP2_disaggr_pop['Variable'] == 'FU')]
stocks_ScP2_disaggr_low['Variable'] = stocks_ScP2_disaggr_low['Variable'].str.replace('_low', '')
stocks_ScP2_disaggr_low['Sensit'] = 'low'

stocks_ScP2_disaggr_high = stocks_ScP2_disaggr_pop[(stocks_ScP2_disaggr_pop['Variable'].str.contains('_high', case=False, na=False)) | (stocks_ScP2_disaggr_pop['Variable'] == 'FU')]
stocks_ScP2_disaggr_high['Variable'] = stocks_ScP2_disaggr_high['Variable'].str.replace('_high', '')
stocks_ScP2_disaggr_high['Sensit'] = 'high'

stocks_ScP2_target = pd.concat([stocks_ScP2_disaggr_mean, stocks_ScP2_disaggr_low, stocks_ScP2_disaggr_high], axis=0)
stocks_ScP2_target = stocks_ScP2_target.dropna(subset=['2060_sc'])
stocks_ScP2_target = stocks_ScP2_target.assign(**{col: stocks_ScP2_target[col].astype('float32') for col in stocks_ScP2_target.select_dtypes(include=['float64']).columns})

#%%%%%% Rail-based modal shift
# Global shift of infrastructure towards a rail-dominated modal split (vkm-driven)

# Modify vkm: Change shares of rail-based to certain percentage, simultaneously reduce road share by that percentage

vkm_sc_shift_2060 = vkm_ref.copy()
vkm_sc_shift_2060.rename(columns={'2060': '2060_vkm'}, inplace=True)
vkm_sc_shift_2060 = vkm_sc_shift_2060[['OECD_ITF', 'Type_main', '2060_vkm']]

total_vkm = vkm_sc_shift_2060.groupby('OECD_ITF')['2060_vkm'].sum().reset_index() # Calculate total Vkm for each region
total_vkm['Type_main'] = 'total'
total_vkm.columns = ['OECD_ITF', '2060_vkm', 'Type_main']
vkm_sc_shift_2060 = pd.concat([vkm_sc_shift_2060, total_vkm], ignore_index=True)

rail_share_target_region = 'EEA + Turkey' # Set target rail share region

vkm_sc_shift_2060['total_vkm'] = vkm_sc_shift_2060.groupby('OECD_ITF')['2060_vkm'].transform('sum') # Calculate percentage shares per type and region
vkm_sc_shift_2060['total_vkm'] = vkm_sc_shift_2060['total_vkm'] / 2
vkm_sc_shift_2060['2060_vkm_perc'] = (vkm_sc_shift_2060['2060_vkm'] / vkm_sc_shift_2060['total_vkm']) * 100
vkm_sc_shift_2060 = vkm_sc_shift_2060[vkm_sc_shift_2060['Type_main'] != 'total']
 
target_rail_share = vkm_sc_shift_2060[(vkm_sc_shift_2060['OECD_ITF'] == rail_share_target_region) & (vkm_sc_shift_2060['Type_main'] == 'rail')]['2060_vkm_perc'].values[0] # Overwrite rail share with highest countries rail share 
vkm_sc_shift_2060['modified_vkm_perc'] = vkm_sc_shift_2060['2060_vkm_perc']
vkm_sc_shift_2060['modified_vkm_perc'] = vkm_sc_shift_2060.apply(lambda row: target_rail_share if row['Type_main'] == 'rail' else row['modified_vkm_perc'], axis=1)

for region in vkm_sc_shift_2060['OECD_ITF'].unique(): # Adjust road share accordingly, keeping 'other' unchanged: All regions have railway share according to target region and have their road share calculated accordingly

    if region == rail_share_target_region: 
        continue
    
    road_perc = vkm_sc_shift_2060[(vkm_sc_shift_2060['OECD_ITF'] == region) & (vkm_sc_shift_2060['Type_main'] == 'road')]['2060_vkm_perc'].values[0]
    rail_diff = vkm_sc_shift_2060[(vkm_sc_shift_2060['OECD_ITF'] == region) & (vkm_sc_shift_2060['Type_main'] == 'rail')]['2060_vkm_perc'].values[0] - target_rail_share
    vkm_sc_shift_2060.loc[(vkm_sc_shift_2060['OECD_ITF'] == region) & (vkm_sc_shift_2060['Type_main'] == 'road'), 'modified_vkm_perc'] = road_perc + rail_diff

vkm_sc_shift_2060_clean = vkm_sc_shift_2060.copy()
vkm_sc_shift_2060_clean['Vkm'] = (vkm_sc_shift_2060_clean['total_vkm'] * vkm_sc_shift_2060_clean['modified_vkm_perc']) / 100 # Recalculate Vkm based on modified shares
vkm_sc_shift_2060_clean = vkm_sc_shift_2060_clean[['OECD_ITF', 'Type_main', 'Vkm']]
vkm_sc_shift_2060_clean['Year'] = '2060'

# Calculate background scenario shares of each criteria Type in total road, rail and other vkm in 2060

vkm_shares_type_2060 = input_vkm_ext[(input_vkm_ext['Data'] == 'VKM') &
                                      (input_vkm_ext['Scenario'] == 'Current Ambition') &
                                      (input_vkm_ext['Year'] == 2060)]

groups = {'road':  ['Passenger Cars', '2&3Ws', 'Road tractors', 'LCVs', 'Lorries', 'Buses'],
          'rail':  ['Passenger Trains', 'Freight Trains'],
          'other': ['Airplanes']}

def assign_group(vehicle_type):
    
    for group, types in groups.items():
        if vehicle_type in types:
            return group
    return 'NA'

vkm_shares_type_2060['Type_main'] = vkm_shares_type_2060['Vehicle_type'].apply(assign_group)
group_totals = vkm_shares_type_2060.groupby(['OECD_ITF', 'Type_main'])['Vkm'].sum().reset_index(name='Total_Vkm')
vkm_shares_type_2060 = pd.merge(vkm_shares_type_2060, group_totals, on=['OECD_ITF', 'Type_main'], how='left')
vkm_shares_type_2060['Share'] = vkm_shares_type_2060['Vkm'] / vkm_shares_type_2060['Total_Vkm']

# Multiply shares with total vkm in 2060 to derive disaggregated vkm values for 2060

input_vkm_sc_shift = pd.merge(vkm_sc_shift_2060_clean, vkm_shares_type_2060[['OECD_ITF', 'Type_main', 'Vehicle_type', 'Share', 'Data', 'Scenario', 'Sector', 'Scope']], on=['OECD_ITF', 'Type_main'], how='left')
input_vkm_sc_shift['Disaggregated_Vkm'] = input_vkm_sc_shift['Share'] * input_vkm_sc_shift['Vkm']
input_vkm_sc_shift['Year'] = 2060
input_vkm_sc_shift = input_vkm_sc_shift[['OECD_ITF', 'Vehicle_type', 'Data', 'Sector', 'Scope', 'Scenario', 'Year', 'Disaggregated_Vkm']]
input_vkm_sc_shift.rename(columns={'Disaggregated_Vkm': 'Vkm'}, inplace=True)
input_vkm_sc_shift = input_vkm_sc_shift.dropna(subset=['Vehicle_type'])

# Calculate FU/Area/Stocks using per-vkm intensity from backgrounds scenario calculation

def parse_criteria(row): # Define OECD-ITF indicator combinations per infrastructure type

    criteria = {}
    
    for col in ['Vehicle_type', 'Data', 'Sector', 'Scope', 'Scenario']:
        criteria[col] = [x.strip().replace('"', '') for x in row[col].split(';')] 
        
    return criteria

def filter_input_vkm_sc_shift (input_vkm_sc_shift, criteria): # Filter OECD-ITF data based on definitions above 
    mask = pd.Series([True] * len(input_vkm_sc_shift))
    
    for col, values in criteria.items():
        mask &= input_vkm_sc_shift[col].isin(values)
        
    return input_vkm_sc_shift[mask]

aggregated_values = {} # Derive forecast data proxies by aggregating filtered OECD-ITF data per region and criteria

for _, row in input_vkm_proxy.iterrows():
    
    type_ = row['Type']
    criteria = parse_criteria(row)
    filtered_vkm = filter_input_vkm_sc_shift(input_vkm_sc_shift, criteria)
    aggregated = filtered_vkm.groupby(['Year', 'OECD_ITF'])['Vkm'].sum().reset_index()
    aggregated['Type'] = type_
    aggregated_values[type_] = aggregated

final_results_sc = pd.DataFrame(columns=['Type', 'Year', 'OECD_ITF', 'Vkm']) 

for type_, aggregated in aggregated_values.items(): # Populate stocks dataframe with forecast proxies 
    final_results_sc = pd.concat([final_results_sc, aggregated], ignore_index=True)
    
stocks_base_vkm_exp_sc = stocks_base_vkm_reg.merge(final_results_sc, on=['Type', 'OECD_ITF'], how='left') 
stocks_base_vkm_exp_sc = stocks_base_vkm_exp_sc.dropna(subset=['Year'])

stocks_base_vkm_exp_sc = pd.merge(stocks_base_vkm_exp_sc, ratios, on=['ISO3_CODE', 'Type', 'Material'], how='left')

stocks_base_vkm_exp_sc['FU'] =          stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['FU_ratio']
stocks_base_vkm_exp_sc['Area'] =        stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['Area_ratio']
stocks_base_vkm_exp_sc['Area_low'] =    stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['Area_low_ratio']
stocks_base_vkm_exp_sc['Area_high'] =   stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['Area_high_ratio']
stocks_base_vkm_exp_sc['Stocks'] =      stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['Stocks_ratio']
stocks_base_vkm_exp_sc['Stocks_low'] =  stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['Stocks_low_ratio']
stocks_base_vkm_exp_sc['Stocks_high'] = stocks_base_vkm_exp_sc['Vkm'] * stocks_base_vkm_exp_sc['Stocks_high_ratio']

stocks_base_vkm_exp_sc.drop(columns=['FU_ratio', 'Area_ratio', 'Area_low_ratio', 'Area_high_ratio', 'Stocks_ratio', 'Stocks_low_ratio', 'Stocks_high_ratio'], inplace=True)

stocks_base_vkm_exp_sc_mean = stocks_base_vkm_exp_sc[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area', 'Stocks', 'Vkm']].assign(Sensit='mean').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_exp_sc_low =  stocks_base_vkm_exp_sc[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_low', 'Stocks_low', 'Vkm']].rename(columns=lambda x: x.replace('_low', '')).assign(Sensit='low').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_exp_sc_high = stocks_base_vkm_exp_sc[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_high', 'Stocks_high', 'Vkm']].rename(columns=lambda x: x.replace('_high', '')).assign(Sensit='high').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')

stocks_ScP3_target = pd.concat([stocks_base_vkm_exp_sc_mean, stocks_base_vkm_exp_sc_low, stocks_base_vkm_exp_sc_high], axis=0).reset_index()
stocks_ScP3_target.rename(columns={col: str(col) for col in range(2020, 2061)}, inplace=True)
stocks_ScP3_target = stocks_ScP3_target[stocks_ScP3_target['Variable'] != 'Vkm']
stocks_ScP3_target.rename(columns={'2060': '2060_sc'}, inplace=True)
stocks_ScP3_target = stocks_ScP3_target.assign(**{col: stocks_ScP3_target[col].astype('float32') for col in stocks_ScP3_target.select_dtypes(include=['float64']).columns})

# Calculate scenario vkm for road, rail, air for OECD-ITF regions linear interpolation, assumes that vkm shift occurs linearly (wheraas associated infrastructure changes non-linearlly)
    
vkm_sc_shift_2060_mod = vkm_sc_shift_2060_clean.drop(columns='Year')
vkm_sc_shift_2060_mod.rename(columns={'Vkm': '2060'}, inplace=True)
vkm_sc_shift_2060_mod = vkm_sc_shift_2060_mod[vkm_sc_shift_2060_mod['Type_main'] != 'total']

vkm_sc_shift = pd.merge(vkm_ref, vkm_sc_shift_2060_mod[['OECD_ITF', 'Type_main', '2060']], on=['OECD_ITF', 'Type_main'], suffixes=('', '_sc_2060'))
vkm_sc_shift['2060'] = vkm_sc_shift['2060_sc_2060']

year_columns = [str(year) for year in range(2020, 2061)] # Creating a list of year columns

for year in range(2021, 2060):
    vkm_sc_shift[str(year)] = np.nan
 
vkm_sc_shift[year_columns] = vkm_sc_shift[year_columns].apply(pd.to_numeric, errors='coerce')
vkm_sc_shift = vkm_sc_shift.set_index(['OECD_ITF', 'Type_main']).interpolate(axis=1).reset_index()
vkm_sc_shift.drop(columns=['2060_sc_2060'], inplace=True)

vkm_sc_shift_change = vkm_sc_shift.copy()
vkm_sc_shift_change['Change_2025_2060'] = vkm_sc_shift_change['2060'] / vkm_sc_shift_change['2025']

#%%%%%% Reduced mobility
# Reduction of vehicle-km in 2060 by 25% 

stocks_base_vkm_exp_reduct = stocks_base_vkm_exp_copy

vkm_reduct = {'HI':  0.30, # Percentage of VKM to be reduced by in 2060 (Harvey et al. 2013 assumed -20% for HI, however this is 2050 cmpared to 2007 (by 2025 vkm have increased warranting further reduction)
              'UMI': 0.20, 
              'LMI': 0.10,
              'LI':  0.00}

stocks_base_vkm_exp_reduct = pd.merge(stocks_base_vkm_exp_reduct, corresp_regions[['ISO3_CODE', 'region_code']], on=['ISO3_CODE'], how='inner')
stocks_base_vkm_exp_reduct['Vkm_reduct'] = stocks_base_vkm_exp_reduct['region_code'].map(vkm_reduct)

stocks_base_vkm_exp_reduct['FU'] =          stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['FU_ratio']
stocks_base_vkm_exp_reduct['Area'] =        stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['Area_ratio']
stocks_base_vkm_exp_reduct['Area_low'] =    stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['Area_low_ratio']
stocks_base_vkm_exp_reduct['Area_high'] =   stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['Area_high_ratio']
stocks_base_vkm_exp_reduct['Stocks'] =      stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['Stocks_ratio']
stocks_base_vkm_exp_reduct['Stocks_low'] =  stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['Stocks_low_ratio']
stocks_base_vkm_exp_reduct['Stocks_high'] = stocks_base_vkm_exp_reduct['Vkm'] * (1-stocks_base_vkm_exp_reduct['Vkm_reduct']) * stocks_base_vkm_exp_reduct['Stocks_high_ratio']

stocks_base_vkm_exp_reduct.drop(columns=['FU_ratio', 'Area_ratio', 'Area_low_ratio', 'Area_high_ratio', 'Stocks_ratio', 'Stocks_low_ratio', 'Stocks_high_ratio'], inplace=True)

stocks_base_vkm_exp_reduct_mean = stocks_base_vkm_exp_reduct[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area', 'Stocks', 'Vkm']].assign(Sensit='mean').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_exp_reduct_low =  stocks_base_vkm_exp_reduct[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_low', 'Stocks_low', 'Vkm']].rename(columns=lambda x: x.replace('_low', '')).assign(Sensit='low').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')
stocks_base_vkm_exp_reduct_high = stocks_base_vkm_exp_reduct[['ISO3_CODE', 'Type', 'Material', 'Year', 'FU', 'Area_high', 'Stocks_high', 'Vkm']].rename(columns=lambda x: x.replace('_high', '')).assign(Sensit='high').melt(id_vars=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Year'], value_vars=['FU', 'Area', 'Stocks', 'Vkm'], var_name='Variable', value_name='Value').pivot_table(index=['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable'], columns='Year', values='Value', aggfunc='first')

stocks_base_vkm_exp_reduct_no_decr = pd.concat([stocks_base_vkm_exp_reduct_mean, stocks_base_vkm_exp_reduct_low, stocks_base_vkm_exp_reduct_high], axis=0).reset_index()
stocks_base_vkm_exp_reduct_no_decr.rename(columns={col: str(col) for col in range(2020, 2061)}, inplace=True)
    
years = [str(year) for year in range(2020, 2061)]

def enforce_non_decreasing(row): # Enforce non-decreasing values for each row (if value is decreasing, overweite with preceding year's value)

    for i in range(1, len(years)):
        
        current_year = years[i]
        previous_year = years[i - 1]
        
        if row[current_year] < row[previous_year]:
            row[current_year] = row[previous_year]
            
    return row

stocks_base_vkm_exp_reduct_no_decr[years] = stocks_base_vkm_exp_reduct_no_decr[years].apply(enforce_non_decreasing, axis=1)

stocks_base_vkm_exp_reduct_no_decr = stocks_base_vkm_exp_reduct_no_decr[stocks_base_vkm_exp_reduct_no_decr['Variable'] != 'Vkm']
    
stocks_ScP4_target = stocks_base_vkm_exp_reduct_no_decr.copy()
stocks_ScP4_target = stocks_ScP4_target[['ISO3_CODE', 'Type', 'Material', 'Sensit', 'Variable', '2060']]
stocks_ScP4_target = stocks_ScP4_target.rename(columns={'2060': '2060_sc'})

# Calculate reference vkm for road, rail, air for OECD-ITF regions
    
vkm_sc_reduct = input_vkm_ext[(input_vkm_ext['Scenario'] == 'Current Ambition') & (input_vkm_ext['Data'] == 'VKM')]
vkm_sc_reduct = vkm_sc_reduct[vkm_sc_reduct['Year'] >= 2020] 

vkm_sc_reduct['Type_main'] = vkm_sc_reduct['Vehicle_type'].map(vehicle_type_map)
vkm_sc_reduct = vkm_sc_reduct.dropna(subset=['Type_main'])
vkm_sc_reduct = vkm_sc_reduct.groupby(['OECD_ITF', 'Type_main', 'Year'])['Vkm'].sum().reset_index()
vkm_sc_reduct = vkm_sc_reduct.pivot_table(index=['OECD_ITF', 'Type_main'], columns='Year', values='Vkm', fill_value=0).reset_index()
vkm_sc_reduct.rename(columns={year: str(year) for year in range(2020, 2061)}, inplace=True)
vkm_sc_reduct = vkm_sc_reduct.assign(**{col: vkm_sc_reduct[col].astype('float32') for col in vkm_sc_reduct.select_dtypes(include=['float64']).columns})

#%%%%%% Scenario interpolation

stocks_Sc_target_list = [stocks_ScP2_target, stocks_ScP3_target, stocks_ScP4_target]

for i, scenario_col in enumerate(['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']):
    
    parameter_value = input_para.loc[input_para['Parameter_no'] == 'C1', scenario_col].iloc[0]
    
    if parameter_value == 'P1': 
        locals()[f'stocks_forecast_ScP{i+1}'] = stocks_forecast.copy()
        
    elif parameter_value in ['P2', 'P3', 'P4']:
        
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

#%%%%% Additional scenarios
#%%%%%% Car sharing

def scenario_process_P4 (stocks_forecast_df, param_value):
    
    if param_value == 'P4':
        
        for type_name in ['road_parking_building', 'road_parking_surface']:  
            halved_2060 = stocks_forecast_df.loc[stocks_forecast_df['Type'] == type_name, '2060'] * 0.5 # Reduction factor
            min_2060 = stocks_forecast_df.loc[stocks_forecast_df['Type'] ==    type_name, '2025']
            stocks_forecast_df.loc[stocks_forecast_df['Type'] ==               type_name, '2060'] = np.maximum(halved_2060, min_2060)
            
        for year in range(2026, 2060):
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_building', str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_surface',  str(year)] = np.nan
            
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_building', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_building', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_surface', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_parking_surface', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2050
        
    return stocks_forecast_df    
    
for scenario in ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']:
    
    param_value = input_para.loc[input_para['Parameter_no'] == 'C2', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_P4(stocks_forecast_dict[df_name], param_value)   

#%%%%%% Fossil-fuel phase out

def scenario_process_P5(stocks_forecast_df, param_value):

    if param_value == 'P5':
        
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_fuel_station', '2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_fuel_station', '2025'] # Set 2060 values to 2024 values for 'road_fuel_station' (assumes to further increase)
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_charging_station', '2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_charging_station', '2060'] * 10 # Multiply 2060 values by facto 10 for 'road_charging_station'
        
        for year in range(2026, 2060):
            
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_fuel_station',     str(year)] = np.nan
            stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_charging_station', str(year)] = np.nan
            
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_fuel_station', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_fuel_station', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2060

        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_charging_station', '2025':'2060'] = \
        stocks_forecast_df.loc[stocks_forecast_df['Type'] == 'road_charging_station', '2025':'2060'].interpolate(axis=1) # Linearlly interpolate between 2024 and 2060
        
    return stocks_forecast_df

for scenario in ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6']:
    
    param_value = input_para.loc[input_para['Parameter_no'] == 'C3', scenario].values[0]
    df_name = f'stocks_forecast_{scenario}'

    stocks_forecast_dict[df_name] = scenario_process_P5(stocks_forecast_dict[df_name], param_value)
    
#%%% Expansion flows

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

#%%% Maintenance flows 

# Lifetime specifications
wc_ratio =  0.2 # Ratio of asphalt wearing course to full road thickness
wc_LT_lc = 12 # 'Standard' wearing course lifetime based on average maintenance derived from Miatto et al. 2017 (lower-class roads)
wc_LT_hc =  8 # Reduced wearing course lifetime: -30% in expected years (high-class roads) (see Svenson 2014 for traffic differences)

def gradual_increase(year, start_year=2026, end_year=2060, max_increase=1.0): # Set multiplier for lifetime increase (1 = no change) and year (end_year) for when increase in lifetimes is to be reached

    if year < start_year:
        return 1
    
    elif year > end_year:
        return max_increase
    
    else:
        return 1 + (max_increase - 1) * (year - start_year) / (end_year - start_year)
    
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
    
    if input_para.loc[input_para['Parameter_no'] == 'C4', scenario_column].values[0] == 'P1': # ERROR OCCURS HERE
        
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

#%%% Data aggregation

corresp_types_pub = corresp_types[['Type', 'Type_pub']]
corresp_types_pub = corresp_types_pub.drop_duplicates()

dfs_merged = []
for key, df in stocks_forecast_dict.items():
    
    merged_df = pd.merge(df, corresp_types_pub[['Type', 'Type_pub']], on='Type', how='left') # Merge with Type_pub
    
    agg_columns = {'Area':        'sum',
                    'FU':          'sum',         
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
                                                                                                                                  'FU':          'sum', # Unit: 
                                                                                                                                  'Stocks':      'sum', # Unit: metric tons
                                                                                                                                  'Flows_maint': 'sum', # Unit: metric tons/yr
                                                                                                                                  'Flows_exp':   'sum', # Unit: metric tons/yr
                                                                                                                                  'Flows_total': 'sum'}).reset_index() 

# stocks_forecast_comb_ssp.to_parquet('output/data/stocks_forecast_comb_ssp.parquet', index=False)
# stocks_forecast_comb_ssp = pd.read_parquet('output/data/stocks_forecast_comb_ssp.parquet') 

scenario_summary = stocks_forecast_comb_ssp.copy()
scenario_summary = scenario_summary[scenario_summary['Sensit'] == 'mean']
scenario_summary = scenario_summary.groupby(['Scenario', 'Year'])[['Stocks', 'Flows_maint', 'Flows_exp', 'Flows_total']].sum().reset_index()

scenario_summary.to_excel('output/data/scenario_summary.xlsx', index=False)

#%%%% MESSAGEix-Materials
# Further aggregation to generate input for MESSAGEix-Materials where embodied energy and emissions are calculated

stocks_forecast_MESSAGE = stocks_forecast_comb_ssp.copy()

corresp_types_MESSAGE = corresp_types[['Type', 'Type_MESSAGE']]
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
#%%% Data filter

# Scenario-specific filter

zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
zfilt = zfilt[zfilt['ISO3_CODE'] == 'R12_SAS']
zfilt = zfilt[zfilt['Scenario'] == 'ScP2']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
print(zfilt)


zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
zfilt = zfilt[zfilt['Material'] == 'iron_steel']
zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
zfilt = zfilt[zfilt['Year'] == 2024]
zfilt = zfilt.groupby(['Material', 'Scenario', 'Year', 'Type'])[['Stocks']].sum().reset_index()
zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt

# 2.0717475 Gt: all steel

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

rslt_global_region_2060_all = pd.concat([rslt_global_region_2060_ScP1, rslt_global_region_2060_ScP2, rslt_global_region_2060_ScP3, rslt_global_region_2060_ScP4], ignore_index=True)
rslt_global_region_2060_all.to_excel('output/data/filter/rslt_global_region_2060.xlsx', index=False)

#%%% Visualisation
#%%%% Settings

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
 	    'plastic':			'#ECAA1A',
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
 	    'plastic',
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
            
            'road_fuel_station':        '#A548FF',
            'road_charging_station':    '#8304FF',
            
            'road_guardrails':          '#CF00A5',
            'road_signs':               '#FC00C9',
            'road_markings':            '#FF77E4'}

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
            
            'road_fuel_station', 
            'road_charging_station', 
            
            'road_guardrails', 
            'road_signs', 
            'road_markings']
   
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
            'LMI':      '#E3D96C',
            'LI':       '#8A4642'}

ord_inc = ['HI', 'UMI', 'LMI', 'LI']

# Geographical regions (SSP)
col_ssp = {
              'R12_NAM':  '#333333',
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

ord_ssp = [   'R12_NAM', 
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

ord_ssp_box= ['R12_NAM', 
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

# Additional figure settings

select_sensit = 'low' # Select sensitivity: low, mean, high

fig_width = 10
fig_height = 6

font_size_norm =  12  # Standard figure font size
font_size_small = 17.5  # Smaller figure font size

sensit_levels = ['low', 'mean', 'high'] # Sensitivities

scenarios_to_plot = ['ScP1', 'ScP2', 'ScP3', 'ScP4'] # Select which scenarios to show

scenario_labels = { # Select names for scenarios
    'ScP1': 'Reference',
    'ScP2': 'Decent stock convergence',
    'ScP3': 'Modal shift to rail',
    'ScP4': 'Mobility reduction'}

#%%%% Material stocks

#%%%%% Percentage bars 2024

order_type_pub = ['Low-class roads', 'High-class roads', 'Other road infrastructure', 'Rail-based infrastructure', 'Airport runways']
order_material = ['aggregates', 'asphalt', 'concrete', 'iron_steel', 'aluminum', 'copper', 'other_metals', 'glass', 'paint', 'plastic', 'timber']
colors = {
    'Low-class roads':           '#810F0F',    
    'High-class roads':          '#B0470C',  
    'Other road infrastructure': '#C4AA33',  
    'Rail-based infrastructure': '#0A2D91',  
    'Airport runways':           '#000000',   
    'aggregates':                '#454545',
    'asphalt':                   '#646464',
    'concrete':                  '#787878',
    'iron_steel':                '#BC1B00',
    'aluminum':                  '#000000',
    'copper':                    '#000000',
    'other_metals':              '#000000',
    'glass':                     '#000000',
    'plastic':                   '#000000',
    'paint':                     '#000000',
    'timber':                    '#000000'}

stocks_2024_data = stocks_forecast_ScP1.copy()
stocks_2024_data = stocks_2024_data[stocks_2024_data['Year'] == 2024]
stocks_2024_data = stocks_2024_data[stocks_2024_data['Sensit'] == 'mean']
stocks_2024_data = pd.merge(stocks_2024_data, corresp_types_pub[['Type', 'Type_pub']], on='Type', how='left')
stocks_2024_data = stocks_2024_data[['Type_pub', 'Material', 'Stocks']]
stocks_2024_data['Scope'] = 'Global'

shares_by_type_pub = stocks_2024_data.groupby('Type_pub').apply(lambda x: (x['Stocks'].sum() / stocks_2024_data['Stocks'].sum()) * 100).reset_index(name='Share')
shares_by_material = stocks_2024_data.groupby('Material').apply(lambda x: (x['Stocks'].sum() / stocks_2024_data['Stocks'].sum()) * 100).reset_index(name='Share')

fig, axes = plt.subplots(1, 2, figsize=(4, 8))  # Adjust the figsize as needed

type_pub_pivot = stocks_2024_data.pivot_table(index='Scope', columns='Type_pub', values='Stocks', aggfunc='sum', fill_value=0)
type_pub_pivot = type_pub_pivot[order_type_pub]  
type_pub_pivot = type_pub_pivot.div(type_pub_pivot.sum(axis=1), axis=0) * 100
type_pub_pivot.plot(kind='bar', stacked=True, ax=axes[0], color=[colors[tp] for tp in order_type_pub])

material_pivot = stocks_2024_data.pivot_table(index='Scope', columns='Material', values='Stocks', aggfunc='sum', fill_value=0)
material_pivot = material_pivot[order_material]  
material_pivot = material_pivot.div(material_pivot.sum(axis=1), axis=0) * 100
material_pivot.plot(kind='bar', stacked=True, ax=axes[1], color=[colors[mat] for mat in order_material])

for ax in axes:
    ax.set_xticks([])  
    ax.set_xlabel('')  
    ax.set_title('')   
    ax.legend().remove()
    ax.set_ylabel('Share in total stocks', fontsize=font_size_norm+3)  # Set y-label for each subplot
    ax.tick_params(axis='y', labelsize=font_size_norm+2)  # Set y-tick size for each subplot

    # Remove the top and right spines for both plots
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

# Additional removal of the left spine for the right plot (axes[1])
axes[1].spines['left'].set_visible(False)

# Removing the y-axis for the right plot (axes[1])
axes[1].set_yticklabels([])  # Remove the y-axis labels
axes[1].tick_params(axis='y', which='both', length=0)  # Remove the y-axis ticks
axes[1].set_ylabel('')  # Remove the y-axis label

output_folder = 'output/figures/general'
plt.savefig(f'{output_folder}/global_mobility_stocks_shares.svg', format='svg', bbox_inches='tight') 
plt.show()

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
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
plt.title('Global mobility infrastructure stocks', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(0, 1500)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total stocks (Small)

plt.figure(figsize=(6, 8))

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

font_size = 17.5  # Increase font size

plt.ylabel('Material stocks (Gt)', fontsize=font_size_small)
plt.title('Global mobility infrastructure', fontsize=font_size_small + 2)
plt.xticks([2030, 2040, 2050, 2060], fontsize=font_size_small)
plt.yticks(fontsize=font_size_small)
plt.legend(loc='upper left', fontsize=font_size_small -3)

plt.grid(True)
plt.ylim(0, 1550)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_total_small.svg', format='svg', bbox_inches='tight')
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
plt.suptitle('Material stocks per region', fontsize=font_size_norm+8, y=0.94)  # Adjusted y position

gs = gridspec.GridSpec(1, 3, width_ratios=[1, 2, 0])

ax1 = plt.subplot(gs[0:1, 0:1])
sns.boxplot(x='region_code', y='Stocks_cap', data=stocks_2024_data_pop_inc, order=ord_inc, palette=col_inc)
ax1.set_ylabel('Per capita stocks [t/cap]', fontsize=font_size_norm)
ax1.set_title('(a) Income Region', fontsize=font_size_norm + 2)
ax1.set_ylim(0, 300)
ax1.grid(axis='y', linestyle='--')
ax1.set_xlabel('')

ax2 = plt.subplot(gs[0:1, 1:3])
sns.boxplot(x='SSP_R12', y='Stocks_cap', data=stocks_2024_data_pop_ssp, order=sorted_ssp, palette=new_palette)
ax2.set_ylabel('Per capita stocks [t/cap]', fontsize=font_size_norm)
ax2.set_title('(b) SSP Region', fontsize=font_size_norm + 2)
ax2.set_ylim(0, 300)
ax2.grid(axis='y', linestyle='--')
ax2.set_xlabel('')

plt.tight_layout(rect=[0, 0, 1, 0.96])
output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_cap_multiplot.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total road-based infrastructure stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
    df = df[df['Type'].str.startswith('road_')]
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
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
plt.title('Global road-based infrastructure stocks', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(0, 1500)

output_folder = 'output/figures/scenario_comp'
plt.savefig(f'{output_folder}/global_mobility_stocks_road.svg', format='svg', bbox_inches='tight')
plt.show()

#%%%%% Total rail-based infrastructure stocks

df_dict = {}

for sensit in sensit_levels:
    
    df = stocks_forecast_comb.copy()
    df = df[df['Sensit'] == sensit]
#   df = df[df['ISO3_CODE'] == 'USA'] # Country filter
    df = df[df['Type'].str.startswith('rail_')]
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
    plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

plt.xlabel('Year', fontsize=font_size_norm)
plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
plt.title('Global rail-based infrastructure stocks', fontsize=font_size_norm + 4)
plt.xticks(fontsize=font_size_norm)
plt.yticks(fontsize=font_size_norm)
plt.legend(loc='upper left', fontsize=font_size_norm)
plt.grid(True)
plt.ylim(0, 250)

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
plt.ylim(0, 65)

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
plt.ylim(0, 45)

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
plt.ylim(0, 25)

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
    global_inc_stocks = pd.merge(global_inc_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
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
       
#%%%%% Scatterplot 
# Stock change in decent stock convergence

# # Step 1: Filter for the years 2024 and 2060
# stocks_filtered = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]

# # Step 2: Group by ISO3_CODE and Year, then summarize Stocks
# stocks_summary = stocks_filtered.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()

# # Step 3: Merge with the corresp_regions DataFrame to add region_code
# stocks_summary = stocks_summary.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# # Step 4: Pivot to get 2024 and 2060 in separate columns
# stocks_pivot = stocks_summary.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()

# # Step 5: Merge region_code into the pivoted dataframe
# stocks_pivot = stocks_pivot.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# # Rename the columns for clarity
# stocks_pivot.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060', 'region_code']

# # Step 6: Plot with log-log scale, without trendlines

# # Step 1: Calculate the percentage change between 2024 and 2060
# stocks_pivot['Percent_Change'] = (stocks_pivot['Stocks_2060'] - stocks_pivot['Stocks_2024']) / stocks_pivot['Stocks_2024'] * 100

# # Step 2: Plot the percent change with seaborn
# plt.figure(figsize=(8, 6))
# sns.barplot(data=stocks_pivot, x='region_code', y='Percent_Change', palette='tab10')
# plt.title('Percent Change in Stocks from 2024 to 2060 by Region')
# plt.xlabel('Region')
# plt.ylabel('Percent Change in Stocks')
# plt.xticks(rotation=45)
# plt.tight_layout()
# plt.show()

#%%%%% Country bars 

stocks_filtered = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]
stocks_summary = stocks_filtered.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
stocks_summary = stocks_summary.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

stocks_pivot = stocks_summary.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()
stocks_pivot.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060']
stocks_pivot = stocks_pivot.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
stocks_pivot['Percentage_Change'] = ((stocks_pivot['Stocks_2060'] - stocks_pivot['Stocks_2024']) / stocks_pivot['Stocks_2024']) * 100

stocks_pivot['Absolute_Change'] = stocks_pivot['Stocks_2060'] - stocks_pivot['Stocks_2024']
top_30_countries = stocks_pivot.nlargest(25, 'Absolute_Change')

averages = stocks_pivot.groupby('region_code')['Percentage_Change'].mean()
hi_avg =   averages.get('HI', 0)
umi_avg =  averages.get('UMI', 0)
lmi_avg =  averages.get('LMI', 0)
li_avg =   averages.get('LI', 0)

stocks_pivot_filtered = stocks_pivot[stocks_pivot['Percentage_Change'] >= 940]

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
        data=top_30_countries.sort_values(by='Absolute_Change', ascending=False),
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

    output_folder = 'output/figures/general'
    plt.savefig(f'{output_folder}/global_mobility_stocks_multiplot.svg', format='svg', bbox_inches='tight')
    plt.show()

plot_multiplot(width=16, height=6.5)

#%% Clean-up
# Delete redundant intermediate variables

variables_to_keep = {'corresp_regions',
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
                      'vkm_ref',
                      'vkm_sc_shift'}

current_globals = globals().copy()

for var_name in current_globals:
    if var_name not in variables_to_keep and var_name not in {'__name__', '__doc__', '__builtins__'}:
        del globals()[var_name]
