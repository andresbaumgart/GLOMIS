# # !/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# Created on Tue Jun  4 09:16:27 2024
# GLOBAL MOBILTIY INFRASTRUCTURE STOCKS (GLOMIS)
# @author: andrebaumgart
# """

# #%% Packages

# import os
# import numpy as np
# import pandas as pd
# import matplotlib as mpl
# import matplotlib.pyplot as plt
# import matplotlib.ticker as ticker
# import matplotlib.gridspec as gridspec
# import seaborn as sns
# import geopandas as gpd
# from matplotlib.colors import LinearSegmentedColormap
# from matplotlib.patches import Patch
# from openpyxl import load_workbook
# from openpyxl.styles import Font
# from openpyxl.utils.dataframe import dataframe_to_rows

# #%% Input

# main_path = os.getcwd() 

# # Result dataframes

# stocks_forecast_comb_ssp = pd.read_parquet('output/data/stocks_forecast_comb_ssp.parquet') 
# stocks_forecast_comb_aggr = pd.read_parquet('output/data/stocks_forecast_comb_aggr.parquet') 
# stocks_forecast_ScP1 = pd.read_parquet('output/data/stocks_forecast_ScP1.parquet')
# stocks_forecast_ScP2 = pd.read_parquet('output/data/stocks_forecast_ScP2.parquet')
# stocks_forecast_ScP3 = pd.read_parquet('output/data/stocks_forecast_ScP3.parquet')
# stocks_forecast_ScP4 = pd.read_parquet('output/data/stocks_forecast_ScP4.parquet')
# stocks_forecast_ScP5 = pd.read_parquet('output/data/stocks_forecast_ScP5.parquet')
# stocks_forecast_ScP6 = pd.read_parquet('output/data/stocks_forecast_ScP6.parquet')
# stocks_forecast_ScP7 = pd.read_parquet('output/data/stocks_forecast_ScP7.parquet')
# stocks_base_vkm_mess = pd.read_parquet('output/data/stocks_base_vkm_mess.parquet')

# # Correspondence 

# corresp_types =   pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='types') # Correspondence table for types 
# corresp_regions = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='regions') # Correspondence table for regions 
    
# # Population data

# input_pop_imp = pd.read_excel(os.path.join(main_path, 'input/data_population_ssp.xlsx'), sheet_name='data') # SSP2 population forecast
# input_pop_imp = input_pop_imp.drop(columns = ['Model', 'Scenario', 'Region', 'Variable', 'Unit'])
# input_pop_imp = pd.melt(input_pop_imp, id_vars=['ISO3_CODE'], var_name='Year', value_name='Population')
# input_pop_imp['Year'] = input_pop_imp['Year'].astype(int)

# full_years = np.arange(input_pop_imp['Year'].min(), input_pop_imp['Year'].max() + 1)

# input_pop = pd.DataFrame()

# for code in input_pop_imp['ISO3_CODE'].unique():
#     country_data = input_pop_imp[input_pop_imp['ISO3_CODE'] == code].copy()
    
#     country_data = country_data.set_index('Year')
    
#     country_data = country_data.reindex(full_years)
#     country_data['Population'] = country_data['Population'].interpolate(method='linear')
    
#     country_data = country_data.reset_index()
#     country_data['ISO3_CODE'] = code
    
#     input_pop = pd.concat([input_pop, country_data], ignore_index=True)

# input_pop = input_pop.rename(columns={'index': 'Year', 'Population': 'Pop'})
# input_pop['Pop'] = input_pop['Pop'] * 1e6

# # #%%%% Additional data inputs 

# # Mobility projections (vkm)

# input_vkm_mess = pd.read_excel(os.path.join(main_path, 'input/MESSAGEix-Transport/VMT for Glomis (MESSAGEix-Transport #952).xlsx')) # MESSAGEix-Transport data
# input_vkm_mess = input_vkm_mess[['region', 'variable', 'year', 'output_']]
# input_vkm_mess = input_vkm_mess.rename(columns={'output_': 'Vkm'})
# input_vkm_mess = input_vkm_mess.rename(columns={'year': 'Year'})
# input_vkm_mess = input_vkm_mess[input_vkm_mess['region'] != 'R12_GLB']

# input_vkm_mess = input_vkm_mess[(input_vkm_mess['Year'] >= 2020) & (input_vkm_mess['Year'] <= 2060)]

# years = range(2020, 2061) # Expand data to all years
# all_combinations = pd.MultiIndex.from_product([input_vkm_mess['region'].unique(), input_vkm_mess['variable'].unique(), years], names=['region', 'variable', 'Year'])
# expanded_df = pd.DataFrame(index=all_combinations).reset_index()

# input_vkm_mess = pd.merge(expanded_df, input_vkm_mess, how='left', on=['region', 'variable', 'Year'])
# input_vkm_mess['Vkm'] = input_vkm_mess['Vkm'].interpolate() # Linear interpolation of missing years
# input_vkm_mess = input_vkm_mess.sort_values(by=['region', 'variable', 'Year']).reset_index(drop=True)

# # UN bitumen production data

# undata_bitumen = pd.read_csv('input/additional/UNdata_Export_20250515_091812108.csv') # 2022 data, kt/a
# undata_bitumen = undata_bitumen[undata_bitumen['Commodity - Transaction'] == 'Bitumen - Final consumption']
# undata_bitumen = undata_bitumen[['Country or Area', 'Quantity']].rename(columns={'Quantity': 'UN_Data'})
# undata_bitumen['Country or Area'] = undata_bitumen['Country or Area'].astype(str)

# corresp_regions_UN = pd.read_excel(os.path.join(main_path, 'input/corresp.xlsx'), sheet_name='UN_regions') 
# corresp_regions_UN['Country or Area'] = corresp_regions_UN['Country or Area'].astype(str)

# undata_bitumen =  pd.merge(undata_bitumen, corresp_regions_UN[['Country or Area', 'ISO3_CODE']], on=['Country or Area'], how='inner')
# undata_bitumen =  pd.merge(undata_bitumen, corresp_regions[['ISO3_CODE', 'region_code', 'SSP_R12']], on=['ISO3_CODE'], how='inner')

# #%% Analysis
# #%%% Visualisation
# #%%%% Plot settings

# # Materials
# col_mat = {
#             'aggregates':          '#2B2B2B',
#             'asphalt':             '#454545', 
#             'concrete':            '#717171',
#             'glass':               '#B3B3B3',
            
#             'iron_steel':          '#882725',
#             'aluminum':            '#9E463F',
#             'copper':              '#C36E59',
#             'other_metals':        '#BA826B',
    
#             'timber':              '#668738',
#  	        'plastic':             '#ECAA1A'}

# ord_mat = [
#             'aggregates', 
#             'asphalt', 
#             'concrete', 
#             'glass', 
            
#             'iron_steel', 
#             'aluminum', 
#             'copper', 
#             'other_metals', 
            
#             'timber', 
#  	        'plastic']

# # Types
# col_typ = {
#             'Motorway':            '#9D0000',
#             'Primary':             '#C60303',
#             'Secondary':           '#E21212',
#             'Tertiary':            '#E64F3F',
#             'Local':               '#E65B3F', 
#             'Rural':               '#E97355',
            
#             'Motorway_bridge':     '#A18B26',
#             'Primary_bridge':      '#A18B26',
#             'Secondary_bridge':    '#A18B26',
#             'Tertiary_bridge':     '#A18B26',
#             'Local_bridge':        '#A18B26',
#             'Rural_bridge':        '#A18B26',
            
#             'Motorway_tunnel':     '#B2C51A',
#             'Primary_tunnel':      '#B2C51A',
#             'Secondary_tunnel':    '#B2C51A',
#             'Tertiary_tunnel':     '#B2C51A',
#             'Local_tunnel':        '#B2C51A',
#             'Rural_tunnel':        '#B2C51A',
            
#             'Parking_surface':     '#202020',
#             'Parking_building':    '#474747',
#             'Parking_underground': '#5B5B5B',
            
#             'Railway':             '#1788EA', 
#             'Railway_bridge':      '#55A8F1', 
#             'Railway_tunnel':      '#83C0F5', 
            
#             'Subway_groundlevel':  '#1D5D95', 
#             'Subway_elevated':     '#1D5D95', 
#             'Subway_underground':  '#1D5D95', 
#             'Tram':                '#16407C', 
#             'Other_rail':          '#16407C', 
            
#             'Railway_station':     '#00C2C3',
#             'Railway_platform':    '#00C2C3',
#             'Subway_station':      '#48FEFF',
            
#             'Runways_asphalt':     '#1D7C16', 
#             'Runways_concrete':    '#5CD154',
#             'Runways_unpaved':     '#7FDB79',
            
#             'Gas_station':         '#A548FF',
#             'Charging_station':    '#8304FF'}

# col_typ_aggr = {
#             'Motorway':                 '#000000',
#             'Primary':                  '#555555',
#             'Secondary':                '#000000',
#             'Tertiary':                 '#555555',
#             'Local':                    '#000000',
#             'Rural':                    '#555555',
#             'Road bridges and tunnels': '#000000',
#             'Rail':                     '#000000',
#             'Parking':                  '#000000',
#             'Fueling infrastructure':   '#555555',
#             'Runways':                  '#000000'}

# ord_typ = [
#             'Motorway', 
#             'Primary', 
#             'Secondary', 
#             'Tertiary', 
#             'Local',
#             'Rural',
            
#             'Motorway_bridge',
#             'Primary_bridge',
#             'Secondary_bridge',
#             'Tertiary_bridge',
#             'Local_bridge',
#             'Rural_bridge',
            
#             'Motorway_tunnel',
#             'Primary_tunnel',
#             'Secondary_tunnel',
#             'Tertiary_tunnel',
#             'Local_tunnel',
#             'Rural_tunnel',
            
#             'Parking_surface', 
#             'Parking_building',
#             'Parking_underground',
            
#             'Railway', 
#             'Railway_bridge', 
#             'Railway_tunnel', 
            
#             'Subway_groundlevel', 
#             'Subway_elevated',
#             'Subway_underground', 
#             'Tram',
#             'Other_rail',
            
#             'Railway_station', 
#             'Railway_platform', 
#             'Subway_station',
            
#             'Runways_asphalt', 
#             'Runways_concrete', 
#             'Runways_unpaved', 
            
#             'Gas_station', 
#             'Charging_station']
   
# ord_typ_aggr = [
#             'Motorway',
#             'Primary',
#             'Secondary',
#             'Tertiary',
#             'Local',
#             'Rural',
#             'Road bridges and tunnels',
#             'Rail',
#             'Parking',
#             'Fuelinng infrastructure',
#             'Runways']
    
# # Income level regions (World Bank)
# col_inc = {
#             'HI':       '#387CE1',
#             'UMI':      '#2AB957',
#             'LMI':      '#FBFBB5',
#             'LI':       '#E5695E'}

# ord_inc = ['HI', 'UMI', 'LMI', 'LI']

# # Geographical regions (SSP)
# col_ssp = {
#             'R12_PAO':  '#2D77AF',
#             'R12_WEU':  '#4393CF',
#             'R12_EEU':  '#6DAEE2',
#             'R12_NAM':  '#6CAFC0',
#             'R12_FSU':  '#4BABA3',
#             'R12_LAM':  '#66B695',
#             'R12_PAS':  '#60AE48',
#             'R12_MEA':  '#B7BB5D',
#             'R12_CHN':  '#B79C49',
#             'R12_RCPA': '#E19153',
#             'R12_AFR':  '#EC8585',
#             'R12_SAS':  '#E26767'}

# ord_ssp = [   
#               'R12_NAM', 
#               'R12_WEU',
#               'R12_LAM', 
#               'R12_CHN', 
#               'R12_AFR', 
#               'R12_SAS', 
#               'R12_PAS', 
#               'R12_MEA', 
#               'R12_FSU', 
#               'R12_EEU', 
#               'R12_PAO', 
#               'R12_RCPA']

# ord_ssp_box= [
#               'R12_NAM', 
#               'R12_RCPA'
#               'R12_WEU',
#               'R12_PAO'
#               'R12_LAM', 
#               'R12_CHN', 
#               'R12_AFR', 
#               'R12_SAS', 
#               'R12_PAS', 
#               'R12_MEA', 
#               'R12_FSU', 
#               'R12_EEU']

# col_scen = {
#               'Reference':              '#0084B9',
#               'StockConv':              '#FF9B39',
#               'ShiftToRail':            '#38BA55',
#               'MobReduct':              '#F25058',
#               'CarSharing':             '#66ABC4',
#               'FleetElect':             '#60EAEE',
#               'DemandAll':              '#B58AD2',
              
#               'FuelSwitch':             '#000000',
#               'IncrRecycl':             '#555555',
#               'Substitute':             '#999999',
              
#               'Supply_Reference':       '#0084B9',
#               'Supply_StockConv':       '#FF9B39',
#               'Supply_ShiftToRail':     '#38BA55',
#               'Supply_MobReduct':       '#F25058',
#               'Supply_CarSharing':      '#66ABC4',
#               'Supply_FleetElect':      '#50B9BC',
#               'Supply_DemandAll':       '#B58AD2'}

# linetype_scen = {
#               'Reference':              '-',
#               'StockConv':              '-',
#               'ShiftToRail':            '-',
#               'MobReduct':              '-',
#               'CarSharing':             '-',
#               'FleetElect':             '-',
#               'DemandAll':              '-',
              
#               'FuelSwitch':             '--',
#               'Substitute':             '--',
#               'IncrRecycl':             '--',
              
#               'Supply_Reference':       '--',
#               'Supply_StockConv':       '--',
#               'Supply_ShiftToRail':     '--',
#               'Supply_MobReduct':       '--',
#               'Supply_CarSharing':      '--',
#               'Supply_FleetElect':      '--',
#               'Supply_DemandAll':       '--'}

# # Additional figure settings

# select_sensit = 'low' # Select sensitivity: low, mean, high

# fig_width = 10
# fig_height = 6

# font_size_norm =  12  # Standard figure font size
# font_size_small = 17.5  # Smaller figure font size

# sensit_levels = ['low', 'mean', 'high'] # Sensitivities

# scenarios_to_plot = ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP7'] # Select which scenarios to show
# scenarios_to_plot_all = ['ScP1', 'ScP2', 'ScP3', 'ScP4', 'ScP5', 'ScP6', 'ScP7'] # All scenarios

# scenario_labels = { # Select names for scenarios
#     'ScP1': 'Reference',
#     'ScP2': 'StockConv',
#     'ScP3': 'ShiftToRail',
#     'ScP4': 'MobReduct',
#     'ScP5': 'CarSharing',
#     'ScP6': 'FleetElect',
#     'ScP7': 'DemandAll'}

# emiss_scn_order = ['Reference', 
#                     'StockConv', 
#                     'ShiftToRail', 
#                     'MobReduct', 
#                     'CarSharing', 
#                     'FleetElect', 
#                     'DemandAll', 
#                     'FuelSwitch', 
#                     'IncrRecycl', 
#                     'Substitute',
#                     'Supply_Reference', 
#                     'Supply_StockConv', 
#                     'Supply_ShiftToRail', 
#                     'Supply_MobReduct', 
#                     'Supply_CarSharing', 
#                     'Supply_FleetElect', 
#                     'Supply_DemandAll']

# #%%%% Material stocks
# #%%%%% Total stocks

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()
# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

# plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
# plt.title('Global mobility infrastructure stocks', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(200, 1400)

# plt.savefig('output/figures/scenario_comp/global_mobility_stocks_total.svg', format='svg', bbox_inches='tight')
# plt.show()

# # Small version

# plt.figure(figsize=(8, 10.65))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario], linewidth=2.5)
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

# font_size = 17.5  # Increase font size

# plt.ylabel('Material stocks (Gt)', fontsize=font_size_small)
# plt.title('a) Global mobility infrastructure stocks', fontsize=font_size_small + 2, y=1.03)
# plt.xticks([2024, 2030, 2040, 2050, 2060], fontsize=font_size_small)
# plt.yticks(fontsize=font_size_small)
# plt.legend(loc='upper left', fontsize=font_size_small)
# plt.grid(True)
# plt.ylim(0, 1400)


# plt.savefig('output/figures/analysis/fig_stocks_sc.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_2a = stocks_forecast_comb_aggr.copy()
# SI_data_fig_2a = SI_data_fig_2a.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
# SI_data_fig_2a = SI_data_fig_2a.pivot_table(index=['Year', 'Scenario'], columns='Sensit', values='Stocks').reset_index()
# SI_data_fig_2a = SI_data_fig_2a.rename(columns={'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
# SI_data_fig_2a['Scenario'] = SI_data_fig_2a['Scenario'].replace(scenario_labels)
# SI_data_fig_2a = SI_data_fig_2a[~SI_data_fig_2a['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_fig_2a = SI_data_fig_2a[['Scenario', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

# #%%%%% Total stocks (multiplot: disaggregated by SSP region)

# vkm_indexed = input_vkm_mess.copy()
# vkm_indexed['region'] = vkm_indexed['region'].str.replace('R12_', '')
# vkm_indexed = vkm_indexed[vkm_indexed['variable'] != 'Energy Service|Transportation']
# vkm_indexed = vkm_indexed[~vkm_indexed['Year'].isin([2020, 2021, 2022, 2023])]
# vkm_indexed = vkm_indexed.groupby(['region', 'Year'])['Vkm'].sum().reset_index()
# vkm_indexed = vkm_indexed.pivot(index='Year', columns='region', values='Vkm')
# vkm_indexed = vkm_indexed / vkm_indexed.loc[2024]
# vkm_indexed = vkm_indexed.reset_index().melt(id_vars='Year', var_name='region', value_name='Vkm_indexed')

# df_dict = {}

# regions = ['NAM', 'WEU', 'LAM', 'CHN', 'AFR', 'SAS', 'PAS', 'MEA', 'FSU', 'EEU', 'PAO', 'RCPA']

# for ISO3_CODE in regions:
#     for sensit in sensit_levels:
        
#         df = stocks_forecast_comb_ssp.copy()
#         df = df[df['ISO3_CODE'] == f'R12_{ISO3_CODE}']  
#         df = df[df['Sensit'] == sensit]
#         df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
#         df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
        
#         if ISO3_CODE not in df_dict:
#             df_dict[ISO3_CODE] = {}
            
#         df_dict[ISO3_CODE][sensit] = df

# for ISO3_CODE in df_dict.keys():
#     for key in df_dict[ISO3_CODE].keys():
#         df_dict[ISO3_CODE][key] = df_dict[ISO3_CODE][key][~df_dict[ISO3_CODE][key]['Year'].isin([2020, 2021, 2022, 2023])]

# def index_data(df, scenarios_to_plot):
#     df = df.copy()
#     for scenario in scenarios_to_plot:
#         base_value = df.loc[df['Year'] == 2024, scenario].values[0]
#         df[scenario] = df[scenario] / base_value
#     return df

# def plot_region_data(ISO3_CODE, ax, vkm_indexed, remove_y_title=False, show_y_title=False, show_x_labels=False, show_tick_labels=False, remove_x_label=False, plot_vkm_dotted=True): # vkm dotted line: if False, reference vkm is shown as dotted line
    
#     merged_df = index_data(df_dict[ISO3_CODE]['mean'], scenarios_to_plot)
    
#     for scenario in scenarios_to_plot:
#         scenario_data = merged_df[['Year', scenario]].copy()
#         ax.plot(scenario_data['Year'], scenario_data[scenario], linewidth=3)
    
#     if plot_vkm_dotted:
#         vkm_data = vkm_indexed[vkm_indexed['region'] == ISO3_CODE]
#         if not vkm_data.empty:
#             ax.plot(vkm_data['Year'], vkm_data['Vkm_indexed'], linestyle='--', linewidth=2, color='black')
    
#     ax.set_title(f'{ISO3_CODE}', fontsize=font_size_norm + 8)
    
#     if show_y_title:
#         ax.set_ylabel('Stocks', fontsize=font_size_norm + 7)
    
#     ax.tick_params(axis='both', labelsize=font_size_norm + 7)
#     ax.grid(True)

#     if show_x_labels:
#         ax.set_xlabel('Year', fontsize=font_size_norm + 7)
#     else:
#         ax.set_xlabel('')

#     if not show_tick_labels:
#         ax.set_xticklabels([])
#         ax.set_yticklabels([])

#     if remove_x_label:
#         ax.set_xlabel('')

#     ax.legend().set_visible(False)
#     ax.get_legend().set_visible(False)

# fig, axs = plt.subplots(4, 3, figsize=(10, 10))
# axs = axs.flatten()

# for i, ISO3_CODE in enumerate(regions): 
    
#     show_y_title = (i % 3 == 0)
#     show_x_labels = (i >= 9)
#     show_tick_labels = (i >= 9)
#     remove_x_label = (i >= 9)
    
#     plot_region_data(
#         ISO3_CODE,
#         axs[i],
#         vkm_indexed,
#         remove_y_title=(i % 3 != 0),
#         show_y_title=show_y_title,
#         show_x_labels=show_x_labels,
#         show_tick_labels=show_tick_labels,
#         remove_x_label=remove_x_label,
#         plot_vkm_dotted=False)

#     axs[i].yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x:.2f}'))

# fig.suptitle('b) Indexed regional material stocks change (2024 = 1)', fontsize=font_size_norm + 10, y=1.01)

# plt.tight_layout()
# plt.savefig('output/figures/analysis/fig_stocks_sc_SSP_index.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_2b = stocks_forecast_comb_ssp.copy()  
# SI_data_fig_2b = SI_data_fig_2b.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
# SI_data_fig_2b = SI_data_fig_2b[~SI_data_fig_2b['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_fig_2b = SI_data_fig_2b.pivot_table(index=['ISO3_CODE', 'Scenario', 'Year'], columns='Sensit', values='Stocks').reset_index()
# SI_data_fig_2b = SI_data_fig_2b.rename(columns={'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
# SI_data_fig_2b['Scenario'] = SI_data_fig_2b['Scenario'].replace(scenario_labels)
# SI_data_fig_2b['SSP_region'] = SI_data_fig_2b['ISO3_CODE'].str.replace('R12_', '', regex=False)
# SI_data_fig_2b = SI_data_fig_2b.drop(columns='ISO3_CODE')
# SI_data_fig_2b = SI_data_fig_2b[['SSP_region', 'Scenario', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

# scenario_order = SI_data_fig_2b['Scenario'].astype('category').cat.categories if SI_data_fig_2b['Scenario'].dtype.name == 'category' else SI_data_fig_2b['Scenario'].drop_duplicates().tolist()
# SI_data_fig_2b = SI_data_fig_2b.sort_values(by=['SSP_region', 'Scenario', 'Year'])

# def index_to_2024(group):
    
#     base = group.loc[group['Year'] == 2024, 'Stocks_mean']
    
#     if base.empty or base.values[0] == 0:
#         group['Stocks_mean_indexed'] = float('nan')
#     else:
#         group['Stocks_mean_indexed'] = group['Stocks_mean'] / base.values[0]
#     return group

# SI_data_fig_2b = SI_data_fig_2b.groupby(['SSP_region', 'Scenario'], group_keys=False).apply(index_to_2024)
# SI_data_fig_2b['Scenario'] = pd.Categorical(SI_data_fig_2b['Scenario'], categories=scenario_order, ordered=True)
# SI_data_fig_2b = SI_data_fig_2b.sort_values(by=['SSP_region', 'Scenario', 'Year'])

# #%%%%% Total stocks (multiplot: disaggregated by income region)
 
# stocks_forecast_comb_income = stocks_forecast_comb_aggr.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# df_dict = {}

# for region_code in ['HI', 'UMI', 'LMI', 'LI']:
#     for sensit in sensit_levels:
#         df = stocks_forecast_comb_income.copy()
#         df = df[df['region_code'] == region_code]
#         df = df[df['Sensit'] == sensit]
#         df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
#         df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
        
#         if region_code not in df_dict:
#             df_dict[region_code] = {}
            
#         df_dict[region_code][sensit] = df

# for region_code in df_dict.keys():
#     for key in df_dict[region_code].keys():
#         df_dict[region_code][key] = df_dict[region_code][key][
#             ~df_dict[region_code][key]['Year'].isin([2020, 2021, 2022, 2023])]

# def index_data(df):
#     df = df.copy()
#     scenario_cols = [col for col in df.columns if col not in ['Sensit', 'Year']]
#     for scenario in scenario_cols:
#         base_value = df.loc[df['Year'] == 2024, scenario].values[0]
#         df[scenario] = df[scenario] / base_value
#     return df

# def plot_region_data(region_code, ax, remove_y_title=False):
#     merged_df = index_data(df_dict[region_code]['mean'])

#     handles, labels = [], []
#     for scenario in scenarios_to_plot:
#         scenario_data = merged_df[['Year', scenario]].copy()
#         label = scenario_labels.get(scenario, scenario)  # Use mapped label or default
#         line, = ax.plot(scenario_data['Year'], scenario_data[scenario], linewidth=4, label=label)
#         handles.append(line)
#         labels.append(label)
    
#     ax.set_title(f'{region_code}', fontsize=font_size_norm + 10)
    
#     if not remove_y_title:
#         ax.set_ylabel('Indexed material stocks (2024=1)', fontsize=font_size_norm + 7)
        
#     ax.tick_params(axis='both', labelsize=font_size_norm + 7)
#     ax.grid(True)
#     ax.set_xlabel('')
    
#     yticks = ax.get_yticks()
#     if 1 not in yticks:
#         yticks = np.append(yticks, 1)
#         yticks = np.sort(yticks)
#     yticks = yticks[(yticks >= 1) & (yticks <= 8)]
#     ax.set_yticks(yticks)
#     ax.set_yticklabels([f'{tick:.2f}' for tick in yticks])
    
#     ax.legend().set_visible(False)
#     return handles, labels

# fig, axs = plt.subplots(2, 2, figsize=(14.5, 10))  
# axs = axs.flatten()

# handles, labels = None, None

# for i, region_code in enumerate(['HI', 'UMI', 'LMI', 'LI']):
#     remove_y_title = (i % 2 == 1)
#     h, l = plot_region_data(region_code, axs[i], remove_y_title=remove_y_title)
#     if handles is None:
#         handles, labels = h, l

# fig.legend(handles, labels, loc='lower center', ncol=len(labels), fontsize=font_size_norm + 7)

# plt.tight_layout(rect=[0, 0.05, 1, 1])  
# plt.savefig('output/figures/scenario_comp/global_mobility_stocks_total_disagg_income.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Total road-based infrastructure stocks

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df[df['Type'].isin(['Motorway', 'Primary', 'Secondary', 'Tertiary', 'Local', 'Tracks','Road bridges and tunnels', 'Parking', 'Fueling infrastructure'])]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()
# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
# plt.title('Global road-based infrastructure stocks', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 1200)

# plt.savefig('output/figures/scenario_comp/global_mobility_stocks_road.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Total rail-based infrastructure stocks

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df[df['Type'].isin(['Railway', 'Railway bridges and tunnels', 'Subway', 'Tram and other', 'Railway stations'])]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()
# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
# plt.title('Global rail-based infrastructure stocks', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 270)

# plt.savefig('output/figures/scenario_comp/global_mobility_stocks_rail.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%% Material flows
# #%%%%% Total flows

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_total'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_total').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()

# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
# plt.title('Global mobility infrastructure flows', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 60)

# plt.savefig('output/figures/scenario_comp/global_mobility_flows_total.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Total flows (cumulative)

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_total'].sum().groupby(level=['Scenario', 'Sensit']).cumsum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_total').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()

# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Cumulative material flows (Gt)', fontsize=font_size_norm)
# plt.title('Global mobility infrastructure flows', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 1450)

# plt.savefig('output/figures/scenario_comp/global_mobility_flows_total_cum.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Expansion flows 

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_exp'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_exp').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()

# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
# plt.title('Global mobility infrastructure expansion flows', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 40)

# plt.savefig('output/figures/scenario_comp/global_mobility_flows_exp.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Maintenance/replacement flows 

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_maint'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_maint').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()

# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
# plt.title('Global mobility infrastructure maintenance/replacement flows', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 40)

# plt.savefig('output/figures/scenario_comp/global_mobility_flows_maint.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Maintenance to expansion flows

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_ssp.copy()
#     df = df[df['Sensit'] == sensit]
#     df_maint = df.groupby(['Scenario', 'ISO3_CODE', 'Sensit', 'Year'])['Flows_maint'].sum().groupby(level=['Scenario', 'ISO3_CODE', 'Sensit']).cumsum().reset_index()
#     df_exp = df.groupby(['Scenario', 'ISO3_CODE', 'Sensit', 'Year'])['Flows_exp'].sum().groupby(level=['Scenario', 'ISO3_CODE', 'Sensit']).cumsum().reset_index()
#     df_combined = pd.merge(df_maint, df_exp, on=['Scenario', 'ISO3_CODE', 'Sensit', 'Year'], how='inner', suffixes=('_maint', '_exp'))
#     df_combined = df_combined[df_combined['Year'].isin([2024, 2060])]
#     df_dict[sensit] = df_combined

# merged_df = df_dict['mean'].copy()
# merged_df['Scenario'] = merged_df['Scenario'].map(scenario_labels)

# merged_df['ratio'] = merged_df['Flows_maint'] / merged_df['Flows_exp']

# global_df = merged_df.groupby(['Scenario', 'Year'], as_index=False)[['Flows_maint', 'Flows_exp']].sum()
# global_df['ISO3_CODE'] = 'Global'
# global_df['ratio'] = global_df['Flows_maint'] / global_df['Flows_exp']
# merged_df = pd.concat([merged_df, global_df], ignore_index=True)

# merged_df_2024 = merged_df[merged_df['Year'] == 2024]
# pivot_2024 = merged_df_2024.pivot(index='Scenario', columns='ISO3_CODE', values='ratio')

# merged_df_2060 = merged_df[merged_df['Year'] == 2060]
# pivot_2060 = merged_df_2060.pivot(index='Scenario', columns='ISO3_CODE', values='ratio')

# scenario_order = ['Reference', 'StockConv', 'ShiftToRail', 'MobReduct', 'CarSharing', 'FleetElect', 'DemandAll']
# iso3_order = ['PAO', 'NAM', 'WEU', 'CHN', 'EEU', 'FSU', 'PAS', 'LAM', 'MEA', 'SAS', 'RCPA', 'AFR', 'Global']

# pivot_2024.columns = pivot_2024.columns.str.replace('R12_', '', regex=False)
# pivot_2060.columns = pivot_2060.columns.str.replace('R12_', '', regex=False)

# pivot_2024 = pivot_2024.reindex(scenario_order)
# pivot_2060 = pivot_2060.reindex(scenario_order)

# cols_2024 = [col for col in iso3_order if col in pivot_2024.columns]
# cols_2060 = [col for col in iso3_order if col in pivot_2060.columns]

# pivot_2024 = pivot_2024[cols_2024]
# pivot_2060 = pivot_2060[cols_2060]

# data_2024 = pivot_2024.values
# data_2060 = pivot_2060.values

# vmin = min(data_2024.min(), data_2060.min())
# vmax = max(data_2024.max(), data_2060.max())

# fig = plt.figure(figsize=(20, 10))
# gs = gridspec.GridSpec(3, 2, width_ratios=[1, 1], height_ratios=[10, 1, 0.5], hspace=0.02, wspace=0.05)

# ax1 = plt.subplot(gs[0, 0])
# ax2 = plt.subplot(gs[0, 1])
# title_ax = plt.subplot(gs[1, :])
# cbar_ax = plt.subplot(gs[2, :])

# fig.suptitle("Ratio of maintenance/replacement to expansion flows", fontsize=25, y=0.98)

# title_ax.axis('off')

# from matplotlib.colors import LinearSegmentedColormap

# colors = ["#88CCEE", "#DDCC77", "#CC6677"]
# custom_cb_cmap = LinearSegmentedColormap.from_list("custom_cb", colors, N=256)
# norm = plt.Normalize(vmin=vmin, vmax=vmax)

# def get_text_color(val):
#     norm_val = norm(val)
#     return 'white' if norm_val > 0.5 else 'black'

# def is_global_row(i, pivot):
#     return pivot.index[i] in ['Reference', 'StockConv', 'ShiftToRail', 'MobReduct', 'CarSharing', 'FleetElect', 'DemandAll'] and 'Global' in pivot.columns

# im1 = ax1.imshow(data_2024, cmap=custom_cb_cmap, vmin=vmin, vmax=vmax)
# for i in range(data_2024.shape[0]):
#     for j in range(data_2024.shape[1]):
#         color = get_text_color(data_2024[i, j])
#         weight = 'bold' if pivot_2024.columns[j] == 'Global' else 'normal'
#         ax1.text(j, i, f"{data_2024[i, j]:.2f}", ha='center', va='center', color=color, fontsize=16, fontweight=weight)

# ax1.set_xticks(np.arange(data_2024.shape[1]))
# ax1.set_xticklabels(pivot_2024.columns, rotation=45, ha='center', fontsize=19)
# ax1.set_yticks(np.arange(data_2024.shape[0]))
# ax1.set_yticklabels(pivot_2024.index, fontsize=19)
# ax1.set_title('2024', fontsize=24, pad=12)

# im2 = ax2.imshow(data_2060, cmap=custom_cb_cmap, vmin=vmin, vmax=vmax)
# for i in range(data_2060.shape[0]):
#     for j in range(data_2060.shape[1]):
#         color = get_text_color(data_2060[i, j])
#         weight = 'bold' if pivot_2060.columns[j] == 'Global' else 'normal'
#         ax2.text(j, i, f"{data_2060[i, j]:.2f}", ha='center', va='center', color=color, fontsize=16, fontweight=weight)

# ax2.set_xticks(np.arange(data_2060.shape[1]))
# ax2.set_xticklabels(pivot_2060.columns, rotation=45, ha='center', fontsize=19)
# ax2.set_yticks([])
# ax2.set_yticklabels([])
# ax2.set_title('2060', fontsize=24, pad=12)

# cbar = fig.colorbar(im2, cax=cbar_ax, orientation='horizontal')
# cbar.set_label('Stock maintenance/replacment to expansion ratio', fontsize=21)
# cbar.ax.tick_params(labelsize=19)

# plt.subplots_adjust(top=0.92, bottom=0.25, left=0.08, right=0.95, hspace=0.1)

# plt.savefig('output/figures/analysis/fig_global_mobility_flow_ratio.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%% Disaggregated stocks and flows
# #%%%%% Stocks by material

# def aggr_stocks_global_mat(df):
    
#     global_mat_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
#     global_mat_stocks = global_mat_stocks[global_mat_stocks['Sensit'] == 'mean']
#     global_mat_stocks = global_mat_stocks.groupby(['Year', 'Material'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Material', aggfunc='sum', fill_value=0)
#     global_mat_stocks = global_mat_stocks.reindex(columns=ord_mat)
    
#     return global_mat_stocks

# def plot_stocks_global_mat(global_mat_stocks, df_name, output_folder='output/figures/stocks_mat'):
    
#     scenario_code = df_name.split('_')[-1]
#     subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
#     years = global_mat_stocks.index
#     materials = global_mat_stocks.columns
#     by_material = global_mat_stocks.T.values / 1e9  # Convert to Gt

#     col_mat_list = [col_mat[material] for material in materials]

#     plt.figure(figsize=(fig_width, fig_height))
#     plt.stackplot(years, by_material, labels=materials, colors=col_mat_list, alpha=0.8)

#     plt.title(subtitle, fontsize=font_size_norm)
#     plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
    
#     plt.xlabel('Year', fontsize=font_size_norm)
#     plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)  
#     plt.legend(title='Material', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm, title_fontsize=font_size_norm)
#     plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
#     plt.yticks(fontsize=font_size_norm)
#     plt.grid(True)
#     plt.ylim(0, 1100) 

#     filename = os.path.join(output_folder, f"{df_name}_mat.svg")
#     plt.savefig(filename, format='svg', bbox_inches='tight')
#     plt.close()

# for scenario_suffix in scenarios_to_plot:
    
#     scenario_name = f'stocks_forecast_{scenario_suffix}'
#     stocks_forecast_p = globals().get(scenario_name, None)
    
#     if stocks_forecast_p is not None:
        
#         global_mat_stocks_p = aggr_stocks_global_mat(stocks_forecast_p)
#         plot_stocks_global_mat(global_mat_stocks_p, scenario_name)
        
# #%%%%% Stocks by infrastructure type               
        
# def aggr_stocks_global_typ(df):
    
#     global_typ_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
#     global_typ_stocks = global_typ_stocks[global_typ_stocks['Sensit'] == 'mean']
#     global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type', aggfunc='sum', fill_value=0)
#     global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ) / 1e9  # Convert to Gt
    
#     return global_typ_stocks

# def plot_stocks_global_typ(global_typ_stocks, df_name, output_folder='output/figures/stocks_typ'):
    
#     scenario_code = df_name.split('_')[-1]
#     subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
#     years = global_typ_stocks.index
#     types = global_typ_stocks.columns
#     by_type = global_typ_stocks.T.values

#     col_typ_list = [col_typ[type_] for type_ in types]

#     plt.figure(figsize=(fig_width, fig_height))
#     plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

#     plt.title(subtitle, fontsize=font_size_norm)
#     plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
#     plt.xlabel('Year', fontsize=font_size_norm)
#     plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm) 
#     plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
#     plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
#     plt.yticks(fontsize=font_size_norm)
#     plt.grid(True)
#     plt.ylim(0, 1100)

#     filename = os.path.join(output_folder, f"{df_name}_typ.svg")
#     plt.savefig(filename, format='svg', bbox_inches='tight')
#     plt.close()

# for scenario_suffix in scenarios_to_plot:
    
#     scenario_name = f'stocks_forecast_{scenario_suffix}'
#     stocks_forecast_p = globals().get(scenario_name, None)
    
#     if stocks_forecast_p is not None:
        
#         global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
#         plot_stocks_global_typ(global_typ_stocks_p, scenario_name) 
        
# # Filter

# def aggr_stocks_global_typ(df):
    
#     global_typ_stocks = df[df['ISO3_CODE'] == 'CAN']
#     global_typ_stocks = df[df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
#     global_typ_stocks = global_typ_stocks[global_typ_stocks['Sensit'] == 'mean']
#     global_typ_stocks = global_typ_stocks.groupby(['Year', 'Type'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='Type', aggfunc='sum', fill_value=0)
#     global_typ_stocks = global_typ_stocks.reindex(columns=ord_typ) / 1e9  # Convert to Gt
    
#     return global_typ_stocks

# def plot_stocks_global_typ(global_typ_stocks, df_name, output_folder='output/figures/stocks_typ/filter'):
    
#     scenario_code = df_name.split('_')[-1]
#     subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
#     years = global_typ_stocks.index
#     types = global_typ_stocks.columns
#     by_type = global_typ_stocks.T.values

#     col_typ_list = [col_typ[type_] for type_ in types]

#     plt.figure(figsize=(fig_width, fig_height))
#     plt.stackplot(years, by_type, labels=types, colors=col_typ_list, alpha=0.8)

#     plt.title(subtitle, fontsize=font_size_norm)
#     plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
#     plt.xlabel('Year', fontsize=font_size_norm)
#     plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm) 
#     plt.legend(title='Type', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
#     plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
#     plt.yticks(fontsize=font_size_norm)
#     plt.grid(True)
#     plt.ylim(0, 1100)

#     filename = os.path.join(output_folder, f"{df_name}_typ_filt.svg")
#     plt.savefig(filename, format='svg', bbox_inches='tight')
#     plt.close()

# for scenario_suffix in scenarios_to_plot:
    
#     scenario_name = f'stocks_forecast_{scenario_suffix}'
#     stocks_forecast_p = globals().get(scenario_name, None)
    
#     if stocks_forecast_p is not None:
        
#         global_typ_stocks_p = aggr_stocks_global_typ(stocks_forecast_p)
#         plot_stocks_global_typ(global_typ_stocks_p, scenario_name) 
        
# #%%%%% Stocks by income region

# def aggr_stocks_global_inc(df):
    
#     global_inc_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023, 2024])]
#     global_inc_stocks = global_inc_stocks[global_inc_stocks['Sensit'] == 'mean']
#     global_inc_stocks = global_inc_stocks[['Year', 'Stocks', 'region_code']]
#     global_inc_stocks = global_inc_stocks.groupby(['Year', 'region_code'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='region_code', aggfunc='sum', fill_value=0)
#     global_inc_stocks = global_inc_stocks.reindex(columns=ord_inc) / 1e9  # Convert to Gt
    
#     return global_inc_stocks

# def plot_stocks_global_inc(global_inc_stocks, df_name, output_folder='output/figures/stocks_inc'):
    
#     scenario_code = df_name.split('_')[-1]
#     subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
#     years = global_inc_stocks.index
#     income = global_inc_stocks.columns
#     by_income = global_inc_stocks.T.values

#     col_inc_list = [col_inc[region_code] for region_code in income]

#     plt.figure(figsize=(fig_width, fig_height))
#     plt.stackplot(years, by_income, labels=income, colors=col_inc_list, alpha=0.8)

#     plt.title(subtitle, fontsize=font_size_norm)
#     plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
#     plt.xlabel('Year', fontsize=font_size_norm)
#     plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
#     plt.legend(title='Income level', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm, title_fontsize=font_size_norm)
#     plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
#     plt.yticks(fontsize=font_size_norm)
#     plt.grid(True)
#     plt.ylim(0, 1100)

#     filename = os.path.join(output_folder, f"{df_name}_inc.svg")
#     plt.savefig(filename, format='svg', bbox_inches='tight')
#     plt.close()

# for scenario_suffix in scenarios_to_plot:
    
#     scenario_name = f'stocks_forecast_{scenario_suffix}'
#     stocks_forecast_p = globals().get(scenario_name, None)
    
#     if stocks_forecast_p is not None:
        
#         global_inc_stocks_p = aggr_stocks_global_inc(stocks_forecast_p)
#         plot_stocks_global_inc(global_inc_stocks_p, scenario_name)

# #%%%%% Stocks by geographical region
# #%%%%%% Stacked

# def aggr_stocks_global_ssp(df):
    
#     global_ssp_stocks = df[~df['Year'].isin([2020, 2021, 2022, 2023])]
#     global_ssp_stocks = global_ssp_stocks[global_ssp_stocks['Sensit'] == 'mean']
#     global_ssp_stocks = pd.merge(global_ssp_stocks, corresp_regions, on=['ISO3_CODE'], how='inner')
#     global_ssp_stocks = global_ssp_stocks[['Year', 'Stocks', 'SSP_R12']]
#     global_ssp_stocks = global_ssp_stocks.groupby(['Year', 'SSP_R12'])['Stocks'].sum().reset_index().pivot_table(values='Stocks', index='Year', columns='SSP_R12', aggfunc='sum', fill_value=0)
#     global_ssp_stocks = global_ssp_stocks.reindex(columns=ord_ssp) / 1e9  # Convert to Gt
#     return global_ssp_stocks

# def plot_stocks_global_ssp(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp'):
    
#     scenario_code = df_name.split('_')[-1]
#     subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
#     years = global_ssp_stocks.index
#     ssp = global_ssp_stocks.columns
#     by_ssp = global_ssp_stocks.T.values

#     col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

#     plt.figure(figsize=(fig_width, fig_height))
#     plt.stackplot(years, by_ssp, labels=ssp, colors=col_ssp_list, alpha=0.8)

#     plt.title(subtitle, fontsize=font_size_norm)
#     plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
#     plt.xlabel('Year', fontsize=font_size_norm)
#     plt.ylabel('Material stocks (Gt)', fontsize=font_size_norm)
#     plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
#     plt.xticks(ticks=years[::5], labels=years[::5], fontsize=font_size_norm)
#     plt.yticks(fontsize=font_size_norm)
#     plt.grid(True)
#     plt.ylim(0, 1100)

#     filename = os.path.join(output_folder, f"{df_name}_ssp.svg")
#     plt.savefig(filename, format='svg', bbox_inches='tight')
#     plt.close()

# for scenario_suffix in scenarios_to_plot:
    
#     scenario_name = f'stocks_forecast_{scenario_suffix}'
#     stocks_forecast_p = globals().get(scenario_name, None)
    
#     if stocks_forecast_p is not None:
        
#         global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
#         plot_stocks_global_ssp(global_ssp_stocks_p, scenario_name)
   
# #%%%%%% Line chart (indexed)  
        
# def plot_stocks_global_ssp_line(global_ssp_stocks, df_name, output_folder='output/figures/stocks_ssp_index'):
    
#     scenario_code = df_name.split('_')[-1]
#     subtitle = scenario_labels.get(scenario_code, 'Unknown Scenario')
    
#     years = global_ssp_stocks.index
#     ssp = global_ssp_stocks.columns
#     by_ssp = global_ssp_stocks.T.values

#     idx_2020 = list(years).index(2024)
    
#     indexed_by_ssp = by_ssp / by_ssp[:, idx_2020][:, None]

#     col_ssp_list = [col_ssp[SSP_R12] for SSP_R12 in ssp]

#     plt.figure(figsize=(fig_width, fig_height))
    
#     for i, ssp_region in enumerate(ssp):
        
#         plt.plot(years, indexed_by_ssp[i], label=ssp_region, color=col_ssp_list[i], linewidth=2)  # Bolder lines
#         plt.scatter(years, indexed_by_ssp[i], color=col_ssp_list[i], s=20)  # Dots for yearly values

#     plt.title(subtitle, fontsize=font_size_norm)
#     plt.suptitle('Global mobility infrastructure', fontsize=font_size_norm + 2, y=0.95)
#     plt.xlabel('Year', fontsize=font_size_norm)
#     plt.ylabel('Indexed material stocks (relative to 2024)', fontsize=font_size_norm)
#     plt.legend(title='SSP region', loc='center left', bbox_to_anchor=(1, 0.5), fontsize=font_size_norm)
    
#     target_ticks = [2025, 2030, 2035, 2040, 2045, 2050, 2055, 2060]
#     plt.xticks(ticks=target_ticks, labels=target_ticks, fontsize=font_size_norm)
    
#     plt.yticks(fontsize=font_size_norm)
#     plt.grid(True)

#     filename = os.path.join(output_folder, f"{df_name}_ssp_index.svg")
#     plt.savefig(filename, format='svg', bbox_inches='tight')
#     plt.close()

# for scenario_suffix in scenarios_to_plot:
    
#     scenario_name = f'stocks_forecast_{scenario_suffix}'
#     stocks_forecast_p = globals().get(scenario_name, None)
    
#     if stocks_forecast_p is not None:
        
#         global_ssp_stocks_p = aggr_stocks_global_ssp(stocks_forecast_p)
#         plot_stocks_global_ssp_line(global_ssp_stocks_p, scenario_name)
       
# #%%%% Analytical figures        
# #%%%%% Ratio of stocks to vkm

# # Stocks vs. vkm in 2024

# input_vkm_mess_filt = input_vkm_mess.copy()

# mask = (
#     input_vkm_mess_filt["variable"].str.contains("LDV",   case=False, na=False) |
#     input_vkm_mess_filt["variable"].str.contains("2W",    case=False, na=False) |
#     input_vkm_mess_filt["variable"].str.contains("Truck", case=False, na=False) |
#     input_vkm_mess_filt["variable"].str.contains("Bus",   case=False, na=False))

# input_vkm_mess_filt = input_vkm_mess_filt[mask]

# input_vkm_mess_filt = input_vkm_mess_filt[input_vkm_mess_filt["Year"] == 2024]

# vkm_by_region = (
#     input_vkm_mess_filt
#     .groupby("region", as_index=False)["Vkm"]
#     .sum()
#     .rename(columns={"Vkm": "Vkm_sum"}))

# valid_types = ["Motorway", "Primary", "Secondary", "Tertiary", "Local", "Rural"]

# filtered_data = stocks_base_vkm_mess[
#     (stocks_base_vkm_mess["Year"] == 2024) &
#     (stocks_base_vkm_mess["Type"].isin(valid_types))]

# result = (filtered_data
#     .groupby(["ISO3_CODE", "region", "Year"])
#     .agg(Stocks_sum=("Stocks", "sum"))
#     .reset_index())

# result = result.merge(
#     input_pop[["ISO3_CODE", "Year", "Pop"]],
#     on=["ISO3_CODE", "Year"],
#     how="left")

# result = (
#     result
#     .groupby("region", as_index=False)
#     .agg(
#         Stocks_sum=("Stocks_sum", "sum"),
#         Pop_sum=("Pop", "sum")))

# result = result.merge(vkm_by_region, on="region", how="left")

# result["Vkm_cap"] = result["Vkm_sum"] / result["Pop_sum"]
# result["Stocks_cap"] = result["Stocks_sum"] / result["Pop_sum"]

# result["intensity"] = result["Stocks_sum"] / result["Vkm_sum"]
# result["intensity_cap"] = result["Stocks_sum"] / result["Vkm_cap"]

# ratio_1 = np.percentile(result["intensity"], 25)
# ratio_2 = np.percentile(result["intensity"], 5)
# mean_ratio = result["intensity"].mean()

# x_vals = np.linspace(result["Vkm_sum"].min(), result["Vkm_sum"].max(), 200)

# plt.figure(figsize=(8,6))
# plt.scatter(result["Vkm_sum"], result["Stocks_sum"], label="Regions")

# plt.plot(x_vals, mean_ratio * x_vals, linestyle="-", color="black",
#           label=f"Mean intensity = {mean_ratio:.2f}")
# plt.plot(x_vals, ratio_1 * x_vals, linestyle="-", color="orange",
#           label=f"25th percentile intensity = {ratio_1:.2f}")
# plt.plot(x_vals, ratio_2 * x_vals, linestyle="-", color="red",
#           label=f"5th percentile intensity = {ratio_2:.2f}")

# for i, row in result.iterrows():
#     plt.text(row["Vkm_sum"], row["Stocks_sum"], row["region"], fontsize=9)

# plt.xlim(right=7500)
# plt.ylim(top=65_000_000_000)

# plt.xlabel("Vkm")
# plt.ylabel("Material stocks (metric tons)")
# plt.title("Stocks vs vkm (2024)")
# plt.legend()
# plt.show()

# ##

# mean_intensity = result["intensity"].mean()
# median_intensity = np.median(result["intensity"])
# p25 = np.percentile(result["intensity"], 25)
# p5 = np.percentile(result["intensity"], 5)

# result_sorted = result.sort_values(by="intensity", ascending=False)

# plt.figure(figsize=(10,6))
# plt.bar(result_sorted["region"], result_sorted["intensity"], color="skyblue")

# plt.axhline(mean_intensity, color="black", linestyle="-", label=f"Mean = {mean_intensity:.2f}")
# plt.axhline(median_intensity, color="black", linestyle=":", label=f"Median = {median_intensity:.2f}")
# plt.axhline(p25, color="orange", linestyle="--", label=f"25th percentile = {p25:.2f}")
# plt.axhline(p5, color="red", linestyle="--", label=f"5th percentile = {p5:.2f}")

# plt.xticks(rotation=45, ha="right")
# plt.ylabel("Stocks / Vkm (intensity)")
# plt.title("Stock intensities per region (2024)")
# plt.legend()
# plt.show()

# ##

# ratio_1 = np.percentile(result["intensity"], 25)
# ratio_2 = np.percentile(result["intensity"], 5)
# mean_ratio = result["intensity"].mean()

# x_vals = np.linspace(result["Vkm_sum"].min(), result["Vkm_sum"].max(), 200)

# plt.figure(figsize=(8,6))
# plt.scatter(result["Vkm_sum"], result["Stocks_sum"], label="Regions")

# plt.plot(x_vals, mean_ratio * x_vals, linestyle="-", color="black",
#           label=f"Mean intensity = {mean_ratio:.2f}")
# plt.plot(x_vals, ratio_1 * x_vals, linestyle="-", color="orange",
#           label=f"25th percentile intensity = {ratio_1:.2f}")
# plt.plot(x_vals, ratio_2 * x_vals, linestyle="-", color="red",
#           label=f"5th percentile intensity = {ratio_2:.2f}")

# for i, row in result.iterrows():
#     plt.text(row["Vkm_sum"], row["Stocks_sum"], row["region"], fontsize=9)

# plt.xlim(right=7500)
# plt.ylim(top=65_000_000_000)

# plt.xlabel("Vkm")
# plt.ylabel("Material stocks (metric tons)")
# plt.title("Stocks vs vkm (2024)")
# plt.legend()
# plt.show()

# ## 

# ratio_1 = np.percentile(result["intensity_cap"], 25)
# ratio_2 = np.percentile(result["intensity_cap"], 5)
# mean_ratio = result["intensity_cap"].mean()

# x_vals = np.linspace(result["Vkm_cap"].min(), result["Vkm_cap"].max(), 200)

# plt.figure(figsize=(8,6))
# plt.scatter(result["Vkm_cap"], result["Stocks_sum"], label="Regions")

# plt.plot(x_vals, mean_ratio * x_vals, linestyle="-", color="black",
#           label=f"Mean intensity = {mean_ratio:.2f}")
# plt.plot(x_vals, ratio_1 * x_vals, linestyle="-", color="orange",
#           label=f"25th percentile intensity = {ratio_1:.2f}")
# plt.plot(x_vals, ratio_2 * x_vals, linestyle="-", color="red",
#           label=f"5th percentile intensity = {ratio_2:.2f}")

# for i, row in result.iterrows():
#     plt.text(row["Vkm_cap"], row["Stocks_sum"], row["region"], fontsize=9)

# plt.xlim(right=0.00002)
# plt.ylim(top=65_000_000_000)

# plt.xlabel("Vkm per capita")
# plt.ylabel("Material stocks (metric tons)")
# plt.title("Stocks vs vkm (2024)")
# plt.legend()
# plt.show()

# ## 

# p25 = np.percentile(result["intensity"], 25)
# p75 = np.percentile(result["intensity"], 75)
# median_ratio = result["intensity"].median()

# x_vals = np.linspace(result["Vkm_sum"].min(), result["Vkm_sum"].max(), 200)

# plt.figure(figsize=(8, 6))

# plt.scatter(result["Vkm_sum"], result["Stocks_sum"], label="Regions")

# plt.plot(x_vals, median_ratio * x_vals, color="black", label=f"Median intensity = {mean_ratio:.2f}")

# plt.fill_between(x_vals, p25 * x_vals, p75 * x_vals, color="gray", alpha=0.3, label="25th–75th percentile range")

# for _, row in result.iterrows():
#     plt.text(row["Vkm_sum"], row["Stocks_sum"], row["region"], fontsize=9)

# plt.xlim(right=7500)
# plt.ylim(top=95_000_000_000)

# plt.xlabel("Vkm")
# plt.ylabel("Material stocks (metric tons)")
# plt.title("Stocks vs Vkm (2024)")
# plt.legend()
# plt.show()

# ## 

# plt.figure(figsize=(8, 6))

# plt.scatter(result["Vkm_sum"], result["Stocks_sum"], label="Base year (2024)")

# x_vals = np.linspace(result["Vkm_sum"].min() * 0.8, result["Vkm_sum"].max() * 1.2, 200)

# for _, row in result.iterrows():
#     slope = row["intensity"]
#     plt.plot(x_vals, slope * x_vals, alpha=0.4, linestyle="-", label=row["region"])
#     plt.text(row["Vkm_sum"], row["Stocks_sum"], row["region"], fontsize=9)

# plt.legend()
# plt.xlabel("Vkm")
# plt.ylabel("Material stocks (metric tons)")
# plt.title("Stocks vs. vkm (regional intensities)")
# plt.show()

# ##

# vkm_by_region = (input_vkm_mess[input_vkm_mess["Year"] == 2024].groupby("region", as_index=False)["Vkm"].sum().rename(columns={"Vkm": "Vkm_sum"}))

# filtered_data = stocks_base_vkm_mess[stocks_base_vkm_mess["Year"] == 2024]

# result = (filtered_data.groupby(["region", "Year", "Type"], as_index=False).agg(Stocks_sum=("Stocks", "sum")))
# result = result.merge(vkm_by_region, on="region", how="left")
# result["intensity"] = result["Stocks_sum"] / result["Vkm_sum"]
# result = result[["region", "Year", "Type", "Stocks_sum", "Vkm_sum", "intensity"]]

# result.to_csv("output/data/stocks_intensity_per_type.csv", index=False)

# # Stocks vs. vkm, 2024-2060, absolute

# filtered_data = stocks_base_vkm_mess[(stocks_base_vkm_mess["Year"] >= 2024) & 
#                                       (stocks_base_vkm_mess["Year"] <= 2060)]

# result = (
#     filtered_data
#     .groupby(["region", "Year"])
#     .agg(Stocks_sum=("Stocks", "sum"), Vkm_first=("Vkm", "first"))
#     .reset_index())

# regions = result["region"].unique()
# colors = plt.cm.tab20(np.linspace(0, 1, len(regions)))
# region_color_map = dict(zip(regions, colors))
# result["color"] = result["region"].map(region_color_map)

# fig = plt.figure(figsize=(10,7))
# ax = fig.add_subplot(111, projection='3d')

# ax.scatter(result["Vkm_first"], result["Stocks_sum"], result["Year"], c=result["color"], s=50)

# ax.set_xlabel("Vkm (road)")
# ax.set_ylabel("Material stocks (metric tons, road)")
# ax.set_zlabel("Year")
# ax.set_title("Stocks vs Vkm by region (2024–2060)")

# for region, color in region_color_map.items():
#     ax.scatter([], [], [], color=color, label=region)
# ax.legend(loc='upper left', bbox_to_anchor=(1.05, 1))

# plt.show()

# # Stocks vs. vkm, 2024-2060, indexed

# filtered_data = stocks_base_vkm_mess[(stocks_base_vkm_mess["Year"] >= 2024) & 
#                                       (stocks_base_vkm_mess["Year"] <= 2060)]

# result = (filtered_data
#     .groupby(["region", "Year"])
#     .agg(Stocks_sum=("Stocks", "sum"), Vkm_first=("Vkm", "first"))
#     .reset_index())

# base_year = 2024
# indexed_list = []

# for region in result["region"].unique():
#     region_data = result[result["region"] == region].copy()
    
#     base_stocks = region_data.loc[region_data["Year"] == base_year, "Stocks_sum"].values[0]
#     base_vkm = region_data.loc[region_data["Year"] == base_year, "Vkm_first"].values[0]
    
#     region_data["Stocks_indexed"] = region_data["Stocks_sum"] / base_stocks
#     region_data["Vkm_indexed"] = region_data["Vkm_first"] / base_vkm
    
#     indexed_list.append(region_data)

# indexed_result = pd.concat(indexed_list)

# regions = indexed_result["region"].unique()
# colors = plt.cm.tab20(np.linspace(0, 1, len(regions)))
# region_color_map = dict(zip(regions, colors))
# indexed_result["color"] = indexed_result["region"].map(region_color_map)

# fig = plt.figure(figsize=(10,7))
# ax = fig.add_subplot(111, projection='3d')

# ax.scatter(indexed_result["Vkm_indexed"], indexed_result["Stocks_indexed"], indexed_result["Year"], c=indexed_result["color"], s=50)

# ax.set_xlabel("Vkm indexed (2024=1)")
# ax.set_ylabel("Stocks indexed (2024=1)")
# ax.set_zlabel("Year")
# ax.set_title("Indexed Stocks vs Vkm by region (2024–2060)")

# for region, color in region_color_map.items():
#     ax.scatter([], [], [], color=color, label=region)
# ax.legend(loc='upper left', bbox_to_anchor=(1.05, 1))

# plt.show()

# # Alternate 'delayed expansion' baseline scenario 
# ## Stocks in countries with high stocks/vkm only grow by the rate of SAS/CHN, simulating mroe use of stocks (delayed expansion)

# input_vkm_mess_filt = input_vkm_mess.copy()

# mask = (
#     input_vkm_mess_filt["variable"].str.contains("LDV",   case=False, na=False) |
#     input_vkm_mess_filt["variable"].str.contains("2W",    case=False, na=False) |
#     input_vkm_mess_filt["variable"].str.contains("Truck", case=False, na=False) |
#     input_vkm_mess_filt["variable"].str.contains("Bus",   case=False, na=False))

# input_vkm_mess_filt = input_vkm_mess_filt[mask]

# vkm_by_region = (input_vkm_mess_filt.groupby(["region", "Year"], as_index=False)["Vkm"].sum().rename(columns={"Vkm": "Vkm_sum"}))

# valid_types = ["Motorway", "Primary", "Secondary", "Tertiary", "Local", "Rural"]

# filtered_data = stocks_base_vkm_mess[stocks_base_vkm_mess["Type"].isin(valid_types)]

# result = (filtered_data.groupby(["ISO3_CODE", "region", "Year"]).agg(Stocks_sum=("Stocks", "sum")).reset_index())
# result = result.merge(input_pop[["ISO3_CODE", "Year", "Pop"]], on=["ISO3_CODE", "Year"], how="left")
# result = (result.groupby(["region", "Year"], as_index=False).agg(Stocks_sum=("Stocks_sum", "sum"), Pop_sum=("Pop", "sum")))
# result = result.merge(vkm_by_region, on=["region", "Year"], how="left")

# result["Vkm_cap"] = result["Vkm_sum"] / result["Pop_sum"]
# result["Stocks_cap"] = result["Stocks_sum"] / result["Pop_sum"]

# result["intensity"] = result["Stocks_sum"] / result["Vkm_sum"]
# result["intensity_cap"] = result["Stocks_sum"] / result["Vkm_cap"]

# mean_intensity_2024 = result.loc[result["Year"] == 2024, "intensity"].mean()
# high_intensity_regions = result.loc[(result["Year"] == 2024) & (result["intensity"] > mean_intensity_2024), "region"].tolist()

# result_before = result.copy()

# intensity_5 = result.loc[result["Year"] == 2024, "intensity"].quantile(0.05)
# result_5 = result.copy()
# mask_2060_5 = (result_5["Year"] == 2060) & (result_5["region"].isin(high_intensity_regions))
# result_5.loc[mask_2060_5, "intensity"] = intensity_5
# result_5.loc[mask_2060_5, "Stocks_sum"] = result_5.loc[mask_2060_5, "intensity"] * result_5.loc[mask_2060_5, "Vkm_sum"]

# for region in high_intensity_regions:
#     mask_region = result_5["region"] == region
#     years_interp = np.arange(2024, 2061)
#     stocks_start = result_5.loc[(mask_region) & (result_5["Year"] == 2024), "Stocks_sum"].values[0]
#     stocks_end = result_5.loc[(mask_region) & (result_5["Year"] == 2060), "Stocks_sum"].values[0]
#     interpolated = np.linspace(stocks_start, stocks_end, len(years_interp))
#     result_5.loc[mask_region & result_5["Year"].isin(years_interp), "Stocks_sum"] = interpolated
#     result_5.loc[mask_region & result_5["Year"].isin(years_interp), "intensity"] = interpolated / result_5.loc[mask_region & result_5["Year"].isin(years_interp), "Vkm_sum"]

# intensity_25 = result.loc[result["Year"] == 2024, "intensity"].quantile(0.25)
# result_25 = result.copy()
# mask_2060_25 = (result_25["Year"] == 2060) & (result_25["region"].isin(high_intensity_regions))
# result_25.loc[mask_2060_25, "intensity"] = intensity_25
# result_25.loc[mask_2060_25, "Stocks_sum"] = result_25.loc[mask_2060_25, "intensity"] * result_25.loc[mask_2060_25, "Vkm_sum"]

# for region in high_intensity_regions:
#     mask_region = result_25["region"] == region
#     years_interp = np.arange(2024, 2061)
#     stocks_start = result_25.loc[(mask_region) & (result_25["Year"] == 2024), "Stocks_sum"].values[0]
#     stocks_end = result_25.loc[(mask_region) & (result_25["Year"] == 2060), "Stocks_sum"].values[0]
#     interpolated = np.linspace(stocks_start, stocks_end, len(years_interp))
#     result_25.loc[mask_region & result_25["Year"].isin(years_interp), "Stocks_sum"] = interpolated
#     result_25.loc[mask_region & result_25["Year"].isin(years_interp), "intensity"] = interpolated / result_25.loc[mask_region & result_25["Year"].isin(years_interp), "Vkm_sum"]

# intensity_mean = mean_intensity_2024
# result_mean = result.copy()
# mask_2060_mean = (result_mean["Year"] == 2060) & (result_mean["region"].isin(high_intensity_regions))
# result_mean.loc[mask_2060_mean, "intensity"] = intensity_mean
# result_mean.loc[mask_2060_mean, "Stocks_sum"] = result_mean.loc[mask_2060_mean, "intensity"] * result_mean.loc[mask_2060_mean, "Vkm_sum"]

# for region in high_intensity_regions:
#     mask_region = result_mean["region"] == region
#     years_interp = np.arange(2024, 2061)
#     stocks_start = result_mean.loc[(mask_region) & (result_mean["Year"] == 2024), "Stocks_sum"].values[0]
#     stocks_end = result_mean.loc[(mask_region) & (result_mean["Year"] == 2060), "Stocks_sum"].values[0]
#     interpolated = np.linspace(stocks_start, stocks_end, len(years_interp))
#     result_mean.loc[mask_region & result_mean["Year"].isin(years_interp), "Stocks_sum"] = interpolated
#     result_mean.loc[mask_region & result_mean["Year"].isin(years_interp), "intensity"] = interpolated / result_mean.loc[mask_region & result_mean["Year"].isin(years_interp), "Vkm_sum"]

# global_before = result_before.groupby("Year")["Stocks_sum"].sum().reset_index()
# global_after_5  = result_5.groupby("Year")["Stocks_sum"].sum().reset_index()
# global_after_25 = result_25.groupby("Year")["Stocks_sum"].sum().reset_index()
# global_after_mean = result_mean.groupby("Year")["Stocks_sum"].sum().reset_index()

# plt.figure(figsize=(10,6))
# plt.plot(global_before["Year"], global_before["Stocks_sum"], linestyle="-", label="Reference")
# plt.plot(global_after_5["Year"], global_after_5["Stocks_sum"], linestyle="--", color="orange", label="Above mean capped at 5th percentile intensity")
# plt.plot(global_after_25["Year"], global_after_25["Stocks_sum"], linestyle="--", color="red", label="Above mean capped at 25th percentile intensity")
# plt.plot(global_after_mean["Year"], global_after_mean["Stocks_sum"], linestyle="-", color="black", label="Above mean capped at mean intensity intensity")
# plt.ylabel("Total stocks in roads (Gt)")
# plt.title("Reference infrastructure variations")
# plt.ylim(bottom=0)
# plt.legend()
# plt.grid(True)
# plt.show()

# # Merged 

# fig, axes = plt.subplots(1, 2, figsize=(10, 6), gridspec_kw={'width_ratios': [1, 1]})

# mean_intensity = result.loc[result["Year"] == 2024, "intensity"].mean()
# median_intensity = np.median(result.loc[result["Year"] == 2024, "intensity"])
# p25 = np.percentile(result.loc[result["Year"] == 2024, "intensity"], 25)
# p5 = np.percentile(result.loc[result["Year"] == 2024, "intensity"], 5)

# result_sorted = result.loc[result["Year"] == 2024].sort_values(by="intensity", ascending=False)

# axes[0].bar(result_sorted["region"], result_sorted["intensity"], color="skyblue")
# axes[0].axhline(mean_intensity, color="black", linestyle="-", label=f"Mean = {mean_intensity:.2f}")
# axes[0].axhline(median_intensity, color="black", linestyle=":", label=f"Median = {median_intensity:.2f}")
# axes[0].axhline(p25, color="orange", linestyle="--", label=f"25th percentile = {p25:.2f}")
# axes[0].axhline(p5, color="red", linestyle="--", label=f"5th percentile = {p5:.2f}")

# axes[0].set_xticklabels(result_sorted["region"], rotation=45, ha="right")
# axes[0].set_ylabel("Metric tons/vkm/yr (intensity)")
# axes[0].set_title("a) Road stock intensities per region (2024)")
# axes[0].legend()

# axes[1].plot(global_before["Year"], global_before["Stocks_sum"], linestyle="-", label="Reference")
# axes[1].plot(global_after_5["Year"], global_after_5["Stocks_sum"], linestyle="--", color="red", label="Above mean regions capped at 5th percentile")
# axes[1].plot(global_after_25["Year"], global_after_25["Stocks_sum"], linestyle="--", color="orange", label="Above mean regions capped at 25th percentile")
# axes[1].plot(global_after_mean["Year"], global_after_mean["Stocks_sum"], linestyle="-", color="black", label="Above mean regions capped at mean intensity")
# axes[1].set_ylabel("Global road infrastructure stocks (Gt)")
# axes[1].set_xlabel("Year")
# axes[1].set_title("b) Reference scenario variations")
# axes[1].set_ylim(bottom=0)
# axes[1].legend()
# axes[1].grid(True)

# plt.tight_layout()
# plt.savefig('output/figures/analysis/reference_variations.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Boxplot: t/cap per income level and SSP region

# stocks_2024_data_pop_inc = stocks_forecast_ScP1.copy()
# stocks_2024_data_pop_inc = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['Year'] == 2024]
# stocks_2024_data_pop_inc = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['Sensit'] == 'mean']
# stocks_2024_data_pop_inc = stocks_2024_data_pop_inc.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
# stocks_2024_data_pop_inc = pd.merge(stocks_2024_data_pop_inc, corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# input_pop_2024 = input_pop[input_pop['Year'] == 2024]
# stocks_2024_data_pop_inc = pd.merge(stocks_2024_data_pop_inc, input_pop_2024[['ISO3_CODE', 'Pop']], on='ISO3_CODE', how='left')
# stocks_2024_data_pop_inc['Stocks_cap'] = stocks_2024_data_pop_inc['Stocks'] / stocks_2024_data_pop_inc['Pop']
# stocks_2024_data_pop_inc['region_code'] = pd.Categorical(stocks_2024_data_pop_inc['region_code'], categories=ord_inc, ordered=True)

# stocks_2024_data_pop_ssp = stocks_forecast_ScP1.copy()
# stocks_2024_data_pop_ssp = stocks_2024_data_pop_ssp[stocks_2024_data_pop_ssp['Year'] == 2024]
# stocks_2024_data_pop_ssp = stocks_2024_data_pop_ssp[stocks_2024_data_pop_ssp['Sensit'] == 'mean']
# stocks_2024_data_pop_ssp = stocks_2024_data_pop_ssp.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
# stocks_2024_data_pop_ssp = pd.merge(stocks_2024_data_pop_ssp, corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')
# stocks_2024_data_pop_ssp = pd.merge(stocks_2024_data_pop_ssp, input_pop_2024[['ISO3_CODE', 'Pop']], on='ISO3_CODE', how='left')
# stocks_2024_data_pop_ssp['Stocks_cap'] = stocks_2024_data_pop_ssp['Stocks'] / stocks_2024_data_pop_ssp['Pop']
# stocks_2024_data_pop_ssp['SSP_R12'] = stocks_2024_data_pop_ssp['SSP_R12'].str.replace('R12_', '')

# median_stocks_cap = stocks_2024_data_pop_ssp.groupby('SSP_R12')['Stocks_cap'].median().reset_index()
# sorted_ssp = median_stocks_cap.sort_values(by='Stocks_cap', ascending=False)['SSP_R12'].tolist()
# stocks_2024_data_pop_ssp['SSP_R12'] = pd.Categorical(stocks_2024_data_pop_ssp['SSP_R12'], categories=sorted_ssp, ordered=True)

# new_palette = {key.replace('R12_', ''): value for key, value in col_ssp.items()}

# plt.figure(figsize=(12, 6))
# gs = gridspec.GridSpec(1, 3, width_ratios=[1, 2, 0])

# ax1 = plt.subplot(gs[0:1, 0:1])
# boxplot = sns.boxplot(
#     x='region_code', y='Stocks_cap', 
#     data=stocks_2024_data_pop_inc, 
#     order=ord_inc, 
#     palette=['gray', 'gray', 'gray', 'gray'],  
#     showfliers=False, width=0.6, ax=ax1)

# for patch in boxplot.patches:
#     patch.set_alpha(0.6)

# x_jitter = 0.2  
# x_positions = stocks_2024_data_pop_inc['region_code'].cat.codes + np.random.uniform(-x_jitter, x_jitter, size=len(stocks_2024_data_pop_inc))
# ax1.scatter(x_positions, stocks_2024_data_pop_inc['Stocks_cap'], color='black', alpha=0.4, edgecolor='k', linewidth=0.5, s=30)

# ax1.set_xticks(range(len(ord_inc)))
# ax1.set_xticklabels(ord_inc)
# ax1.set_ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
# ax1.set_title('b) Stocks per income region', fontsize=font_size_norm + 3)
# ax1.tick_params(axis='both', labelsize=font_size_norm + 2)
# ax1.set_ylim(0, 300)
# ax1.grid(axis='y', linestyle='--')
# ax1.set_xlabel('')

# ax2 = plt.subplot(gs[0:1, 1:3])
# boxplot = sns.boxplot(
#     x='SSP_R12', y='Stocks_cap', 
#     data=stocks_2024_data_pop_ssp, 
#     order=sorted_ssp, 
#     palette=new_palette,
#     showfliers=False, width=0.6, ax=ax2)

# for patch in boxplot.patches:
#     patch.set_alpha(0.8)

# x_jitter = 0.2
# x_positions = stocks_2024_data_pop_ssp['SSP_R12'].cat.codes + np.random.uniform(-x_jitter, x_jitter, size=len(stocks_2024_data_pop_ssp))
# scatter_colors = stocks_2024_data_pop_ssp['SSP_R12'].map(new_palette)  

# ax2.scatter(x_positions, stocks_2024_data_pop_ssp['Stocks_cap'], color=scatter_colors, alpha=0.7, edgecolor='k', linewidth=0.5, s=30)

# ax2.set_xticks(range(len(sorted_ssp)))
# ax2.set_xticklabels(sorted_ssp)
# ax2.set_ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
# ax2.set_title('c) Stocks per geographical region', fontsize=font_size_norm + 3)
# ax2.tick_params(axis='both', labelsize=font_size_norm + 2)
# ax2.set_ylim(0, 300)
# ax2.grid(axis='y', linestyle='--')
# ax2.set_xlabel('')

# plt.tight_layout(rect=[0, 0, 1, 0.96])
# plt.savefig('output/figures/analysis/boxplots.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_1bc = stocks_2024_data_pop_inc.copy()
# SI_data_fig_1bc = SI_data_fig_1bc.merge(stocks_2024_data_pop_ssp[['ISO3_CODE', 'SSP_R12']], on=['ISO3_CODE'], how='left')
# SI_data_fig_1bc = SI_data_fig_1bc.drop(columns=['Year', 'Pop', 'Stocks'])
# SI_data_fig_1bc = SI_data_fig_1bc.dropna(subset=['Stocks_cap'])
# SI_data_fig_1bc = SI_data_fig_1bc.rename(columns={'ISO3_CODE': 'Country', 'region_code': 'Income_level', 'SSP_R12': 'SSP_region', 'Stocks': 'Stocks_t'})
# SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('UMI', 'Upper middle-income', regex=True)
# SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('LMI', 'Lower middle-income', regex=True)
# SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('HI', 'High-income', regex=True)
# SI_data_fig_1bc['Income_level'] = SI_data_fig_1bc['Income_level'].str.replace('LI', 'Low-income', regex=True)
# SI_data_fig_1bc = SI_data_fig_1bc[['Country', 'SSP_region', 'Income_level', 'Stocks_cap']]

# #%%%%% Lorenz curve with Gini indicators plus country bars (main drivers of change) – Refeference, StockConv, ShiftToRail

# # Gini 

# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr.copy()
# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.groupby(['ISO3_CODE', 'Year', 'Scenario'])['Stocks'].sum().reset_index()
# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.dropna(subset=['Pop'])

# def compute_gini(stocks_data):
    
#     # Calculate shares
#     stocks_data['Share_Stocks'] = stocks_data['Stocks'] / stocks_data['Stocks'].sum()
#     stocks_data['Share_Pop'] = stocks_data['Pop'] / stocks_data['Pop'].sum()
#     stocks_data['Percap'] = stocks_data['Share_Stocks'] / stocks_data['Share_Pop']
#     stocks_data = stocks_data.sort_values(by='Percap', ascending=True)

#     # Cumulative shares
#     stocks_data['cumShare_Stocks'] = stocks_data['Share_Stocks'].cumsum()
#     stocks_data['cumShare_Pop'] = stocks_data['Share_Pop'].cumsum()

#     # Gini calculation
#     stocks_data['prev_cumShare_Pop'] = stocks_data['cumShare_Pop'].shift(1)
#     stocks_data['prev_cumShare_Stocks'] = stocks_data['cumShare_Stocks'].shift(1)
#     stocks_data['area_under_eq'] = (stocks_data['cumShare_Pop'] - stocks_data['prev_cumShare_Pop']) * \
#                                     (stocks_data['cumShare_Stocks'] + stocks_data['prev_cumShare_Stocks']) * 0.5
#     stocks_data['area_under_eq'] = stocks_data['area_under_eq'].fillna(0)
#     stocks_data.drop(columns=['prev_cumShare_Pop', 'prev_cumShare_Stocks'], inplace=True)
#     gini = 1 - 2 * stocks_data['area_under_eq'].sum()
    
#     return stocks_data, gini  

# def process_data(year, scenario):
    
#     data = stocks_forecast_comb_aggr_sum[((stocks_forecast_comb_aggr_sum['Year'] == year) & (stocks_forecast_comb_aggr_sum['Scenario'] == scenario))]
#     data = data[['ISO3_CODE', 'Stocks', 'Pop']]
    
#     return compute_gini(data)

# lorenz_ScP1_2024, gini_ScP1_2024 = process_data(2024, 'ScP1')
# lorenz_ScP1_2060, gini_ScP1_2060 = process_data(2060, 'ScP1')
# lorenz_ScP2_2060, gini_ScP2_2060 = process_data(2060, 'ScP2')
# lorenz_ScP3_2060, gini_ScP3_2060 = process_data(2060, 'ScP3')

# # Country bars ScP2

# stocks_filtered_ScP2 = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]
# stocks_summary_ScP2 = stocks_filtered_ScP2.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
# stocks_summary_ScP2 = stocks_summary_ScP2.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# stocks_pivot_ScP2 = stocks_summary_ScP2.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()
# stocks_pivot_ScP2.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060']
# stocks_pivot_ScP2 = stocks_pivot_ScP2.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
# stocks_pivot_ScP2['Percentage_Change'] = ((stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']) / stocks_pivot_ScP2['Stocks_2024']) * 100

# stocks_pivot_ScP2['Absolute_Change'] = stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']
# top_countries_ScP2 = stocks_pivot_ScP2.nlargest(20, 'Absolute_Change') 

# averages_ScP2 = stocks_pivot_ScP2.groupby('region_code')['Percentage_Change'].mean()
# hi_avg_ScP2 =   averages_ScP2.get('HI', 0)
# umi_avg_ScP2 =  averages_ScP2.get('UMI', 0)
# lmi_avg_ScP2 =  averages_ScP2.get('LMI', 0)
# li_avg_ScP2 =   averages_ScP2.get('LI', 0)

# stocks_pivot_filtered_ScP2 = stocks_pivot_ScP2[stocks_pivot_ScP2['Percentage_Change'] >= 800]

# # Country bars ScP3

# stocks_filtered_ScP3 = stocks_forecast_ScP3[stocks_forecast_ScP3['Year'].isin([2024, 2060])]
# stocks_summary_ScP3 = stocks_filtered_ScP3.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
# stocks_summary_ScP3 = stocks_summary_ScP3.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# stocks_pivot_ScP3 = stocks_summary_ScP3.pivot(index='ISO3_CODE', columns='Year', values='Stocks').reset_index()
# stocks_pivot_ScP3.columns = ['ISO3_CODE', 'Stocks_2024', 'Stocks_2060']
# stocks_pivot_ScP3 = stocks_pivot_ScP3.merge(corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')
# stocks_pivot_ScP3['Percentage_Change'] = ((stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']) / stocks_pivot_ScP3['Stocks_2024']) * 100

# stocks_pivot_ScP3['Absolute_Change'] = stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']
# top_countries_ScP3 = stocks_pivot_ScP3.nlargest(20, 'Absolute_Change') # Set number of countries listed

# averages_ScP3 = stocks_pivot_ScP3.groupby('region_code')['Percentage_Change'].mean()
# hi_avg_ScP3 =   averages_ScP3.get('HI', 0)
# umi_avg_ScP3 =  averages_ScP3.get('UMI', 0)
# lmi_avg_ScP3 =  averages_ScP3.get('LMI', 0)
# li_avg_ScP3 =   averages_ScP3.get('LI', 0)

# stocks_pivot_filtered_ScP3 = stocks_pivot_ScP3[stocks_pivot_ScP3['Percentage_Change'] >= 840]
# stocks_pivot_filtered_ScP3

# # Plot

# def plot_combined_multiplot_flipped_full_height(width=20, height=12):
    
#     fig = plt.figure(figsize=(width, height))
#     gs = fig.add_gridspec(2, 3, width_ratios=[2.9, 1.4, 1.4], height_ratios=[1, 1])

#     title_fontsize  = 26
#     axis_fontsize   = 24
#     tick_fontsize   = 24
#     legend_fontsize = 24
#     label_fontsize  = 24

#     ax_lorenz = fig.add_subplot(gs[:, 0])
#     ax_lorenz.plot(lorenz_ScP1_2024['cumShare_Pop'], lorenz_ScP1_2024['cumShare_Stocks'], label=f'2024 - Reference (Gini: {gini_ScP1_2024:.2f})', color='black', linewidth=5)
#     ax_lorenz.plot(lorenz_ScP1_2060['cumShare_Pop'], lorenz_ScP1_2060['cumShare_Stocks'], label=f'2060 - Reference (Gini: {gini_ScP1_2060:.2f})', color='#43A1D3', linewidth=5)
#     ax_lorenz.plot(lorenz_ScP2_2060['cumShare_Pop'], lorenz_ScP2_2060['cumShare_Stocks'], label=f'2060 - StockConv (Gini: {gini_ScP2_2060:.2f})', color='#FF982F', linewidth=5)
#     ax_lorenz.plot(lorenz_ScP3_2060['cumShare_Pop'], lorenz_ScP3_2060['cumShare_Stocks'], label=f'2060 - ShiftToRail (Gini: {gini_ScP3_2060:.2f})', color='#2BA02B', linewidth=5)
#     ax_lorenz.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=3)

#     ax_lorenz.set_xlabel('Cumulative share of population (%)', fontsize=axis_fontsize)
#     ax_lorenz.set_ylabel('Cumulative share of material stocks (%)', fontsize=axis_fontsize)
#     ax_lorenz.set_title('a) Lorenz curve of material stocks', fontsize=title_fontsize)
#     ax_lorenz.tick_params(axis='both', labelsize=tick_fontsize)
#     ax_lorenz.legend(fontsize=legend_fontsize)
#     ax_lorenz.grid(True)
#     ax_lorenz.set_aspect('equal', 'box')
    
#     ax_lorenz.xaxis.set_major_locator(ticker.MultipleLocator(0.25))
#     ax_lorenz.yaxis.set_major_locator(ticker.MultipleLocator(0.25))

#     ax_bar1 = fig.add_subplot(gs[0, 1])
    
#     if not stocks_pivot_filtered_ScP2.empty:
        
#         bar1 = sns.barplot(
#             data=stocks_pivot_filtered_ScP2.sort_values(by='Percentage_Change', ascending=False),
#             x='ISO3_CODE',
#             y='Percentage_Change',
#             hue='region_code',
#             palette=col_inc,
#             dodge=False,
#             ax=ax_bar1,
#             width=1)
        
#         for patch in bar1.patches:
#             patch.set_edgecolor('black')
#             patch.set_linewidth(0.5)

#         ax_bar1.axhline(y=hi_avg_ScP2, color=col_inc['HI'], linewidth=4)  
#         ax_bar1.axhline(y=hi_avg_ScP2 + 0.5, color='black', linewidth=1)  

#         ax_bar1.axhline(y=umi_avg_ScP2, color=col_inc['UMI'], linewidth=4)  
#         ax_bar1.axhline(y=umi_avg_ScP2 + 0.5, color='black', linewidth=1)  

#         ax_bar1.axhline(y=lmi_avg_ScP2, color=col_inc['LMI'], linewidth=4)  
#         ax_bar1.axhline(y=lmi_avg_ScP2 + 0.5, color='black', linewidth=1)  

#         ax_bar1.axhline(y=li_avg_ScP2, color=col_inc['LI'], linewidth=4)  
#         ax_bar1.axhline(y=li_avg_ScP2 + 0.5, color='black', linewidth=1)  
        
#         ax_bar1.set_title('b) Percentage change (StockConv)', fontsize=title_fontsize)
#         ax_bar1.set_ylabel('Percentage change (%)', fontsize=axis_fontsize)
#         ax_bar1.set_xlabel('')
#         ax_bar1.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
#         ax_bar1.tick_params(axis='y', labelsize=tick_fontsize)
#         ax_bar1.grid(True, which='both', linestyle='--', linewidth=0.7)
#         ax_bar1.legend_.remove()
        
#     else:
#         ax_bar1.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

#     ax_bar2 = fig.add_subplot(gs[1, 1])
    
#     bar2 = sns.barplot(
#         data=top_countries_ScP2.sort_values(by='Absolute_Change', ascending=False),
#         x='ISO3_CODE',
#         y='Absolute_Change',
#         hue='region_code',
#         palette=col_inc,
#         dodge=False,
#         ax=ax_bar2,
#         width=1)

#     for patch in bar2.patches:
#         patch.set_edgecolor('black')
#         patch.set_linewidth(0.5)
    
#     ax_bar2.set_title('c) Absolute change (StockConv)', fontsize=title_fontsize)
#     ax_bar2.set_ylabel('Material added (Gt)', fontsize=axis_fontsize)
#     ax_bar2.set_xlabel('')
#     ax_bar2.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
#     ax_bar2.tick_params(axis='y', labelsize=tick_fontsize)
#     ax_bar2.grid(True, which='both', linestyle='--', linewidth=0.7)
    
#     handles, labels = ax_bar2.get_legend_handles_labels()
#     order = ['HI', 'UMI', 'LMI', 'LI']
#     sorted_handles_labels = sorted(zip(handles, labels), key=lambda x: order.index(x[1]))
#     handles, labels = zip(*sorted_handles_labels)
#     ax_bar2.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')

#     ax_bar3 = fig.add_subplot(gs[0, 2])
    
#     if not stocks_pivot_filtered_ScP3.empty:
        
#         bar3 = sns.barplot(
#             data=stocks_pivot_filtered_ScP3.sort_values(by='Percentage_Change', ascending=False),
#             x='ISO3_CODE',
#             y='Percentage_Change',
#             hue='region_code',
#             palette=col_inc,
#             dodge=False,
#             ax=ax_bar3,
#             width=1)
        
#         for patch in bar3.patches:
#             patch.set_edgecolor('black')
#             patch.set_linewidth(0.5)

#         ax_bar3.axhline(y=hi_avg_ScP3, color=col_inc['HI'], linewidth=4)  
#         ax_bar3.axhline(y=hi_avg_ScP3 + 0.5, color='black', linewidth=1)  

#         ax_bar3.axhline(y=umi_avg_ScP3, color=col_inc['UMI'], linewidth=4)  
#         ax_bar3.axhline(y=umi_avg_ScP3 + 0.5, color='black', linewidth=1)  

#         ax_bar3.axhline(y=lmi_avg_ScP3, color=col_inc['LMI'], linewidth=4)  
#         ax_bar3.axhline(y=lmi_avg_ScP3 + 0.5, color='black', linewidth=1)  

#         ax_bar3.axhline(y=li_avg_ScP3, color=col_inc['LI'], linewidth=4)  
#         ax_bar3.axhline(y=li_avg_ScP3 + 0.5, color='black', linewidth=1)  
        
#         ax_bar3.set_title('d) Percentage change (ShiftToRail)', fontsize=title_fontsize)
#         ax_bar3.set_ylabel('Percentage change (%)', fontsize=axis_fontsize)
#         ax_bar3.set_xlabel('')
#         ax_bar3.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
#         ax_bar3.tick_params(axis='y', labelsize=tick_fontsize)
#         ax_bar3.grid(True, which='both', linestyle='--', linewidth=0.7)
#         ax_bar3.legend_.remove()
        
#     else:
#         ax_bar3.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

#     ax_bar4 = fig.add_subplot(gs[1, 2])
    
#     bar4 = sns.barplot(
#         data=top_countries_ScP3.sort_values(by='Absolute_Change', ascending=False),
#         x='ISO3_CODE',
#         y='Absolute_Change',
#         hue='region_code',
#         palette=col_inc,
#         dodge=False,
#         ax=ax_bar4,
#         width=1)

#     for patch in bar4.patches:
#         patch.set_edgecolor('black')
#         patch.set_linewidth(0.5)
    
#     ax_bar4.set_title('e) Absolute change (ShiftToRail)', fontsize=title_fontsize)
#     ax_bar4.set_ylabel('Material added (Gt)', fontsize=axis_fontsize)
#     ax_bar4.set_xlabel('')
#     ax_bar4.tick_params(axis='x', rotation=90, labelsize=tick_fontsize-2)
#     ax_bar4.tick_params(axis='y', labelsize=tick_fontsize)
#     ax_bar4.grid(True, which='both', linestyle='--', linewidth=0.7)

#     def format_gigatons(x, pos):
#         return f'{x * 1e-9:.0f}'

#     ax_bar1.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar2.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar2.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
#     ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    
#     ax_bar3.set_ylim(ax_bar1.get_ylim()) 
#     ax_bar4.set_ylim(ax_bar2.get_ylim()) 

#     ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar3.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

#     ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    
#     handles, labels = ax_bar4.get_legend_handles_labels()
#     sorted_handles_labels = sorted(zip(handles, labels), key=lambda x: order.index(x[1]))
#     handles, labels = zip(*sorted_handles_labels)
#     ax_bar4.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')
#     ax_bar4.legend(handles=handles, labels=labels, title='', fontsize=legend_fontsize, loc='upper right')

#     plt.tight_layout(rect=[0, 0, 0.9, 1])

#     plt.savefig('output/figures/analysis/lorenz_country_bars.svg', format='svg', bbox_inches='tight')
#     plt.show()

# plot_combined_multiplot_flipped_full_height(width=27.5, height=12)

# #%%%%% Lorenz curve with Gini indicators plus SSP region bars (main drivers of change) – Refeference, StockConv, ShiftToRail

# # Gini 

# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr.copy()
# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.groupby(['ISO3_CODE', 'Year', 'Scenario'])['Stocks'].sum().reset_index()
# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.merge(input_pop, on=['ISO3_CODE', 'Year'], how='left')
# stocks_forecast_comb_aggr_sum = stocks_forecast_comb_aggr_sum.dropna(subset=['Pop'])

# def compute_gini(stocks_data):
    
#     # Calculate shares
#     stocks_data['Share_Stocks'] = stocks_data['Stocks'] / stocks_data['Stocks'].sum()
#     stocks_data['Share_Pop'] = stocks_data['Pop'] / stocks_data['Pop'].sum()
#     stocks_data['Percap'] = stocks_data['Share_Stocks'] / stocks_data['Share_Pop']
#     stocks_data = stocks_data.sort_values(by='Percap', ascending=True)

#     # Cumulative shares
#     stocks_data['cumShare_Stocks'] = stocks_data['Share_Stocks'].cumsum()
#     stocks_data['cumShare_Pop'] = stocks_data['Share_Pop'].cumsum()

#     # Gini calculation
#     stocks_data['prev_cumShare_Pop'] = stocks_data['cumShare_Pop'].shift(1)
#     stocks_data['prev_cumShare_Stocks'] = stocks_data['cumShare_Stocks'].shift(1)
#     stocks_data['area_under_eq'] = (stocks_data['cumShare_Pop'] - stocks_data['prev_cumShare_Pop']) * \
#                                     (stocks_data['cumShare_Stocks'] + stocks_data['prev_cumShare_Stocks']) * 0.5
#     stocks_data['area_under_eq'] = stocks_data['area_under_eq'].fillna(0)
#     stocks_data.drop(columns=['prev_cumShare_Pop', 'prev_cumShare_Stocks'], inplace=True)
#     gini = 1 - 2 * stocks_data['area_under_eq'].sum()
    
#     return stocks_data, gini  

# def process_data(year, scenario):
    
#     data = stocks_forecast_comb_aggr_sum[((stocks_forecast_comb_aggr_sum['Year'] == year) & (stocks_forecast_comb_aggr_sum['Scenario'] == scenario))]
#     data = data[['ISO3_CODE', 'Stocks', 'Pop']]
    
#     return compute_gini(data)

# lorenz_ScP1_2024, gini_ScP1_2024 = process_data(2024, 'ScP1')
# lorenz_ScP1_2060, gini_ScP1_2060 = process_data(2060, 'ScP1')
# lorenz_ScP2_2060, gini_ScP2_2060 = process_data(2060, 'ScP2')
# lorenz_ScP3_2060, gini_ScP3_2060 = process_data(2060, 'ScP3')

# # Country bars ScP2

# spatial_resolution = 'SSP_R12' # Select country (ISO3_CODE) or regional (SSP_R12) resolution

# stocks_filtered_ScP2 = stocks_forecast_ScP2[stocks_forecast_ScP2['Year'].isin([2024, 2060])]
# stocks_filtered_ScP2 = stocks_filtered_ScP2.merge(corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')

# stocks_summary_ScP2 = stocks_filtered_ScP2.groupby([spatial_resolution, 'Year'])['Stocks'].sum().reset_index() 

# stocks_summary_ScP2_inc = stocks_filtered_ScP2.groupby(['region_code', 'Year'])['Stocks'].sum().reset_index()

# stocks_pivot_ScP2 = stocks_summary_ScP2.pivot(index=spatial_resolution, columns='Year', values='Stocks').reset_index()
# stocks_pivot_ScP2.columns = [spatial_resolution, 'Stocks_2024', 'Stocks_2060']
# stocks_pivot_ScP2['Percentage_Change'] = ((stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']) / stocks_pivot_ScP2['Stocks_2024']) * 100

# stocks_pivot_ScP2_inc = stocks_summary_ScP2_inc.pivot(index='region_code', columns='Year', values='Stocks').reset_index()
# stocks_pivot_ScP2_inc.columns = ['region_code', 'Stocks_2024', 'Stocks_2060']
# stocks_pivot_ScP2_inc['Percentage_Change'] = ((stocks_pivot_ScP2_inc['Stocks_2060'] - stocks_pivot_ScP2_inc['Stocks_2024']) / stocks_pivot_ScP2_inc['Stocks_2024']) * 100

# stocks_pivot_ScP2['Absolute_Change'] = stocks_pivot_ScP2['Stocks_2060'] - stocks_pivot_ScP2['Stocks_2024']
# top_countries_ScP2 = stocks_pivot_ScP2.nlargest(12, 'Absolute_Change') 
# top_countries_ScP2

# averages_ScP2 = stocks_pivot_ScP2_inc.groupby('region_code')['Percentage_Change'].mean()
# hi_avg_ScP2 =   averages_ScP2.get('HI', 0)
# umi_avg_ScP2 =  averages_ScP2.get('UMI', 0)
# lmi_avg_ScP2 =  averages_ScP2.get('LMI', 0)
# li_avg_ScP2 =   averages_ScP2.get('LI', 0)

# stocks_pivot_filtered_ScP2 = stocks_pivot_ScP2[stocks_pivot_ScP2['Percentage_Change'] >= 0]

# # Country bars ScP3

# spatial_resolution = 'SSP_R12' # Select country (ISO3_CODE) or regional (SSP_R12) resolution

# stocks_filtered_ScP3 = stocks_forecast_ScP3[stocks_forecast_ScP3['Year'].isin([2024, 2060])]
# stocks_filtered_ScP3 = stocks_filtered_ScP3.merge(corresp_regions[['ISO3_CODE', 'SSP_R12']], on='ISO3_CODE', how='left')

# stocks_summary_ScP3 = stocks_filtered_ScP3.groupby([spatial_resolution, 'Year'])['Stocks'].sum().reset_index()

# stocks_summary_ScP3_inc = stocks_filtered_ScP3.groupby(['region_code', 'Year'])['Stocks'].sum().reset_index()

# stocks_pivot_ScP3 = stocks_summary_ScP3.pivot(index=spatial_resolution, columns='Year', values='Stocks').reset_index()
# stocks_pivot_ScP3.columns = [spatial_resolution, 'Stocks_2024', 'Stocks_2060']
# stocks_pivot_ScP3['Percentage_Change'] = ((stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']) / stocks_pivot_ScP3['Stocks_2024']) * 100

# stocks_pivot_ScP3_inc = stocks_summary_ScP3_inc.pivot(index='region_code', columns='Year', values='Stocks').reset_index()
# stocks_pivot_ScP3_inc.columns = ['region_code', 'Stocks_2024', 'Stocks_2060']
# stocks_pivot_ScP3_inc['Percentage_Change'] = ((stocks_pivot_ScP3_inc['Stocks_2060'] - stocks_pivot_ScP3_inc['Stocks_2024']) / stocks_pivot_ScP3_inc['Stocks_2024']) * 100

# stocks_pivot_ScP3['Absolute_Change'] = stocks_pivot_ScP3['Stocks_2060'] - stocks_pivot_ScP3['Stocks_2024']
# top_countries_ScP3 = stocks_pivot_ScP3.nlargest(12, 'Absolute_Change') 
# top_countries_ScP3

# averages_ScP3 = stocks_pivot_ScP3_inc.groupby('region_code')['Percentage_Change'].mean()
# hi_avg_ScP3 =   averages_ScP3.get('HI', 0)
# umi_avg_ScP3 =  averages_ScP3.get('UMI', 0)
# lmi_avg_ScP3 =  averages_ScP3.get('LMI', 0)
# li_avg_ScP3 =   averages_ScP3.get('LI', 0)

# stocks_pivot_filtered_ScP3 = stocks_pivot_ScP3[stocks_pivot_ScP3['Percentage_Change'] >= 0]

# # Plot

# def plot_combined_multiplot_flipped_full_height(width=20, height=12):
    
#     fig = plt.figure(figsize=(width, height))
#     gs = fig.add_gridspec(2, 3, width_ratios=[2.9, 1.3, 1.3], height_ratios=[1, 1])

#     title_fontsize  = 32
#     axis_fontsize   = 28
#     tick_fontsize   = 26
#     legend_fontsize = 26
#     label_fontsize  = 26

#     ax_lorenz = fig.add_subplot(gs[:, 0])
#     ax_lorenz.plot(lorenz_ScP1_2024['cumShare_Pop'], lorenz_ScP1_2024['cumShare_Stocks'], label=f'2024 - Reference (Gini: {gini_ScP1_2024:.2f})', color='black', linewidth=5)
#     ax_lorenz.plot(lorenz_ScP1_2060['cumShare_Pop'], lorenz_ScP1_2060['cumShare_Stocks'], label=f'2060 - Reference (Gini: {gini_ScP1_2060:.2f})', color='#43A1D3', linewidth=5)
#     ax_lorenz.plot(lorenz_ScP2_2060['cumShare_Pop'], lorenz_ScP2_2060['cumShare_Stocks'], label=f'2060 - StockConv (Gini: {gini_ScP2_2060:.2f})', color='#FF982F', linewidth=5)
#     ax_lorenz.plot(lorenz_ScP3_2060['cumShare_Pop'], lorenz_ScP3_2060['cumShare_Stocks'], label=f'2060 - ShiftToRail (Gini: {gini_ScP3_2060:.2f})', color='#2BA02B', linewidth=5)
#     ax_lorenz.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=3)

#     ax_lorenz.set_xlabel('Cumulative share of population (%)', fontsize=axis_fontsize)
#     ax_lorenz.set_ylabel('Cumulative share of material stocks (%)', fontsize=axis_fontsize)
#     ax_lorenz.set_title('a) Lorenz curve of material stocks', fontsize=title_fontsize)
#     ax_lorenz.tick_params(axis='both', labelsize=tick_fontsize)
#     ax_lorenz.legend(fontsize=legend_fontsize)
#     ax_lorenz.grid(True)
#     ax_lorenz.set_aspect('equal', 'box')
    
#     ax_lorenz.xaxis.set_major_locator(ticker.MultipleLocator(0.25))
#     ax_lorenz.yaxis.set_major_locator(ticker.MultipleLocator(0.25))

#     ax_bar1 = fig.add_subplot(gs[0, 1])
    
#     if not stocks_pivot_filtered_ScP2.empty:
        
#         bar1 = sns.barplot(
#             data=stocks_pivot_filtered_ScP2.sort_values(by='Percentage_Change', ascending=False),
#             x=spatial_resolution,
#             y='Percentage_Change',
#             dodge=False,
#             ax=ax_bar1,
#             width=1,
#             palette=col_ssp)
        
#         for patch in bar1.patches:
#             patch.set_edgecolor('black')
#             patch.set_linewidth(0.5)

#         ax_bar1.axhline(y=hi_avg_ScP2, color=col_inc['HI'], linewidth=4)  
#         ax_bar1.axhline(y=hi_avg_ScP2 + 0.5, color='black', linewidth=1)  
#         ax_bar1.text(x=11.72, y=hi_avg_ScP2, s='HI', color='black', fontsize=label_fontsize, va='center', ha='left')

#         ax_bar1.axhline(y=umi_avg_ScP2, color=col_inc['UMI'], linewidth=4)  
#         ax_bar1.axhline(y=umi_avg_ScP2 + 0.5, color='black', linewidth=1)  
#         ax_bar1.text(x=11.72, y=umi_avg_ScP2, s='UMI', color='black', fontsize=label_fontsize, va='center', ha='left')

#         ax_bar1.axhline(y=lmi_avg_ScP2, color=col_inc['LMI'], linewidth=4)  
#         ax_bar1.axhline(y=lmi_avg_ScP2 + 0.5, color='black', linewidth=1)  
#         ax_bar1.text(x=11.72, y=lmi_avg_ScP2, s='LMI', color='black', fontsize=label_fontsize, va='center', ha='left')

#         ax_bar1.axhline(y=li_avg_ScP2, color=col_inc['LI'], linewidth=4)  
#         ax_bar1.axhline(y=li_avg_ScP2 + 0.5, color='black', linewidth=1)  
#         ax_bar1.text(x=11.72, y=li_avg_ScP2, s='LI', color='black', fontsize=label_fontsize, va='center', ha='left')
        
#         ax_bar1.set_title('b) StockConv change', fontsize=title_fontsize)
#         ax_bar1.set_ylabel('Percentage increase (%)', fontsize=axis_fontsize)
#         ax_bar1.set_xlabel('')
#         ax_bar1.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
#         ax_bar1.tick_params(axis='y', labelsize=tick_fontsize)
#         ax_bar1.grid(True, which='both', linestyle='--', linewidth=0.7)
        
#         ax_bar1.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar1.get_xticklabels()])
        
#     else:
#         ax_bar1.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

#     ax_bar2 = fig.add_subplot(gs[1, 1])
    
#     bar2 = sns.barplot(
#         data=top_countries_ScP2.sort_values(by='Absolute_Change', ascending=False),
#         x=spatial_resolution,
#         y='Absolute_Change',
#         dodge=False,
#         ax=ax_bar2,
#         width=1,
#         palette=col_ssp)

#     for patch in bar2.patches:
#         patch.set_edgecolor('black')
#         patch.set_linewidth(0.5)
    
#     ax_bar2.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar2.get_xticklabels()])

#     ax_bar2.set_title('', fontsize=title_fontsize)
#     ax_bar2.set_ylabel('Material added (Gt)', fontsize=axis_fontsize, labelpad=7.5)
#     ax_bar2.set_xlabel('')
#     ax_bar2.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
#     ax_bar2.tick_params(axis='y', labelsize=tick_fontsize)
#     ax_bar2.grid(True, which='both', linestyle='--', linewidth=0.7)

#     ax_bar3 = fig.add_subplot(gs[0, 2])
    
#     if not stocks_pivot_filtered_ScP3.empty:
        
#         bar3 = sns.barplot(
#             data=stocks_pivot_filtered_ScP3.sort_values(by='Percentage_Change', ascending=False),
#             x=spatial_resolution,
#             y='Percentage_Change',
#             dodge=False,
#             ax=ax_bar3,
#             width=1,
#             palette=col_ssp)
        
#         for patch in bar3.patches:
#             patch.set_edgecolor('black')
#             patch.set_linewidth(0.5)

#         ax_bar3.axhline(y=hi_avg_ScP3, color=col_inc['HI'], linewidth=4)  
#         ax_bar3.axhline(y=hi_avg_ScP3 + 0.5, color='black', linewidth=1)  
#         ax_bar3.text(x=11.72, y=hi_avg_ScP3, s='HI', color='black', fontsize=label_fontsize, va='center', ha='left')

#         ax_bar3.axhline(y=umi_avg_ScP3, color=col_inc['UMI'], linewidth=4)  
#         ax_bar3.axhline(y=umi_avg_ScP3 + 0.5, color='black', linewidth=1)  
#         ax_bar3.text(x=11.72, y=umi_avg_ScP3, s='UMI', color='black', fontsize=label_fontsize, va='center', ha='left')

#         ax_bar3.axhline(y=lmi_avg_ScP3, color=col_inc['LMI'], linewidth=4)  
#         ax_bar3.axhline(y=lmi_avg_ScP3 + 0.5, color='black', linewidth=1)  
#         ax_bar3.text(x=11.72, y=lmi_avg_ScP3, s='LMI', color='black', fontsize=label_fontsize, va='center', ha='left')

#         ax_bar3.axhline(y=li_avg_ScP3, color=col_inc['LI'], linewidth=4)  
#         ax_bar3.axhline(y=li_avg_ScP3 + 0.5, color='black', linewidth=1)  
#         ax_bar3.text(x=11.72, y=li_avg_ScP3, s='LI', color='black', fontsize=label_fontsize, va='center', ha='left')
        
#         ax_bar3.set_title('c) ShiftToRail change', fontsize=title_fontsize)
#         ax_bar3.set_xlabel('')
#         ax_bar3.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
#         ax_bar3.grid(True, which='both', linestyle='--', linewidth=0.7)
        
#         ax_bar3.set_ylabel('')
#         ax_bar3.tick_params(axis='y', left=False, labelleft=False)
        
#         ax_bar3.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar3.get_xticklabels()])
        
#     else:
#         ax_bar3.text(0.5, 0.5, 'No Data Available', horizontalalignment='center', verticalalignment='center', fontsize=16, color='red')

#     ax_bar4 = fig.add_subplot(gs[1, 2])
    
#     bar4 = sns.barplot(
#         data=top_countries_ScP3.sort_values(by='Absolute_Change', ascending=False),
#         x=spatial_resolution,
#         y='Absolute_Change',
#         dodge=False,
#         ax=ax_bar4,
#         width=1,
#         palette=col_ssp)

#     for patch in bar4.patches:
#         patch.set_edgecolor('black')
#         patch.set_linewidth(0.5)
    
#     ax_bar4.set_xticklabels([label.get_text().replace('R12_', '') for label in ax_bar4.get_xticklabels()])

#     ax_bar4.set_title('', fontsize=title_fontsize)
#     ax_bar4.set_ylabel('Cum. material added (Gt)', fontsize=axis_fontsize)
#     ax_bar4.set_xlabel('')
#     ax_bar4.tick_params(axis='x', rotation=90, labelsize=tick_fontsize)
#     ax_bar4.grid(True, which='both', linestyle='--', linewidth=0.7)
    
#     ax_bar4.set_ylabel('')
#     ax_bar4.tick_params(axis='y', left=False, labelleft=False)

#     def format_gigatons(x, pos):
#         return f'{x * 1e-9:.0f}'

#     ax_bar1.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar2.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar2.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
#     ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))
    
#     ax_bar3.set_ylim(ax_bar1.get_ylim()) 
#     ax_bar4.set_ylim(ax_bar2.get_ylim()) 

#     ax_bar3.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar3.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

#     ax_bar4.yaxis.set_major_locator(ticker.MaxNLocator(integer=True, prune='lower', nbins=5))
#     ax_bar4.yaxis.set_major_formatter(ticker.FuncFormatter(format_gigatons))

#     plt.tight_layout(rect=[0, 0, 0.95, 1])

#     plt.savefig('output/figures/analysis/lorenz_country_bars_ssp.svg', format='svg', bbox_inches='tight')
#     plt.show()

# plot_combined_multiplot_flipped_full_height(width=27.5, height=12)

# #%%%%% World map – SSP regions

# world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
# world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
# world = world[world['SOV_A3'] != 'ATA']

# world['SSP_R12'] = world['SSP_R12'].str.replace('R12_', '', regex=False)

# fig, ax = plt.subplots(1, 1, figsize=(15, 10))

# world.plot(
#     column='SSP_R12',
#     ax=ax,
#     legend=True,
#     cmap='Set3',
#     edgecolor='black',
#     missing_kwds={"color": "white", "label": "_nolegend_"},
#     legend_kwds={
#         'loc': 'lower center',
#         'bbox_to_anchor': (0.5, -0.1),
#         'ncol': world['SSP_R12'].nunique(),
#         'frameon': False,
#         'handletextpad': 0.3,
#         'columnspacing': 0.5,
#         'handlelength': 1})

# ax.set_title("MESSAGEix regions", fontsize=16)
# ax.axis('off')

# leg = ax.get_legend()

# plt.savefig('output/figures/analysis/map_SSP.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% World map (Per capita stocks) – Reference

# map_pie_data = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# map_pie_data = map_pie_data[map_pie_data['Year'] == 2024]
# map_pie_data = map_pie_data[map_pie_data['Scenario'] == 'ScP1']
# map_pie_data = map_pie_data.merge(corresp_types[['Type_new', 'Type_main']], left_on='Type', right_on='Type_new', how='left')
# map_pie_data = map_pie_data.groupby(['ISO3_CODE', 'Scenario', 'Year', 'Type_main'])[['Stocks']].sum().reset_index()

# map_pie_data.to_excel("output/figures/analysis/fig_pie_chart_data.xlsx", index=False)

# input_pop_2024 = input_pop[input_pop['Year'] == 2024]
# input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

# map_data_cap = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2024]
# map_data_cap = map_data_cap[map_data_cap['Scenario'] == 'ScP1']
# map_data_cap = map_data_cap[map_data_cap['Sensit'] == 'mean']
# map_data_cap = map_data_cap.groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# input_pop_2024 = input_pop[input_pop['Year'] == 2024]
# input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

# map_data_cap = pd.merge(map_data_cap, input_pop_2024, on=['ISO3_CODE'], how='inner')
# map_data_cap['Stocks_cap'] = map_data_cap['Stocks'] / map_data_cap['Pop_2024'] 

# stocks_cap_dnk = map_data_cap.loc[map_data_cap['ISO3_CODE'] == 'DNK', 'Stocks_cap'].values[0]
# map_data_cap = pd.concat([map_data_cap, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap': [stocks_cap_dnk]})], ignore_index=True)

# world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
# world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
# world = world.merge(map_data_cap, on="ISO3_CODE", how="left")

# vmin = world['Stocks_cap'].min()  
# vmax = world['Stocks_cap'].quantile(0.95)  

# fig, ax = plt.subplots(1, 1, figsize=(12, 8))
# world.plot(column='Stocks_cap', cmap='OrRd', legend=True, ax=ax, edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)  

# ax.set_axis_off()

# plt.savefig('output/figures/analysis/map_stocks_ScP1_2024.svg', format='svg', bbox_inches='tight')
# plt.show()

# # Legend separate

# vmin = world['Stocks_cap'].min()  
# vmax = world['Stocks_cap'].quantile(0.95)  

# cmap = mpl.cm.OrRd  
# norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)  

# fig, ax = plt.subplots(figsize=(0.5, 7))  
# fig.subplots_adjust(bottom=0.5)

# cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation='vertical')
# cbar.set_label('Metric tons per capita', fontsize=16)  
# cbar.ax.tick_params(labelsize=15)  

# plt.savefig('output/figures/analysis/map_stocks_legend_ScP1_2024.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_1a_1 = map_data_cap.copy()
# SI_data_fig_1a_1 = SI_data_fig_1a_1.drop(columns=['Year', 'Pop_2024'])
# SI_data_fig_1a_1 = SI_data_fig_1a_1.rename(columns={'ISO3_CODE': 'Country', 'Stocks': 'Stocks_t', 'Stocks_cap': 'Stocks_t_cap'})

# SI_data_fig_1a_2 = map_pie_data.copy()
# SI_data_fig_1a_2 = SI_data_fig_1a_2.drop(columns=['Year', 'Scenario'])
# SI_data_fig_1a_2 = SI_data_fig_1a_2.rename(columns={'ISO3_CODE': 'SSP_Region', 'Stocks': 'Stocks_t', 'Type_main': 'Class'})
# SI_data_fig_1a_2['SSP_Region'] = SI_data_fig_1a_2['SSP_Region'].str.replace('^R12_', '', regex=True)

# #%%%%% World map (Per capita stocks) – StockConv

# input_pop_2024 = input_pop[input_pop['Year'] == 2060]
# input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2060'})

# map_data_cap = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2060]
# map_data_cap = map_data_cap[map_data_cap['Scenario'] == 'ScP2']
# map_data_cap = map_data_cap[map_data_cap['Sensit'] == 'mean']
# map_data_cap = map_data_cap.groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# input_pop_2024 = input_pop[input_pop['Year'] == 2060]
# input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2060'})

# map_data_cap = pd.merge(map_data_cap, input_pop_2024, on=['ISO3_CODE'], how='inner')
# map_data_cap['Stocks_cap'] = map_data_cap['Stocks'] / map_data_cap['Pop_2060'] 

# stocks_cap_dnk = map_data_cap.loc[map_data_cap['ISO3_CODE'] == 'DNK', 'Stocks_cap'].values[0]
# map_data_cap = pd.concat([map_data_cap, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap': [stocks_cap_dnk]})], ignore_index=True)

# world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
# world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
# world = world.merge(map_data_cap, on="ISO3_CODE", how="left")

# vmin = world['Stocks_cap'].min()  
# vmax = world['Stocks_cap'].quantile(0.95)  

# fig, ax = plt.subplots(1, 1, figsize=(12, 8))
# world.plot(column='Stocks_cap', cmap='OrRd', legend=True, ax=ax, edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)  

# ax.set_axis_off()

# plt.savefig('output/figures/analysis/map_stocks_ScP2_2060_diff.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% World map (Per capita stocks additions) – Reference diff 2060 to 2024

# map_2024 = stocks_forecast_comb_aggr[
#     (stocks_forecast_comb_aggr['Year'] == 2024) &
#     (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
#     (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# pop_2024 = input_pop[input_pop['Year'] == 2024].rename(columns={'Pop': 'Pop_2024'})
# map_2024 = pd.merge(map_2024, pop_2024, on='ISO3_CODE', how='inner')
# map_2024['Stocks_cap_2024'] = map_2024['Stocks'] / map_2024['Pop_2024']
# map_2024 = map_2024[['ISO3_CODE', 'Stocks_cap_2024']]

# map_2060 = stocks_forecast_comb_aggr[
#     (stocks_forecast_comb_aggr['Year'] == 2060) &
#     (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
#     (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# pop_2060 = input_pop[input_pop['Year'] == 2060].rename(columns={'Pop': 'Pop_2060'})
# map_2060 = pd.merge(map_2060, pop_2060, on='ISO3_CODE', how='inner')
# map_2060['Stocks_cap_2060'] = map_2060['Stocks'] / map_2060['Pop_2060']
# map_2060 = map_2060[['ISO3_CODE', 'Stocks_cap_2060']]

# diff_map = pd.merge(map_2024, map_2060, on='ISO3_CODE', how='inner')
# diff_map['Stocks_cap_diff'] = diff_map['Stocks_cap_2060'] - diff_map['Stocks_cap_2024']

# stocks_cap_diff_dnk = diff_map.loc[diff_map['ISO3_CODE'] == 'DNK', 'Stocks_cap_diff'].values[0]
# diff_map = pd.concat([diff_map, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap_diff': [stocks_cap_diff_dnk]})], ignore_index=True)

# world = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
# world = world.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
# world = world.merge(diff_map[['ISO3_CODE', 'Stocks_cap_diff']], on="ISO3_CODE", how="left")

# vmin = world['Stocks_cap_diff'].min()
# vmax = world['Stocks_cap_diff'].quantile(0.95)

# fig, ax = plt.subplots(1, 1, figsize=(12, 8))

# world.plot(
#     column='Stocks_cap_diff', cmap='OrRd', legend=True, ax=ax,
#     edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)

# ax.set_axis_off()

# plt.savefig('output/figures/analysis/map_stocks_ScP1_2060_2024_diff.svg', format='svg', bbox_inches='tight')
# plt.show()

# # Legend seperate

# vmin = world['Stocks_cap_diff'].min()
# vmax = world['Stocks_cap_diff'].quantile(0.95)

# cmap = mpl.cm.OrRd  # match the color map used in the map
# norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)

# fig, ax = plt.subplots(figsize=(0.5, 7))
# fig.subplots_adjust(bottom=0.5)

# cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation='vertical')
# cbar.set_label('Change in stocks (t/cap)', fontsize=16)
# cbar.ax.tick_params(labelsize=15)

# plt.savefig('output/figures/analysis/map_stocks_legend_ScP1_2024_2060_diff.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% World map (Per capita stocks additions) – Reference diff 2060 to 2024

# map_2024 = stocks_forecast_comb_aggr[
#     (stocks_forecast_comb_aggr['Year'] == 2024) &
#     (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
#     (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# pop_2024 = input_pop[input_pop['Year'] == 2024].rename(columns={'Pop': 'Pop_2024'})
# map_2024 = pd.merge(map_2024, pop_2024, on='ISO3_CODE', how='inner')
# map_2024['Stocks_cap_2024'] = map_2024['Stocks'] / map_2024['Pop_2024']
# map_2024 = map_2024[['ISO3_CODE', 'Stocks_cap_2024']]

# map_2060 = stocks_forecast_comb_aggr[
#     (stocks_forecast_comb_aggr['Year'] == 2060) &
#     (stocks_forecast_comb_aggr['Scenario'] == 'ScP1') &
#     (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# pop_2060 = input_pop[input_pop['Year'] == 2060].rename(columns={'Pop': 'Pop_2060'})
# map_2060 = pd.merge(map_2060, pop_2060, on='ISO3_CODE', how='inner')
# map_2060['Stocks_cap_2060'] = map_2060['Stocks'] / map_2060['Pop_2060']
# map_2060 = map_2060[['ISO3_CODE', 'Stocks_cap_2060']]

# diff_map_1 = pd.merge(map_2024, map_2060, on='ISO3_CODE', how='inner')
# diff_map_1['Stocks_cap_diff'] = diff_map_1['Stocks_cap_2060'] - diff_map_1['Stocks_cap_2024']
# stocks_cap_diff_dnk = diff_map_1.loc[diff_map_1['ISO3_CODE'] == 'DNK', 'Stocks_cap_diff'].values[0]
# diff_map_1 = pd.concat([diff_map_1, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap_diff': [stocks_cap_diff_dnk]})], ignore_index=True)

# map_2060_scp2 = stocks_forecast_comb_aggr[
#     (stocks_forecast_comb_aggr['Year'] == 2060) &
#     (stocks_forecast_comb_aggr['Scenario'] == 'ScP2') &
#     (stocks_forecast_comb_aggr['Sensit'] == 'mean')].groupby(['ISO3_CODE'])[['Stocks']].sum().reset_index()

# pop_2060_scp2 = input_pop[input_pop['Year'] == 2060].rename(columns={'Pop': 'Pop_2060'})
# map_2060_scp2 = pd.merge(map_2060_scp2, pop_2060_scp2, on='ISO3_CODE', how='inner')
# map_2060_scp2['Stocks_cap_2060'] = map_2060_scp2['Stocks'] / map_2060_scp2['Pop_2060']
# map_2060_scp2 = map_2060_scp2[['ISO3_CODE', 'Stocks_cap_2060']]

# diff_map_2 = pd.merge(map_2024, map_2060_scp2, on='ISO3_CODE', how='inner')
# diff_map_2['Stocks_cap_diff'] = diff_map_2['Stocks_cap_2060'] - diff_map_2['Stocks_cap_2024']
# stocks_cap_diff_dnk = diff_map_2.loc[diff_map_2['ISO3_CODE'] == 'DNK', 'Stocks_cap_diff'].values[0]
# diff_map_2 = pd.concat([diff_map_2, pd.DataFrame({'ISO3_CODE': ['GRL'], 'Stocks_cap_diff': [stocks_cap_diff_dnk]})], ignore_index=True)

# # Shared scale

# combined_diff = pd.concat([diff_map_1[['ISO3_CODE', 'Stocks_cap_diff']], diff_map_2[['ISO3_CODE', 'Stocks_cap_diff']]])
# vmin = combined_diff['Stocks_cap_diff'].min()
# vmax = combined_diff['Stocks_cap_diff'].quantile(0.95)

# # Plot Reference Scenario Map

# world_1 = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
# world_1 = world_1.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
# world_1 = world_1.merge(diff_map_1[['ISO3_CODE', 'Stocks_cap_diff']], on="ISO3_CODE", how="left")

# fig, ax = plt.subplots(1, 1, figsize=(12, 8))
# world_1.plot(
#     column='Stocks_cap_diff', cmap='OrRd', legend=True, ax=ax,
#     edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)
# ax.set_axis_off()
# plt.savefig('output/figures/analysis/fig_map_stocks_ScP1_2060_2024_diff.svg', format='svg', bbox_inches='tight')
# plt.show()

# # Plot StockConv Scenario Map

# world_2 = gpd.read_file("input/additional/ne_110m_admin_0_countries/ne_110m_admin_0_countries.shp")
# world_2 = world_2.merge(corresp_regions, left_on="ADM0_A3", right_on="ISO3_CODE", how="left")
# world_2 = world_2.merge(diff_map_2[['ISO3_CODE', 'Stocks_cap_diff']], on="ISO3_CODE", how="left")

# fig, ax = plt.subplots(1, 1, figsize=(12, 8))
# world_2.plot(
#     column='Stocks_cap_diff', cmap='OrRd', legend=True, ax=ax,
#     edgecolor='black', linewidth=0.5, vmin=vmin, vmax=vmax)
# ax.set_axis_off()
# plt.savefig('output/figures/analysis/fig_map_stocks_ScP2_2024_2060_diff.svg', format='svg', bbox_inches='tight')
# plt.show()

# # Shared Legend

# cmap = mpl.cm.get_cmap('OrRd')
# norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)

# fig, ax = plt.subplots(figsize=(0.5, 7))
# fig.subplots_adjust(bottom=0.5)
# cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation='vertical')
# cbar.set_label('Change in stocks (t/cap)', fontsize=16)
# cbar.ax.tick_params(labelsize=15)
# plt.savefig('output/figures/analysis/fig_map_stocks_legend_shared_ScP1_ScP2_diff.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Cumulative emissions (material shares)

# data_emissions_mat = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# data_emissions_mat = data_emissions_mat[['Scenario_short', 'Material', '2060']].copy()
# data_emissions_mat = data_emissions_mat.groupby(['Scenario_short', 'Material'])['2060'].sum().reset_index()
# data_emissions_mat = data_emissions_mat.pivot(index='Scenario_short', columns='Material', values='2060').reset_index()
# data_emissions_mat = data_emissions_mat.rename(columns={'Scenario_short': 'Scenario'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Bitumen': 'Asphalt'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Aluminium': 'Aluminum'})
# data_emissions_mat.set_index("Scenario", inplace=True)

# data_emissions_mat[['Aluminum', 'Asphalt', 'Steel', 'Concrete']] = data_emissions_mat[['Aluminum', 'Asphalt', 'Steel', 'Concrete']].div(data_emissions_mat[['Aluminum', 'Asphalt', 'Steel', 'Concrete']].sum(axis=1), axis=0).fillna(0)

# custom_colors = {
#     'Asphalt':  '#454545',
#     'Concrete': '#717171',
#     'Steel':    '#882725',  
#     'Aluminum': '#E36669'}

# ordered_materials = ['Asphalt', 'Concrete', 'Steel', 'Aluminum']

# data_emissions_mat = data_emissions_mat[ordered_materials]

# colors = [custom_colors[mat] for mat in ordered_materials]

# data_emissions_mat = data_emissions_mat.loc[emiss_scn_order]

# fig, ax = plt.subplots(figsize=(4.5, 4.8))

# bars = data_emissions_mat.plot(
#     kind='bar', 
#     stacked=True, 
#     color=colors, 
#     ax=ax, 
#     width=0.9, 
#     edgecolor='black', 
#     zorder=3, 
#     alpha=0.75)

# ax.set_xticks([])  
# ax.set_xlabel("")

# for i, label in enumerate(data_emissions_mat.index):
#     total_height = sum(data_emissions_mat.iloc[i])  
#     ax.text(i, 0.02, label, ha='center', va='bottom', rotation=90, fontsize=13.5, color='white', zorder=5)

# ax.set_ylabel("Share in cum. embodied emissions", fontsize=15)
# ax.set_ylim(0, 1)
# ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
# ax.set_yticklabels(["0%", "20%", "40%", "60%", "80%", "100%"], fontsize=14.5)  
# ax.set_title("b) Emissions composition", fontsize=18.5, pad=20)
# ax.grid(axis='y', linestyle='--', alpha=1, zorder=0)  
# ax.set_xlim(-0.5, len(data_emissions_mat) - 0.5)

# legend = ax.legend(
#     loc='upper center', 
#     bbox_to_anchor=(0.5, 0.01), 
#     ncol=4, 
#     frameon=False, 
#     fontsize=13, 
#     labelspacing=0,
#     columnspacing=0.3,
#     handletextpad=0.2,
#     handlelength=1)

# legend.set_title(None)

# plt.savefig('output/figures/analysis/cum_emiss_mat_share.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Cumulative emissions (material shares, absolute)

# data_emissions_mat = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# data_emissions_mat = data_emissions_mat[['Scenario_short', 'Material', '2060']].copy()
# data_emissions_mat = data_emissions_mat.groupby(['Scenario_short', 'Material'])['2060'].sum().reset_index()
# data_emissions_mat = data_emissions_mat.pivot(index='Scenario_short', columns='Material', values='2060').reset_index()
# data_emissions_mat = data_emissions_mat.rename(columns={'Scenario_short': 'Scenario'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Bitumen': 'Asphalt'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Aluminium': 'Aluminum'})
# data_emissions_mat.set_index("Scenario", inplace=True)

# custom_colors = {
#     'Asphalt':  '#454545',
#     'Concrete': '#717171',
#     'Steel':    '#882725',  
#     'Aluminum': '#E36669'}

# ordered_materials = ['Asphalt', 'Concrete', 'Steel', 'Aluminum']

# data_emissions_mat = data_emissions_mat[ordered_materials]

# colors = [custom_colors[mat] for mat in ordered_materials]

# data_emissions_mat = data_emissions_mat.loc[emiss_scn_order]

# fig, ax = plt.subplots(figsize=(8, 10))

# scaled_data = data_emissions_mat / 1000

# bars = scaled_data.plot(
#     kind='bar', 
#     stacked=True, 
#     color=colors, 
#     ax=ax, 
#     width=0.8, 
#     edgecolor='black', 
#     zorder=3, 
#     alpha=0.75)

# tick_positions = np.arange(len(scaled_data))
# ax.set_xticks(tick_positions)
# ax.set_xticklabels(scaled_data.index, rotation=90, fontsize=16.5, color='black', fontname='Arial Narrow')
# ax.set_xlabel("")

# ax.set_ylabel("Cumulative embodied emissions (GtCO$_2$)", fontsize=16)  
# ax.set_title("b) Material sources of embodied emissions", fontsize=18.5, pad=18)
# ax.grid(axis='y', linestyle='--', alpha=1, zorder=0)  
# ax.set_xlim(-0.5, len(scaled_data) - 0.5)


# ax.axhline(y=((250-37.3-37.6)*0.1), color='black', linewidth=1.8, zorder=0) # Correct budget for 2023/24 emissions

# ax.bar(
#     range(len(scaled_data)), 
#     height=((250-37.3-37.6)*0.1), # Correct budget for 2023/24 emissions
#     width=0.8, 
#     edgecolor='black', 
#     facecolor='#FFFFFF',  
#     linewidth=1.1, 
#     zorder=2)

# ax.tick_params(axis='y', labelsize=16.5)

# handles, labels = ax.get_legend_handles_labels()
# legend = ax.legend(
#     handles[::-1], labels[::-1], 
#     loc='upper right',  
#     # bbox_to_anchor=(0.55, 0.95),  
#     bbox_to_anchor=(1, 1.01),  
#     ncol=1,  
#     frameon=False, 
#     fontsize=15.5, 
#     labelspacing=0,
#     columnspacing=0.3,
#     handletextpad=0.2,
#     handlelength=1)

# legend.set_title(None)

# plt.savefig('output/figures/analysis/cum_emiss_mat_share_absolute.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_3b = scaled_data.copy()
# SI_data_fig_3b = SI_data_fig_3b.reset_index()
# SI_data_fig_3b['Total'] = SI_data_fig_3b['Asphalt'] + SI_data_fig_3b['Concrete'] + SI_data_fig_3b['Aluminum'] + SI_data_fig_3b['Steel']

# #%%%%% Cumulative emissions (material shares, absolute) - update

# data_emissions_mat = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# data_emissions_mat = data_emissions_mat[['Scenario_short', 'Material', '2060']].copy()
# data_emissions_mat = data_emissions_mat.groupby(['Scenario_short', 'Material'])['2060'].sum().reset_index()
# data_emissions_mat = data_emissions_mat.pivot(index='Scenario_short', columns='Material', values='2060').reset_index()
# data_emissions_mat = data_emissions_mat.rename(columns={'Scenario_short': 'Scenario'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Bitumen': 'Asphalt'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Aluminium': 'Aluminum'})
# data_emissions_mat.set_index("Scenario", inplace=True)

# custom_colors = {
#     'Asphalt':  '#454545',
#     'Concrete': '#717171',
#     'Steel':    '#882725',  
#     'Aluminum': '#E36669'}

# ordered_materials = ['Asphalt', 'Concrete', 'Steel', 'Aluminum']
# colors = [custom_colors[mat] for mat in ordered_materials]

# demand_side_scenarios = ['Reference', 'StockConv', 'ShiftToRail', 'MobReduct', 'CarSharing', 'FleetElect', 'DemandAll']
# supply_side_scenarios = ['FuelSwitch', 'IncrRecycl', 'Substitute']
# climate_policy_scenarios = ['Supply_Reference', 'Supply_StockConv', 'Supply_ShiftToRail', 'Supply_MobReduct', 'Supply_CarSharing', 'Supply_FleetElect', 'Supply_DemandAll']

# fig, axes = plt.subplots(1, 3, figsize=(13, 10), 
#                           gridspec_kw={'width_ratios': [len(demand_side_scenarios), 
#                                                         len(supply_side_scenarios), 
#                                                         len(climate_policy_scenarios)],
#                                       'wspace': 0.12})  

# all_data = []
# for scenario_list in [demand_side_scenarios, supply_side_scenarios, climate_policy_scenarios]:
#     data_facet = data_emissions_mat.loc[[s for s in scenario_list if s in data_emissions_mat.index]]
#     scaled_data = data_facet[ordered_materials] / 1000
#     if len(scaled_data) > 0:
#         all_data.extend(scaled_data.sum(axis=1).values)

# global_ylim = (0, 38)

# titles = ['Demand-side', 'Supply-side', 'Demand- and supply-side\n(2°C climate policy)']

# for idx, (scenario_list, title, ax) in enumerate(zip(
#     [demand_side_scenarios, supply_side_scenarios, climate_policy_scenarios], titles, axes)):
    
#     data_facet = data_emissions_mat.loc[[s for s in scenario_list if s in data_emissions_mat.index]]
#     data_facet = data_facet[ordered_materials]
    
#     scaled_data = data_facet / 1000
    
#     n_bars = len(scaled_data)
#     if n_bars > 0:
#         bar_width = 0.6
#     else:
#         bar_width = 0.6
    
#     bars = scaled_data.plot(
#         kind='bar', 
#         stacked=True, 
#         color=colors, 
#         ax=ax, 
#         width=bar_width, 
#         edgecolor='black', 
#         zorder=3, 
#         alpha=0.75,
#         legend=False)

#     tick_positions = np.arange(n_bars)
#     ax.set_xticks(tick_positions)
#     ax.set_xticklabels(scaled_data.index, rotation=90, fontsize=16, color='black', fontname='Arial Narrow')  
#     ax.set_xlabel("")
    
#     if idx == 0:
#         ax.set_ylabel("Cumulative embodied emissions (GtCO$_2$)", fontsize=18)  
#         ax.tick_params(axis='y', labelsize=16)  
#     else:
#         ax.set_ylabel("")
#         ax.tick_params(axis='y', labelleft=False, left=False)
    
#     ax.set_ylim(global_ylim)
#     ax.set_title(title, fontsize=20, pad=18)  
#     ax.grid(axis='y', linestyle='--', alpha=1, zorder=0)
#     ax.set_xlim(-0.5, n_bars - 0.5)
#     ax.axhline(y=((250-37.3-37.6)*0.1), color='black', linewidth=1.8, zorder=0, linestyle='--')

# handles, labels = axes[0].get_legend_handles_labels()
# legend = fig.legend(
#     handles[::-1], labels[::-1], 
#     loc='lower center',
#     bbox_to_anchor=(0.35, -0.05),
#     ncol=4,
#     frameon=False, 
#     fontsize=16,  
#     labelspacing=0.5,
#     columnspacing=0.8,
#     handletextpad=0.4,
#     handlelength=1)
# legend.set_title(None)

# plt.tight_layout()
# plt.subplots_adjust(bottom=0.15)

# plt.savefig('output/figures/analysis/cum_emiss_mat_share_absolute_faceted.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_3b = scaled_data.copy()
# SI_data_fig_3b = SI_data_fig_3b.reset_index()
# SI_data_fig_3b['Total'] = SI_data_fig_3b['Asphalt'] + SI_data_fig_3b['Concrete'] + SI_data_fig_3b['Aluminum'] + SI_data_fig_3b['Steel']

# #%%%%% Cumulative emissions

# data_emissions = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# data_emissions = data_emissions[['Scenario_short'] + [str(y) for y in range(2025, 2061)]].copy()
# data_emissions = data_emissions.groupby('Scenario_short').sum(numeric_only=True).reset_index()
# data_emissions = data_emissions.rename(columns={'Scenario_short': 'Scenario'})
# data_emissions.iloc[:, 1:] = data_emissions.iloc[:, 1:] / 1000  

# data_emissions = data_emissions[~data_emissions['Scenario'].str.contains('CarSharing|FleetElect', case=False, na=False)]

# emiss_scn_order_alt = emiss_scn_order.copy()
# emiss_scn_order_alt = [s for s in emiss_scn_order if 'CarSharing' not in s and 'FleetElect' not in s]

# plt.figure(figsize=(6.5, 6.5))

# for scenario in emiss_scn_order_alt:
#     subset = data_emissions[data_emissions["Scenario"] == scenario]
#     line_width = 3.5 if scenario in ['Reference'] else 2.5
    
#     if scenario.startswith('Supply_'):
#         linestyle = ':'
#     else:
#         linestyle = '-' 
    
#     plt.plot(subset.columns[1:], subset.iloc[0, 1:], 
#               label=scenario, 
#               color=col_scen.get(scenario, "black"), 
#               linestyle=linestyle,
#               linewidth=line_width)

# plt.axhline(y=((250-37.3-37.6)*0.1), color='black', linestyle='-', linewidth=1.2)
# plt.text(x=subset.columns[-21], y=25.6, s='', color='black', fontsize=7)
# plt.text(x=subset.columns[-21], y=23.7, s='', color='black', fontsize=7)

# plt.ylabel("Cumulative embodied emissions (GtCO$_2$)")
# plt.title("a) Cumulative embodied emissions (2025-2060)", pad=10)
# plt.grid(True)
# plt.xticks(ticks=['2025', '2030', '2035', '2040', '2045', '2050', '2055', '2060'], labels=['2025', '2030', '2035', '2040', '2045', '2050', '2055', '2060'])

# handles, labels = plt.gca().get_legend_handles_labels()
# try:
#     split_index = labels.index('Substitute') + 1
# except ValueError:
#     split_index = len(labels)

# handles1 = handles[:split_index]
# labels1 = labels[:split_index]
# handles2 = handles[split_index:]
# labels2 = labels[split_index:]

# leg1 = plt.legend(handles1, labels1,
#                   fontsize=10.7, labelspacing=0.1,
#                   handlelength=1.1, ncol=1,
#                   columnspacing=0.5, loc='upper left',
#                   bbox_to_anchor=(0.01, 1), frameon=True)

# leg2 = plt.legend(handles2, labels2,
#                   fontsize=10.7, labelspacing=0.1,
#                   handlelength=1.1, ncol=1,
#                   columnspacing=0.5, loc='upper left',
#                   bbox_to_anchor=(0.25, 1), frameon=True)

# leg1.get_frame().set_edgecolor('none')
# leg2.get_frame().set_edgecolor('none')

# plt.gca().add_artist(leg1)

# plt.savefig('output/figures/analysis/cum_emissions.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_3a = data_emissions.copy()

# #%%%%% Heatmap of change per scenario (relative to 2024)

# filtered_df = stocks_forecast_comb_ssp[(stocks_forecast_comb_ssp['Sensit'] == 'mean') & (stocks_forecast_comb_ssp['Year'].isin([2024, 2060]))]

# filtered_df = filtered_df[['ISO3_CODE', 'Type', 'Material', 'Year', 'Scenario', 'Stocks']]

# grouped_df = filtered_df.groupby(['ISO3_CODE', 'Type', 'Material', 'Year', 'Scenario'], as_index=False)['Stocks'].sum()

# df_material = grouped_df.groupby(['Scenario', 'Year', 'Material'], as_index=False)['Stocks'].sum().pivot(index=["Scenario", "Material"], columns="Year", values="Stocks")
# df_material['Percentage_change'] = ((df_material[2060] - df_material[2024]) / df_material[2024]) * 100

# df_type = grouped_df.copy()
# corresp_types_filt = corresp_types[['Type_new', 'Type_pub']].copy()
# corresp_types_filt.rename(columns={'Type_new': 'Type'}, inplace=True)
# df_type = pd.merge(df_type, corresp_types_filt[['Type', 'Type_pub']], on='Type', how='left')
# df_type = df_type.groupby(['Scenario', 'Year', 'Type_pub'], as_index=False)['Stocks'].sum().pivot(index=["Scenario", "Type_pub"], columns="Year", values="Stocks")
# df_type['Percentage_change'] = ((df_type[2060] - df_type[2024]) / df_type[2024]) * 100

# df_region = grouped_df.groupby(['Scenario', 'Year', 'ISO3_CODE'], as_index=False)['Stocks'].sum().pivot(index=["Scenario", "ISO3_CODE"], columns="Year", values="Stocks")
# df_region['Percentage_change'] = ((df_region[2060] - df_region[2024]) / df_region[2024]) * 100

# df_comb = pd.concat([df_material, df_type, df_region]).reset_index()

# df_comb['level_1'] = df_comb['level_1'].str.replace('R12_', '', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('Fueling infrastructure', 'Fueling/charging', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('Road bridges and tunnels', 'Roads B&T', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('High-class roads', 'Roads (HC)', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('Low-class roads', 'Roads (LC)', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('aggregates', 'Aggregates', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('asphalt', 'Asphalt', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('concrete', 'Concrete', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('glass', 'Glass', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('iron_steel', 'Iron/steel', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('aluminum', 'Aluminum', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('copper', 'Copper', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('other_metals', 'Other metals', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('timber', 'Timber', regex=False)
# df_comb['level_1'] = df_comb['level_1'].str.replace('plastic', 'Plastic', regex=False)
# df_comb['Scenario'] = df_comb['Scenario'].map(scenario_labels)
# df_pivoted = df_comb.pivot(index='level_1', columns='Scenario', values='Percentage_change')

# custom_row_order = ['EEU', 
#                     'WEU', 
#                     'NAM', 
#                     'PAO', 
#                     'FSU', 
#                     'CHN', 
#                     'LAM', 
#                     'PAS', 
#                     'MEA', 
#                     'SAS', 
#                     'RCPA', 
#                     'AFR', 
#                     'Roads (HC)', 
#                     'Roads (LC)', 
#                     'Roads B&T', 
#                     'Rail', 
#                     'Parking', 
#                     'Fueling/charging', 
#                     'Runways', 
#                     'Aggregates', 
#                     'Asphalt', 
#                     'Concrete', 
#                     'Glass', 
#                     'Iron/steel', 
#                     'Aluminum', 
#                     'Copper', 
#                     'Other metals', 
#                     'Timber', 
#                     'Plastic']

# df_pivoted = df_pivoted.reindex(custom_row_order)

# custom_column_order = ["Reference", "StockConv", "ShiftToRail", "MobReduct", "CarSharing", "FleetElect", "DemandAll"]  
# df_pivoted = df_pivoted[custom_column_order]

# colors = ["#88CCEE", "#DDCC77", "#CC6677"]
# custom_cb_cmap = LinearSegmentedColormap.from_list("custom_cb", colors, N=256)

# df_clipped = df_pivoted.copy()
# df_clipped[df_clipped > 500] = 500

# plt.figure(figsize=(10, 7))

# ax = sns.heatmap(df_clipped, annot=False, cmap=custom_cb_cmap, vmin=0, vmax=500)

# for i in range(df_pivoted.shape[0]):
#     for j in range(df_pivoted.shape[1]):
#         plt.text(j + 0.5, i + 0.5, f"{df_pivoted.iloc[i, j]:.0f}",  
#                   ha="center", va="center", color="black", fontsize=9)

# rect = plt.Rectangle((0, 0), 1, df_pivoted.shape[0], fill=False, edgecolor='black', linewidth=1)
# ax.add_patch(rect)

# ax.hlines([12, 19], *ax.get_xlim(), color='black', linewidth=1)

# ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=10)

# plt.title('c) Percentage change in stocks', fontsize=12)
# plt.xlabel('')
# plt.ylabel('')

# cbar = ax.collections[0].colorbar
# cbar.set_ticks([0, 100, 200, 300, 400, 500])  
# cbar.set_ticklabels([f"0%", f"100%", f"200%", f"300%", f"400%", "≥500%"])  

# plt.savefig('output/figures/analysis/heatmap_change.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_2c = df_comb.copy()
# SI_data_fig_2c = SI_data_fig_2c.rename(columns={'Percentage_change': 'Change'})

# materials = ['Aggregates', 'Aluminum', 'Asphalt', 'Concrete', 'Copper', 'Glass', 'Iron/steel', 'Other metals', 'Plastic', 'Timber']
# infrastructure_classes = ['Fueling/charging', 'Roads (HC)', 'Roads (LC)', 'Parking', 'Rail', 'Roads B&T', 'Runways']

# def categorize_level_1(val):
    
#     if val in materials:
#         return 'Material'
#     elif val in infrastructure_classes:
#         return 'Infrastructure class'
#     else:
#         return 'SSP region'

# SI_data_fig_2c.insert(loc=1, column='Category_lv1', value=SI_data_fig_2c['level_1'].apply(categorize_level_1))
# SI_data_fig_2c = SI_data_fig_2c.rename(columns={'level_1': 'Category_lv2'})
# SI_data_fig_2c = SI_data_fig_2c.rename(columns={2024: 'Stocks_2024', 2060: 'Stocks_2060'})

# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Aggregates', 'aggregates', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Asphalt', 'asphalt', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Concrete', 'concrete', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Glass', 'glass', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Iron/steel', 'iron_steel', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Aluminum', 'aluminum', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Copper', 'copper', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Other metals', 'other_metals', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Timber', 'timber', regex=False)
# SI_data_fig_2c['Category_lv2'] = SI_data_fig_2c['Category_lv2'].str.replace('Plastic', 'plastic', regex=False)

# #%%%%% Bitumen consumption 

# # Filter bitumen per country

# flows_bitumen_filt = stocks_forecast_ScP1.copy()
# flows_bitumen_filt = flows_bitumen_filt[(flows_bitumen_filt['Year'] == 2024) & (flows_bitumen_filt['Material'].str.lower() == 'asphalt')]
# flows_bitumen_filt = flows_bitumen_filt[(flows_bitumen_filt['ISO3_CODE'] == "CHN")]
# flows_bitumen_filt = flows_bitumen_filt.groupby(['Material', 'Sensit', 'Year'])[['Flows_total']].sum().reset_index() 
# flows_bitumen_filt['Flows_total'] = flows_bitumen_filt['Flows_total'] * 0.05 / 1000000 # Asphalt to bitumen, t to Mt
# flows_bitumen_filt['Material'] = 'bitumen'
# flows_bitumen_filt

# flows_bitumen = stocks_forecast_ScP1.copy()
# flows_bitumen = flows_bitumen[(flows_bitumen['Year'] == 2024) & (flows_bitumen['Material'].str.lower() == 'asphalt')]
# flows_bitumen = flows_bitumen.groupby(['ISO3_CODE', 'region_code', 'Material', 'Sensit', 'Year'])[['Flows_total']].sum().reset_index() 
# flows_bitumen['Flows_total'] = flows_bitumen['Flows_total'] * 0.05 / 1000000 # Asphalt to bitumen, t to Mt
# flows_bitumen['Material'] = 'bitumen'
# flows_bitumen =  pd.merge(flows_bitumen, corresp_regions[['ISO3_CODE', 'SSP_R12']], on=['ISO3_CODE'], how='inner')
# flows_bitumen = flows_bitumen.pivot_table(index=['ISO3_CODE', 'region_code', 'SSP_R12', 'Material', 'Year'], columns='Sensit', values='Flows_total', aggfunc='first').reset_index()
# flows_bitumen

# flows_bitumen_merged =  pd.merge(flows_bitumen, undata_bitumen[['ISO3_CODE', 'UN_Data']], on=['ISO3_CODE'], how='inner') # Set to 'left' to see which countries are not included in UN data
# flows_bitumen_merged['UN_Data'] = flows_bitumen_merged['UN_Data'] / 1000 # kt to Mt (UN data: 2022 data)
# flows_bitumen_merged['Perc_diff'] = flows_bitumen_merged['mean'] / flows_bitumen_merged['UN_Data']
# flows_bitumen_merged

# factors = {
#     'HI':   0.50,   
#     'UMI':  0.75,
#     'LMI':  0.90,
#     'LI':   1.00}

# for region, factor in factors.items():
#     mask = flows_bitumen_merged['region_code'] == region
#     flows_bitumen_merged.loc[mask, ['mean', 'low', 'high']] = flows_bitumen_merged.loc[mask, ['mean', 'low', 'high']] * factor
    

# df = flows_bitumen_merged.copy()
# df = df[(df['UN_Data'] > 0) & (df['mean'] > 0)]

# plt.figure(figsize=(8, 6))

# sns.scatterplot(data=df, x='UN_Data', y='mean', hue='SSP_R12', palette='tab10')

# plt.xscale('log')
# plt.yscale('log')

# min_val = min(df['UN_Data'].min(), df['mean'].min()) * 0.9
# max_val = max(df['UN_Data'].max(), df['mean'].max()) * 1.1
# x_vals = np.linspace(min_val, max_val, 100)

# plt.plot(x_vals, x_vals, ls="--", color="red", label="Equality line")
# plt.plot(x_vals, x_vals * 1.5, ls=":", color="gray", label="+50% diff")
# plt.plot(x_vals, x_vals * 0.5, ls=":", color="gray", label="-50% diff")

# plt.xlabel('UNSD bitumen consumption in 2022 (log10)')
# plt.ylabel('This study (mean bitumen flows in 2024) (log10)')
# plt.title('Comparison of modelled and reported bitumen consumption')
# plt.legend(title='SSP_R12')
# plt.grid(True, which="both", ls="--", lw=0.5)

# plt.tight_layout()
# plt.savefig('output/figures/analysis/bitumen_consumption.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Relationship stocks and services

# num_materials = stocks_base_vkm_mess['Material'].nunique()
# stocks_ref = stocks_base_vkm_mess[['region', 'Type', 'Year', 'Area', 'Stocks']].copy()
# stocks_ref = stocks_ref.groupby(['region', 'Type', 'Year'], as_index=False).agg({'Area': 'sum', 'Stocks': 'sum'})
# stocks_ref['Area'] = stocks_ref['Area'] / num_materials

# stocks_ref = stocks_ref.merge(corresp_types[['Type_new', 'Type_main']], left_on='Type', right_on='Type_new', how='left')
# stocks_ref.drop(columns='Type_new', inplace=True)
# stocks_ref['Type_main'] = stocks_ref['Type_main'].replace({'Fueling': 'Roads', 'Parking': 'Roads', 'Runways': 'Air'})
# stocks_ref = stocks_ref.groupby(['region', 'Type_main', 'Year'], as_index=False).agg({'Area': 'sum', 'Stocks': 'sum'})

# conditions = [
#     input_vkm_mess['variable'].isin([
#         "Energy Service|Transportation|F Rail",
#         "Energy Service|Transportation|Transport Vehicle Rail"]),
    
#     input_vkm_mess['variable'].isin([
#         "Energy Service|Transportation|LDV",
#         "Energy Service|Transportation|Transport Vehicle 2W",
#         "Energy Service|Transportation|Transport Vehicle Bus",
#         "Energy Service|Transportation|Truck"]),
    
#     input_vkm_mess['variable'] == "Energy Service|Transportation|Transport Vehicle Air"]

# input_vkm_mess_grouped = input_vkm_mess.copy()
# input_vkm_mess_grouped['Type_main'] = np.select(conditions, ['Rail', 'Roads', 'Air'], default=np.nan)
# input_vkm_mess_grouped = input_vkm_mess_grouped.groupby(['region', 'Type_main', 'Year'], as_index=False)['Vkm'].sum()
# input_vkm_mess_grouped = input_vkm_mess_grouped[input_vkm_mess_grouped['Type_main'] != 'nan']

# stocks_ref_vkm = pd.merge(stocks_ref, input_vkm_mess_grouped, on=['region', 'Type_main', 'Year'], how='inner')
# stocks_ref_vkm['Intensity_Stocks'] = stocks_ref_vkm['Stocks'] / stocks_ref_vkm['Vkm']
# stocks_ref_vkm['Intensity_Area'] = stocks_ref_vkm['Area'] / stocks_ref_vkm['Vkm']

# stocks_ref_vkm_gobal = stocks_ref_vkm[stocks_ref_vkm['Year'].isin([2024, 2060])]
# stocks_ref_vkm_gobal = stocks_ref_vkm_gobal.groupby(['Type_main', 'Year'], as_index=False)[['Area', 'Stocks', 'Vkm']].sum()

# stocks_ref_vkm_gobal_sum = stocks_ref_vkm_gobal.groupby(['Year'], as_index=False)[['Area', 'Stocks', 'Vkm']].sum() # Units: m2 (area), metric tons (stocks), billion vehicle-km/yr (vkm)

# #%%%%% Table of stocks in 2024

# filtered_df = stocks_forecast_comb_ssp[(stocks_forecast_comb_ssp['Sensit'] == 'mean') & (stocks_forecast_comb_ssp['Scenario'] == 'ScP1') & (stocks_forecast_comb_ssp['Year'].isin([2024]))]
# filtered_df = filtered_df[['ISO3_CODE', 'Type', 'Material', 'Scenario', 'Stocks']]

# grouped_df = filtered_df.groupby(['Type', 'Material'], as_index=False)['Stocks'].sum()


# df_type = grouped_df.copy()
# corresp_types_filt = corresp_types[['Type_new', 'Type_pub']].copy()
# corresp_types_filt.rename(columns={'Type_new': 'Type'}, inplace=True)
# corresp_types_filt = corresp_types_filt.drop_duplicates(subset='Type')
# df_type = pd.merge(df_type, corresp_types_filt[['Type', 'Type_pub']], on='Type', how='left')
# df_type['Stocks'] = (df_type['Stocks'] / 1000000)
# df_type = df_type.groupby(['Material', 'Type_pub'], as_index=False)['Stocks'].sum().pivot(index=["Type_pub"], columns="Material", values="Stocks")

# df_t = df_type.T

# # define groups
# main_cols = [
#     "High-class roads",
#     "Low-class roads",
#     "Road bridges and tunnels",
#     "Rail"
# ]

# other_cols = [
#     "Fueling infrastructure",
#     "Parking",
#     "Runways"
# ]

# # create "Other" column
# df_t["Other"] = df_t[other_cols].sum(axis=1)

# # keep only desired columns in order
# df_t = df_t[main_cols + ["Other"]]


# df_t["Total"] = df_t.sum(axis=1)

# material_order = [
#     "aggregates",
#     "asphalt",
#     "concrete",
#     "glass",
#     "iron_steel",
#     "aluminum",
#     "copper",
#     "other_metals",
#     "timber",
#     "plastic"
# ]

# df_t = df_t.loc[material_order]

# df_t.loc["Total"] = df_t.sum(axis=0)



# #%%%%% Vkm projections

# df_sum = input_vkm_mess.groupby(['variable', 'Year', 'region'], as_index=False)['Vkm'].sum()
# df_sum = df_sum[(df_sum['Year'] >= 2024) & (df_sum['Year'] <= 2060)]
# df_sum['region'] = df_sum['region'].str.replace(r'^R12_', '', regex=True)
# df_sum = df_sum[~df_sum['variable'].str.contains(r'^Energy Service\|Transportation$', regex=True)]
# df_sum['variable'] = df_sum['variable'].str.replace(r'^Energy Service\|Transportation\|', '', regex=True)
# df_sum['variable'] = df_sum['variable'].replace({
#     'Transport Vehicle 2W': 'LDV and 2W',
#     'LDV': 'LDV and 2W',
#     'F Rail': 'Railway (freight)',
#     'Transport Vehicle Air': 'Air (freight and passenger)',
#     'Transport Vehicle Bus': 'Bus',
#     'Transport Vehicle Rail': 'Railway (passenger)',
#     'Truck': 'Road (freight)'})

# df_sum = df_sum.groupby(['variable', 'Year', 'region'], as_index=False)['Vkm'].sum()
# df_sum['Vkm_indexed'] = df_sum.groupby(['variable', 'region'])['Vkm'].transform(
#     lambda x: x / x.loc[x[df_sum.loc[x.index, 'Year'] == 2024].index[0]])

# legend_order = [
#     'LDV and 2W',
#     'Bus',
#     'Road (freight)',
#     'Railway (passenger)',
#     'Railway (freight)',
#     'Air (freight and passenger)']

# colors = ["#CE3537", "#D7944F", "#D7D54F", "#4E79A7", "#5FBB61", "#CCB1F1"]

# fig = plt.figure(figsize=(17, 12))
# gs = fig.add_gridspec(4, 4, width_ratios=[3.5, 1, 1, 1])

# ax_main = fig.add_subplot(gs[:, 0])
# df_global = df_sum.groupby(['variable', 'Year'], as_index=False)['Vkm'].sum()
# df_global['Vkm_indexed'] = df_global.groupby('variable')['Vkm'].transform(
#     lambda x: x / x.loc[x[df_global.loc[x.index, 'Year'] == 2024].index[0]])

# for c, var in zip(colors, legend_order):
#     if var in df_global['variable'].unique():
#         g = df_global[df_global['variable'] == var]
#         ax_main.plot(g['Year'], g['Vkm_indexed'], label=var, color=c, linewidth=4.5)

# ax_main.set_title('Global', fontsize=18)  
# ax_main.set_ylabel('VKM (Indexed to 2024 = 1)', fontsize=16)
# ax_main.tick_params(axis='both', labelsize=16)
# ax_main.grid(True)
# ax_main.legend(fontsize=16)

# regions = sorted(df_sum['region'].unique())
# y_ticks_fixed = [1, 5, 10, 15]

# for i, r in enumerate(regions):
#     row, col = divmod(i, 3)
#     ax = fig.add_subplot(gs[row, col + 1])
#     df_r = df_sum[df_sum['region'] == r]
#     for c, var in zip(colors, legend_order):
#         if var in df_r['variable'].unique():
#             g = df_r[df_r['variable'] == var]
#             ax.plot(g['Year'], g['Vkm_indexed'], color=c, linewidth=4.5)
#     ax.set_title(r, fontsize=18)
#     ax.set_ylim(y_ticks_fixed[0], y_ticks_fixed[-1])
#     ax.set_yticks(y_ticks_fixed)
#     ax.tick_params(axis='both', labelsize=16)
#     ax.grid(True)
#     ax.set_xticks([2024, 2040, 2060])
#     if row < 3:
#         ax.set_xticklabels([])

# fig.suptitle('MESSAGEix-Transport vehicle-km projections 2024 to 2060', fontsize=20, y=1.02, ha='center')

# plt.tight_layout()
# plt.savefig('output/figures/analysis/vkm_projection_multiplot.svg', format='svg', bbox_inches='tight')
# plt.show()

       
# #%%%% Europe

# eu27_codes = ['AUT', 'BEL', 'BGR', 'HRV', 'CYP', 'CZE', 'DNK', 'EST', 'FIN', 'FRA', 'DEU', 'GRC', 'HUN', 'IRL', 'ITA', 'LVA', 'LTU', 'LUX', 'MLT', 'NLD', 'POL', 'PRT', 'ROU', 'SVK', 'SVN', 'ESP', 'SWE']
# stocks_forecast_comb_aggr_eu27 = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['ISO3_CODE'].isin(eu27_codes)]

# #%%%%% Total stocks

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr_eu27.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Stocks'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Stocks').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# all_scenarios = scenarios_to_plot + ['ScP5', 'ScP6']
# merged_df = df_dict['mean'].copy()
# for scenario in all_scenarios:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# scp1_2024 = merged_df[merged_df['Year'] == 2024]['ScP1'].values[0] / 1e9
# scp1_2060 = merged_df[merged_df['Year'] == 2060]['ScP1'].values[0] / 1e9
# scp3_2060 = merged_df[merged_df['Year'] == 2060]['ScP3'].values[0] / 1e9
# scp4_2060 = merged_df[merged_df['Year'] == 2060]['ScP4'].values[0] / 1e9

# pct_change_ref_2024_to_2060 = ((scp1_2060 - scp1_2024) / scp1_2024) * 100
# pct_change_ref_to_shifttorail = ((scp3_2060 - scp1_2060) / scp1_2060) * 100
# pct_change_ref_to_mobreduct = ((scp4_2060 - scp1_2060) / scp1_2060) * 100

# print(f"Reference scenario (ScP1): {scp1_2024:.2f} Gt in 2024 to {scp1_2060:.2f} Gt in 2060")
# print(f"Percentage change from 2024 to 2060 (Reference): {pct_change_ref_2024_to_2060:.1f}%")
# print(f"\n2060 values:")
# print(f"Reference (ScP1): {scp1_2060:.2f} Gt")
# print(f"ShiftToRail (ScP3): {scp3_2060:.2f} Gt")
# print(f"MobReduct (ScP4): {scp4_2060:.2f} Gt")
# print(f"\nPercentage change from Reference to ShiftToRail: {pct_change_ref_to_shifttorail:.1f}%")
# print(f"Percentage change from Reference to MobReduct: {pct_change_ref_to_mobreduct:.1f}%")

# with open('output/figures/analysis/percentage_changes.txt', 'w') as f:
#     f.write(f"Reference scenario (ScP1): {scp1_2024:.2f} Gt in 2024 to {scp1_2060:.2f} Gt in 2060\n")
#     f.write(f"Percentage change from 2024 to 2060 (Reference): {pct_change_ref_2024_to_2060:.1f}%\n\n")
#     f.write(f"2060 values:\n")
#     f.write(f"Reference (ScP1): {scp1_2060:.2f} Gt\n")
#     f.write(f"ShiftToRail (ScP3): {scp3_2060:.2f} Gt\n")
#     f.write(f"MobReduct (ScP4): {scp4_2060:.2f} Gt\n\n")
#     f.write(f"Percentage change from Reference to ShiftToRail: {pct_change_ref_to_shifttorail:.1f}%\n")
#     f.write(f"Percentage change from Reference to MobReduct: {pct_change_ref_to_mobreduct:.1f}%\n")

# plt.figure(figsize=(8, 10.65))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario], linewidth=2.5)
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15)

# font_size_small = 17.5

# plt.ylabel('Material stocks (Gt)', fontsize=font_size_small)
# plt.title('Mobility infrastructure stocks in the EU27', fontsize=font_size_small + 2, y=1.03)
# plt.xticks([2024, 2030, 2040, 2050, 2060], fontsize=font_size_small)
# plt.yticks(fontsize=font_size_small)
# plt.legend(loc='upper left', fontsize=font_size_small)
# plt.grid(True)
# plt.ylim(30, 100)

# plt.savefig('output/figures/analysis/fig_stocks_sc_EU.svg', format='svg', bbox_inches='tight')
# plt.show()

# plt.figure(figsize=(8, 10.65))

# colors = ['darkgoldenrod', 'lightblue']
# for idx, scenario in enumerate(['ScP5', 'ScP6']):
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario], linewidth=2.5, color=colors[idx])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.15, color=colors[idx])

# plt.ylabel('Material stocks (Gt)', fontsize=font_size_small)
# plt.title('Mobility infrastructure stocks in the EU27', fontsize=font_size_small + 2, y=1.03)
# plt.xticks([2024, 2030, 2040, 2050, 2060], fontsize=font_size_small)
# plt.yticks(fontsize=font_size_small)
# plt.legend(loc='upper left', fontsize=font_size_small)
# plt.grid(True)
# plt.ylim(30, 100)

# plt.savefig('output/figures/analysis/fig_stocks_sc_EU_zoom.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% Cumulative emissions (material shares, absolute) - Europe

# data_emissions_mat = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# data_emissions_mat = data_emissions_mat[data_emissions_mat['Region'].isin(['R12_WEU', 'R12_EEU'])]
# data_emissions_mat = data_emissions_mat[['Scenario_short', 'Material', '2060']].copy()
# data_emissions_mat = data_emissions_mat.groupby(['Scenario_short', 'Material'])['2060'].sum().reset_index()
# data_emissions_mat = data_emissions_mat.pivot(index='Scenario_short', columns='Material', values='2060').reset_index()
# data_emissions_mat = data_emissions_mat.rename(columns={'Scenario_short': 'Scenario'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Bitumen': 'Asphalt'})
# data_emissions_mat = data_emissions_mat.rename(columns={'Aluminium': 'Aluminum'})
# data_emissions_mat.set_index("Scenario", inplace=True)

# custom_colors = {
#     'Asphalt':  '#454545',
#     'Concrete': '#717171',
#     'Steel':    '#882725',  
#     'Aluminum': '#E36669'}

# ordered_materials = ['Asphalt', 'Concrete', 'Steel', 'Aluminum']
# colors = [custom_colors[mat] for mat in ordered_materials]

# demand_side_scenarios = ['Reference', 'StockConv', 'ShiftToRail', 'MobReduct', 'CarSharing', 'FleetElect', 'DemandAll']
# supply_side_scenarios = ['FuelSwitch', 'IncrRecycl', 'Substitute']
# climate_policy_scenarios = ['Supply_Reference', 'Supply_StockConv', 'Supply_ShiftToRail', 'Supply_MobReduct', 'Supply_CarSharing', 'Supply_FleetElect', 'Supply_DemandAll']

# fig, axes = plt.subplots(1, 3, figsize=(13, 10), 
#                           gridspec_kw={'width_ratios': [len(demand_side_scenarios), 
#                                                         len(supply_side_scenarios), 
#                                                         len(climate_policy_scenarios)],
#                                       'wspace': 0.12})  

# all_data = []
# for scenario_list in [demand_side_scenarios, supply_side_scenarios, climate_policy_scenarios]:
#     data_facet = data_emissions_mat.loc[[s for s in scenario_list if s in data_emissions_mat.index]]
#     scaled_data = data_facet[ordered_materials] / 1000
#     if len(scaled_data) > 0:
#         all_data.extend(scaled_data.sum(axis=1).values)

# global_ylim = (0, 2.7)

# titles = ['Demand-side', 'Supply-side', 'Demand- and supply-side\n(2°C climate policy)']

# for idx, (scenario_list, title, ax) in enumerate(zip(
#     [demand_side_scenarios, supply_side_scenarios, climate_policy_scenarios], titles, axes)):
    
#     data_facet = data_emissions_mat.loc[[s for s in scenario_list if s in data_emissions_mat.index]]
#     data_facet = data_facet[ordered_materials]
    
#     scaled_data = data_facet / 1000
    
#     n_bars = len(scaled_data)
#     if n_bars > 0:
#         bar_width = 0.6
#     else:
#         bar_width = 0.6
    
#     bars = scaled_data.plot(
#         kind='bar', 
#         stacked=True, 
#         color=colors, 
#         ax=ax, 
#         width=bar_width, 
#         edgecolor='black', 
#         zorder=3, 
#         alpha=0.75,
#         legend=False)

#     tick_positions = np.arange(n_bars)
#     ax.set_xticks(tick_positions)
#     ax.set_xticklabels(scaled_data.index, rotation=90, fontsize=16, color='black', fontname='Arial Narrow')  
#     ax.set_xlabel("")
    
#     if idx == 0:
#         ax.set_ylabel("Cumulative embodied emissions (GtCO$_2$)", fontsize=18)  
#         ax.tick_params(axis='y', labelsize=16)  
#     else:
#         ax.set_ylabel("")
#         ax.tick_params(axis='y', labelleft=False, left=False)
    
#     ax.set_ylim(global_ylim)
#     ax.set_title(title, fontsize=20, pad=18)  
#     ax.grid(axis='y', linestyle='--', alpha=1, zorder=0)
#     ax.set_xlim(-0.5, n_bars - 0.5)
#     ax.axhline(y=((250-37.3-37.6)*0.1), color='black', linewidth=1.8, zorder=0, linestyle='--')

# handles, labels = axes[0].get_legend_handles_labels()
# legend = fig.legend(
#     handles[::-1], labels[::-1], 
#     loc='lower center',
#     bbox_to_anchor=(0.35, -0.05),
#     ncol=4,
#     frameon=False, 
#     fontsize=16,  
#     labelspacing=0.5,
#     columnspacing=0.8,
#     handletextpad=0.4,
#     handlelength=1)
# legend.set_title(None)

# plt.tight_layout()
# plt.subplots_adjust(bottom=0.15)

# plt.savefig('output/figures/analysis/cum_emiss_mat_share_absolute_faceted_EU.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_3b = scaled_data.copy()
# SI_data_fig_3b = SI_data_fig_3b.reset_index()
# SI_data_fig_3b['Total'] = SI_data_fig_3b['Asphalt'] + SI_data_fig_3b['Concrete'] + SI_data_fig_3b['Aluminum'] + SI_data_fig_3b['Steel']

# #%%%%% Cumulative emissions - Europe

# data_emissions = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# data_emissions = data_emissions[data_emissions['Region'].isin(['R12_WEU', 'R12_EEU'])]
# data_emissions = data_emissions[['Scenario_short'] + [str(y) for y in range(2025, 2061)]].copy()
# data_emissions = data_emissions.groupby('Scenario_short').sum(numeric_only=True).reset_index()
# data_emissions = data_emissions.rename(columns={'Scenario_short': 'Scenario'})
# data_emissions.iloc[:, 1:] = data_emissions.iloc[:, 1:] / 1000  

# data_emissions = data_emissions[~data_emissions['Scenario'].str.contains('CarSharing|FleetElect', case=False, na=False)]

# emiss_scn_order_alt = emiss_scn_order.copy()
# emiss_scn_order_alt = [s for s in emiss_scn_order if 'CarSharing' not in s and 'FleetElect' not in s]

# plt.figure(figsize=(6.5, 6.5))

# for scenario in emiss_scn_order_alt:
#     subset = data_emissions[data_emissions["Scenario"] == scenario]
#     line_width = 3.5 if scenario in ['Reference'] else 2.5
    
#     if scenario.startswith('Supply_'):
#         linestyle = ':'
#     else:
#         linestyle = '-' 
    
#     plt.plot(subset.columns[1:], subset.iloc[0, 1:], 
#               label=scenario, 
#               color=col_scen.get(scenario, "black"), 
#               linestyle=linestyle,
#               linewidth=line_width)

# plt.axhline(y=((250-37.3-37.6)*0.1), color='black', linestyle='-', linewidth=1.2)
# plt.text(x=subset.columns[-21], y=25.6, s='', color='black', fontsize=7)
# plt.text(x=subset.columns[-21], y=23.7, s='', color='black', fontsize=7)

# plt.ylabel("Cumulative embodied emissions in WEU+EEU (GtCO$_2$)")
# plt.title("Cumulative embodied emissions in WEU+EEU (2025-2060)", pad=10)
# plt.ylim(0, 2.7)
# plt.grid(True)
# plt.xticks(ticks=['2025', '2030', '2035', '2040', '2045', '2050', '2055', '2060'], labels=['2025', '2030', '2035', '2040', '2045', '2050', '2055', '2060'])

# handles, labels = plt.gca().get_legend_handles_labels()
# try:
#     split_index = labels.index('Substitute') + 1
# except ValueError:
#     split_index = len(labels)

# handles1 = handles[:split_index]
# labels1 = labels[:split_index]
# handles2 = handles[split_index:]
# labels2 = labels[split_index:]

# leg1 = plt.legend(handles1, labels1,
#                   fontsize=10.7, labelspacing=0.1,
#                   handlelength=1.1, ncol=1,
#                   columnspacing=0.5, loc='upper left',
#                   bbox_to_anchor=(0.01, 1), frameon=True)

# leg2 = plt.legend(handles2, labels2,
#                   fontsize=10.7, labelspacing=0.1,
#                   handlelength=1.1, ncol=1,
#                   columnspacing=0.5, loc='upper left',
#                   bbox_to_anchor=(0.25, 1), frameon=True)

# leg1.get_frame().set_edgecolor('none')
# leg2.get_frame().set_edgecolor('none')

# plt.gca().add_artist(leg1)

# plt.savefig('output/figures/analysis/cum_emissions_EU.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_3a = data_emissions.copy()

# #%%%%% Boxplot: t/cap per income level and SSP region - Europe

# stocks_2024_data_pop_inc = stocks_forecast_ScP1.copy()
# stocks_2024_data_pop_inc = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['Year'] == 2024]
# stocks_2024_data_pop_inc = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['Sensit'] == 'mean']
# stocks_2024_data_pop_inc = stocks_2024_data_pop_inc.groupby(['ISO3_CODE', 'Year'])['Stocks'].sum().reset_index()
# stocks_2024_data_pop_inc = pd.merge(stocks_2024_data_pop_inc, corresp_regions[['ISO3_CODE', 'region_code']], on='ISO3_CODE', how='left')

# input_pop_2024 = input_pop[input_pop['Year'] == 2024]
# stocks_2024_data_pop_inc = pd.merge(stocks_2024_data_pop_inc, input_pop_2024[['ISO3_CODE', 'Pop']], on='ISO3_CODE', how='left')
# stocks_2024_data_pop_inc['Stocks_cap'] = stocks_2024_data_pop_inc['Stocks'] / stocks_2024_data_pop_inc['Pop']

# eu27_data = stocks_2024_data_pop_inc[stocks_2024_data_pop_inc['ISO3_CODE'].isin(eu27_codes)].copy()
# eu27_data['region_code'] = 'EU27'

# stocks_2024_data_pop_inc = pd.concat([stocks_2024_data_pop_inc, eu27_data], ignore_index=True)

# ord_inc_with_eu = ['EU27', 'HI', 'UMI', 'LMI', 'LI']
# stocks_2024_data_pop_inc['region_code'] = pd.Categorical(stocks_2024_data_pop_inc['region_code'], categories=ord_inc_with_eu, ordered=True)

# plt.figure(figsize=(8, 8))

# boxplot = sns.boxplot(
#     x='region_code', y='Stocks_cap', 
#     data=stocks_2024_data_pop_inc, 
#     order=ord_inc_with_eu, 
#     palette=['#1f77b4', 'gray', 'gray', 'gray', 'gray'],  
#     showfliers=False, width=0.6)

# for patch in boxplot.patches:
#     patch.set_alpha(0.6)

# x_jitter = 0.2  
# x_positions = stocks_2024_data_pop_inc['region_code'].cat.codes + np.random.uniform(-x_jitter, x_jitter, size=len(stocks_2024_data_pop_inc))
# colors = ['#1f77b4' if x == 0 else 'black' for x in stocks_2024_data_pop_inc['region_code'].cat.codes]
# plt.scatter(x_positions, stocks_2024_data_pop_inc['Stocks_cap'], color=colors, alpha=0.4, edgecolor='k', linewidth=0.5, s=30)

# plt.ylabel('Per capita stocks (t/cap)', fontsize=font_size_norm + 2)
# plt.title('Stocks per income region', fontsize=font_size_norm + 3)
# plt.xticks(fontsize=font_size_norm + 2)
# plt.yticks(fontsize=font_size_norm + 2)
# plt.ylim(0, 300)
# plt.grid(axis='y', linestyle='--')
# plt.xlabel('')

# plt.tight_layout()
# plt.savefig('output/figures/analysis/boxplots_EU.svg', format='svg', bbox_inches='tight')
# plt.show()

# SI_data_fig_1b = stocks_2024_data_pop_inc.copy()
# SI_data_fig_1b = SI_data_fig_1b.drop(columns=['Year', 'Pop', 'Stocks'])
# SI_data_fig_1b = SI_data_fig_1b.dropna(subset=['Stocks_cap'])
# SI_data_fig_1b = SI_data_fig_1b.rename(columns={'ISO3_CODE': 'Country', 'region_code': 'Region', 'Stocks': 'Stocks_t'})
# SI_data_fig_1b['Region'] = SI_data_fig_1b['Region'].str.replace('UMI', 'Upper middle-income', regex=True)
# SI_data_fig_1b['Region'] = SI_data_fig_1b['Region'].str.replace('LMI', 'Lower middle-income', regex=True)
# SI_data_fig_1b['Region'] = SI_data_fig_1b['Region'].str.replace('HI', 'High-income', regex=True)
# SI_data_fig_1b['Region'] = SI_data_fig_1b['Region'].str.replace('LI', 'Low-income', regex=True)

# #%%%%% EU27 per capita bar charts

# stocks_eu27 = stocks_forecast_ScP1.copy()
# stocks_eu27 = stocks_eu27[stocks_eu27['ISO3_CODE'].isin(eu27_codes)]
# stocks_eu27 = stocks_eu27[stocks_eu27['Year'] == 2024]
# stocks_eu27 = stocks_eu27[stocks_eu27['Sensit'] == 'mean']
# stocks_eu27 = stocks_eu27.groupby(['ISO3_CODE', 'Year'])[['Stocks', 'Area']].sum().reset_index()

# input_pop_2024 = input_pop[input_pop['Year'] == 2024]
# stocks_eu27 = pd.merge(stocks_eu27, input_pop_2024[['ISO3_CODE', 'Pop']], on='ISO3_CODE', how='left')

# stocks_eu27['mass_cap'] = stocks_eu27['Stocks'] / stocks_eu27['Pop']
# stocks_eu27['area_cap'] = stocks_eu27['Area'] / stocks_eu27['Pop']

# land_area = pd.read_excel('input/additional/API_AG.LND.TOTL.K2_DS2_en_excel_v2_254003.xlsx', sheet_name='Data_edit')
# land_area = land_area[['ISO3_CODE', 'Area_land']]
# stocks_eu27 = pd.merge(stocks_eu27, land_area, on='ISO3_CODE', how='left')
# stocks_eu27['mass_land_area'] = stocks_eu27['Stocks'] / stocks_eu27['Area_land'] / 1000

# eu27_avg_mass_cap = stocks_eu27['mass_cap'].mean()
# eu27_avg_area_cap = stocks_eu27['area_cap'].mean()
# eu27_avg_mass_land_area = stocks_eu27['mass_land_area'].mean()

# stocks_eu27 = stocks_eu27.sort_values('mass_cap', ascending=False)

# fig, axes = plt.subplots(3, 1, figsize=(8, 7.5))

# bars1 = axes[0].bar(stocks_eu27['ISO3_CODE'], stocks_eu27['mass_cap'], color='gold', edgecolor='black', alpha=0.7)
# axes[0].axhline(y=eu27_avg_mass_cap, color='black', linestyle='--', linewidth=1, label=f'EU27 average: {eu27_avg_mass_cap:.1f} t/cap')
# axes[0].set_ylabel('t/cap', fontsize=12)
# axes[0].set_title('Material stocks per capita in EU27', fontsize=14)
# axes[0].tick_params(axis='x', rotation=90, labelsize=10)
# axes[0].tick_params(axis='y', labelsize=10)
# axes[0].grid(axis='y', linestyle='--', alpha=0.7)
# axes[0].legend(loc='upper right', fontsize=10)

# stocks_eu27_area = stocks_eu27.sort_values('area_cap', ascending=False)
# bars2 = axes[1].bar(stocks_eu27_area['ISO3_CODE'], stocks_eu27_area['area_cap'], color='lightsalmon', edgecolor='black', alpha=0.7)
# axes[1].axhline(y=eu27_avg_area_cap, color='black', linestyle='--', linewidth=1, label=f'EU27 average: {eu27_avg_area_cap:.1f} m²/cap')
# axes[1].set_ylabel('m²/cap', fontsize=12)
# axes[1].set_title('Infrastructure area per capita in EU27', fontsize=14)
# axes[1].tick_params(axis='x', rotation=90, labelsize=10)
# axes[1].tick_params(axis='y', labelsize=10)
# axes[1].grid(axis='y', linestyle='--', alpha=0.7)
# axes[1].legend(loc='upper right', fontsize=10)

# stocks_eu27_mass_area = stocks_eu27.sort_values('mass_land_area', ascending=False)
# bars3 = axes[2].bar(stocks_eu27_mass_area['ISO3_CODE'], stocks_eu27_mass_area['mass_land_area'], color='darkseagreen', edgecolor='black', alpha=0.7)
# axes[2].axhline(y=eu27_avg_mass_land_area, color='black', linestyle='--', linewidth=1, label=f'EU27 average: {eu27_avg_mass_land_area:.1f} kt/km²')
# axes[2].set_ylabel('kt/km²', fontsize=12)
# axes[2].set_title('Material stocks per land area in EU27', fontsize=14)
# axes[2].tick_params(axis='x', rotation=90, labelsize=10)
# axes[2].tick_params(axis='y', labelsize=10)
# axes[2].grid(axis='y', linestyle='--', alpha=0.7)
# axes[2].legend(loc='upper right', fontsize=10)

# plt.tight_layout()
# plt.savefig('output/figures/analysis/eu27_indicators_bar_charts.svg', format='svg', bbox_inches='tight')
# plt.show()

# output_data = stocks_eu27[['ISO3_CODE', 'mass_cap', 'area_cap', 'mass_land_area']].copy()
# output_data = output_data.rename(columns={'ISO3_CODE': 'Country', 'mass_cap': 'Stocks_per_capita_t', 'area_cap': 'Area_per_capita_m2', 'mass_land_area': 'Stocks_per_land_area_kt_per_km2'})

# #%%%%% EU27 Expansion flows

# stocks_forecast_comb_aggr_eu27 = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['ISO3_CODE'].isin(eu27_codes)]

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr_eu27.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_exp'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_exp').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()

# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
# plt.title('Mobility infrastructure expansion flows in EU27', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 2)

# plt.savefig('output/figures/scenario_comp/global_mobility_flows_exp_EU.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%%%% EU27 Maintenance flows

# stocks_forecast_comb_aggr_eu27 = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['ISO3_CODE'].isin(eu27_codes)]

# df_dict = {}

# for sensit in sensit_levels:
    
#     df = stocks_forecast_comb_aggr_eu27.copy()
#     df = df[df['Sensit'] == sensit]
#     df = df.groupby(['Scenario', 'Sensit', 'Year'])['Flows_maint'].sum().reset_index()
#     df = df.pivot(index=['Sensit', 'Year'], columns='Scenario', values='Flows_maint').reset_index()
#     df_dict[sensit] = df

# for key in df_dict.keys():
#     df_dict[key] = df_dict[key][~df_dict[key]['Year'].isin([2020, 2021, 2022, 2023])]

# merged_df = df_dict['mean'].copy()

# for scenario in scenarios_to_plot:
    
#     merged_df = merged_df.merge(df_dict['low'][['Year', scenario]].rename(columns={scenario: f'{scenario}_low'}), on='Year', how='left')
#     merged_df = merged_df.merge(df_dict['high'][['Year', scenario]].rename(columns={scenario: f'{scenario}_high'}), on='Year', how='left')

# plt.figure(figsize=(fig_width, fig_height))

# for scenario in scenarios_to_plot:
    
#     mean_data = merged_df[['Year', scenario]].rename(columns={scenario: 'mean'})
#     low_data =  merged_df[['Year', f'{scenario}_low']].rename(columns={f'{scenario}_low': 'low'})
#     high_data = merged_df[['Year', f'{scenario}_high']].rename(columns={f'{scenario}_high': 'high'})
    
#     merged_scenario_data = mean_data.merge(low_data, on='Year').merge(high_data, on='Year')
    
#     merged_scenario_data['mean'] /= 1e9
#     merged_scenario_data['low']  /= 1e9
#     merged_scenario_data['high'] /= 1e9
    
#     plt.plot(merged_scenario_data['Year'], merged_scenario_data['mean'], label=scenario_labels[scenario])
#     plt.fill_between(merged_scenario_data['Year'], merged_scenario_data['low'], merged_scenario_data['high'], alpha=0.2)

# plt.xlabel('Year', fontsize=font_size_norm)
# plt.ylabel('Material flows (Gt/a)', fontsize=font_size_norm)
# plt.title('Mobility infrastructure maintenance/replacement flows in EU27', fontsize=font_size_norm + 4)
# plt.xticks(fontsize=font_size_norm)
# plt.yticks(fontsize=font_size_norm)
# plt.legend(loc='upper left', fontsize=font_size_norm)
# plt.grid(True)
# plt.ylim(0, 2)

# plt.savefig('output/figures/scenario_comp/global_mobility_flows_maint_EU.svg', format='svg', bbox_inches='tight')
# plt.show()

# #%%% Data SI for publication

# # Additional results for SI

# SI_data_results_stocks_mat = stocks_forecast_comb_ssp.copy()  
# SI_data_results_stocks_mat = SI_data_results_stocks_mat[['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year', 'Stocks']]
# SI_data_results_stocks_mat = SI_data_results_stocks_mat.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year'])['Stocks'].sum().reset_index()
# SI_data_results_stocks_mat = SI_data_results_stocks_mat.pivot_table(index=['ISO3_CODE', 'Scenario', 'Material', 'Year'], columns='Sensit', values='Stocks').reset_index()
# SI_data_results_stocks_mat = SI_data_results_stocks_mat.rename(columns={'ISO3_CODE': 'SSP_region', 'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
# SI_data_results_stocks_mat['Scenario'] = SI_data_results_stocks_mat['Scenario'].replace(scenario_labels)
# SI_data_results_stocks_mat['SSP_region'] = SI_data_results_stocks_mat['SSP_region'].str.replace('R12_', '', regex=False)
# SI_data_results_stocks_mat = SI_data_results_stocks_mat[~SI_data_results_stocks_mat['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_results_stocks_mat = SI_data_results_stocks_mat[['SSP_region', 'Scenario', 'Material', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

# SI_data_results_stocks_type = stocks_forecast_comb_ssp.copy()  
# SI_data_results_stocks_type = SI_data_results_stocks_type[['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year', 'Stocks']]
# SI_data_results_stocks_type = SI_data_results_stocks_type.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year'])['Stocks'].sum().reset_index()
# SI_data_results_stocks_type = SI_data_results_stocks_type.pivot_table(index=['ISO3_CODE', 'Scenario', 'Type', 'Year'], columns='Sensit', values='Stocks').reset_index()
# SI_data_results_stocks_type = SI_data_results_stocks_type.rename(columns={'ISO3_CODE': 'SSP_region', 'Type': 'Class', 'mean': 'Stocks_mean', 'low': 'Stocks_low', 'high': 'Stocks_high'})
# SI_data_results_stocks_type['Scenario'] = SI_data_results_stocks_type['Scenario'].replace(scenario_labels)
# SI_data_results_stocks_type['SSP_region'] = SI_data_results_stocks_type['SSP_region'].str.replace('R12_', '', regex=False)
# SI_data_results_stocks_type = SI_data_results_stocks_type[~SI_data_results_stocks_type['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_results_stocks_type = SI_data_results_stocks_type[['SSP_region', 'Scenario', 'Class', 'Year', 'Stocks_mean', 'Stocks_low', 'Stocks_high']]

# SI_data_results_flows_exp_mat = stocks_forecast_comb_ssp.copy()  
# SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat[['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year', 'Flows_exp']]
# SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year'])['Flows_exp'].sum().reset_index()
# SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat.pivot_table(index=['ISO3_CODE', 'Scenario', 'Material', 'Year'], columns='Sensit', values='Flows_exp').reset_index()
# SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat.rename(columns={'ISO3_CODE': 'SSP_region', 'mean': 'Flows_exp_mean', 'low': 'Flows_exp_low', 'high': 'Flows_exp_high'})
# SI_data_results_flows_exp_mat['Scenario'] = SI_data_results_flows_exp_mat['Scenario'].replace(scenario_labels)
# SI_data_results_flows_exp_mat['SSP_region'] = SI_data_results_flows_exp_mat['SSP_region'].str.replace('R12_', '', regex=False)
# SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat[~SI_data_results_flows_exp_mat['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_results_flows_exp_mat = SI_data_results_flows_exp_mat[['SSP_region', 'Scenario', 'Material', 'Year', 'Flows_exp_mean', 'Flows_exp_low', 'Flows_exp_high']]

# SI_data_results_flows_exp_type = stocks_forecast_comb_ssp.copy()  
# SI_data_results_flows_exp_type = SI_data_results_flows_exp_type[['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year', 'Flows_exp']]
# SI_data_results_flows_exp_type = SI_data_results_flows_exp_type.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year'])['Flows_exp'].sum().reset_index()
# SI_data_results_flows_exp_type = SI_data_results_flows_exp_type.pivot_table(index=['ISO3_CODE', 'Scenario', 'Type', 'Year'], columns='Sensit', values='Flows_exp').reset_index()
# SI_data_results_flows_exp_type = SI_data_results_flows_exp_type.rename(columns={'ISO3_CODE': 'SSP_region', 'Type': 'Class', 'mean': 'Flows_exp_mean', 'low': 'Flows_exp_low', 'high': 'Flows_exp_high'})
# SI_data_results_flows_exp_type['Scenario'] = SI_data_results_flows_exp_type['Scenario'].replace(scenario_labels)
# SI_data_results_flows_exp_type['SSP_region'] = SI_data_results_flows_exp_type['SSP_region'].str.replace('R12_', '', regex=False)
# SI_data_results_flows_exp_type = SI_data_results_flows_exp_type[~SI_data_results_flows_exp_type['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_results_flows_exp_type = SI_data_results_flows_exp_type[['SSP_region', 'Scenario', 'Class', 'Year', 'Flows_exp_mean', 'Flows_exp_low', 'Flows_exp_high']]

# SI_data_results_flows_maint_mat = stocks_forecast_comb_ssp.copy()  
# SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat[['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year', 'Flows_maint']]
# SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Material', 'Year'])['Flows_maint'].sum().reset_index()
# SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat.pivot_table(index=['ISO3_CODE', 'Scenario', 'Material', 'Year'], columns='Sensit', values='Flows_maint').reset_index()
# SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat.rename(columns={'ISO3_CODE': 'SSP_region', 'mean': 'Flows_maint_mean', 'low': 'Flows_maint_low', 'high': 'Flows_maint_high'})
# SI_data_results_flows_maint_mat['Scenario'] = SI_data_results_flows_maint_mat['Scenario'].replace(scenario_labels)
# SI_data_results_flows_maint_mat['SSP_region'] = SI_data_results_flows_maint_mat['SSP_region'].str.replace('R12_', '', regex=False)
# SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat[~SI_data_results_flows_maint_mat['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_results_flows_maint_mat = SI_data_results_flows_maint_mat[['SSP_region', 'Scenario', 'Material', 'Year', 'Flows_maint_mean', 'Flows_maint_low', 'Flows_maint_high']]

# SI_data_results_flows_maint_type = stocks_forecast_comb_ssp.copy()  
# SI_data_results_flows_maint_type = SI_data_results_flows_maint_type[['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year', 'Flows_maint']]
# SI_data_results_flows_maint_type = SI_data_results_flows_maint_type.groupby(['ISO3_CODE', 'Scenario', 'Sensit', 'Type', 'Year'])['Flows_maint'].sum().reset_index()
# SI_data_results_flows_maint_type = SI_data_results_flows_maint_type.pivot_table(index=['ISO3_CODE', 'Scenario', 'Type', 'Year'], columns='Sensit', values='Flows_maint').reset_index()
# SI_data_results_flows_maint_type = SI_data_results_flows_maint_type.rename(columns={'ISO3_CODE': 'SSP_region', 'Type': 'Class', 'mean': 'Flows_maint_mean', 'low': 'Flows_maint_low', 'high': 'Flows_maint_high'})
# SI_data_results_flows_maint_type['Scenario'] = SI_data_results_flows_maint_type['Scenario'].replace(scenario_labels)
# SI_data_results_flows_maint_type['SSP_region'] = SI_data_results_flows_maint_type['SSP_region'].str.replace('R12_', '', regex=False)
# SI_data_results_flows_maint_type = SI_data_results_flows_maint_type[~SI_data_results_flows_maint_type['Year'].isin([2020, 2021, 2022, 2023])]
# SI_data_results_flows_maint_type = SI_data_results_flows_maint_type[['SSP_region', 'Scenario', 'Class', 'Year', 'Flows_maint_mean', 'Flows_maint_low', 'Flows_maint_high']]

# SI_data_results_emiss = pd.read_excel(os.path.join(main_path, 'output/data/mxm_emissions_cum.xlsx')) 
# SI_data_results_emiss = SI_data_results_emiss[['Scenario_short', 'Region', 'Material', 'Unit'] + [str(year) for year in range(2025, 2061)]]
# SI_data_results_emiss = SI_data_results_emiss.rename(columns={'Scenario_short': 'Scenario'})
# SI_data_results_emiss['Region'] = SI_data_results_emiss['Region'].str.replace('R12_', '', regex=False)

# SI_data_results_emiss = SI_data_results_emiss[SI_data_results_emiss['Region'] != 'World']

# SI_data_results_emiss['Scenario'] = pd.Categorical(SI_data_results_emiss['Scenario'], categories=emiss_scn_order, ordered=True)
# SI_data_results_emiss = SI_data_results_emiss.sort_values('Scenario')

# SI_corresp = corresp_regions.copy()
# SI_corresp = SI_corresp[['ISO3_CODE', 'country', 'region_code', 'SSP_Region']]
# SI_corresp = SI_corresp.rename(columns={'ISO3_CODE': 'Country_ISO', 'country': 'Country_name', 'region_code': 'Income_level', 'SSP_Region': 'SSP_region'})
# SI_corresp = SI_corresp.dropna()

# sheets = [
#     {
#         "df": SI_data_fig_1a_1,
#         "sheet_name": "Fig_1a_World_map",
#         "title": "County-level total material stocks in mobility infrastructure  in 2024, absolute and per capita",
#         "subtitle": "Unit: metric tons, metric tons per capita"
#     },
#     {
#         "df": SI_data_fig_1a_2,
#         "sheet_name": "Fig_1a_SSP_stocks",
#         "title": "Absolute material stocks in mobility infrastructure in 2024, per infrastructure class and SSP region",
#         "subtitle": "Unit: metric tons"
#     },
#     {
#         "df": SI_data_fig_1bc,
#         "sheet_name": "Fig_1bc_Boxplots",
#         "title": "Country-level material stocks in mobility infrastructure in 2024",
#         "subtitle": "Unit: metric tons per capita"
#     },
#     {
#         "df": SI_data_fig_2a,
#         "sheet_name": "Fig_2a_Global_stocks",
#         "title": "Global material stocks in mobility infrastructure from 2024 to 2060 including uncertainty",
#         "subtitle": "Unit: metric tons"    
#         },
#     {
#         "df": SI_data_fig_2b,
#         "sheet_name": "Fig_2b_SSP_index",
#         "title": "Indexed material stocks in mobility infrastructure from 2024 to 2060 per SSP region",
#         "subtitle": "Unit: metric tons, indexed (1 = 2024)"    
#         },
#     {
#         "df": SI_data_fig_2c,
#         "sheet_name": "Fig_2c_Stocks_change",
#         "title": "Change in material stocks in mobility infrastructure in 2024 and 2060 per scenario, SSP region, material category and infrastructure class",
#         "subtitle": "Unit: metric tons, percentage change (relative to 2024)"    
#         },
#     {
#         "df": SI_data_fig_3a,
#         "sheet_name": "Fig_3a_Cum_emiss",
#         "title": "Cumulative embodied CO2 emissions in global mobility infrastructure stocks from 2024 to 2060 per scenario",
#         "subtitle": "Unit: GtCO2"    
#         },
#     {
#         "df": SI_data_fig_3b,
#         "sheet_name": "Fig_3b_Cum_emiss_mat",
#         "title": "Cumulative embodied CO2 emissions in global mobility infrastructure stocks from 2024 to 2060 per scenario and material contribution",
#         "subtitle": "Unit: GtCO2"    
#         },
#     {
#         "df": SI_data_results_stocks_mat,
#         "sheet_name": "Rslt_Stocks_mat",
#         "title": "Results: Material stocks in mobility infrastructure per SSP region and material category",
#         "subtitle": "Unit: metric tons"    
#         },
#     {
#         "df": SI_data_results_stocks_type,
#         "sheet_name": "Rslt_Stocks_class",
#         "title": "Results: Material stocks in mobility infrastructure per SSP region and infrastructure class",
#         "subtitle": "Unit: metric tons"    
#         },
#     {
#         "df": SI_data_results_flows_exp_mat,
#         "sheet_name": "Rslt_Flows_exp_mat",
#         "title": "Results: Material flows of mobility infrastructure expansion per SSP region and material category",
#         "subtitle": "Unit: metric tons per annum"    
#         },
#     {
#         "df": SI_data_results_flows_exp_type,
#         "sheet_name": "Rslt_Flows_exp_class",
#         "title": "Results: Material flows of mobility infrastructure expansion per SSP region and infrastructure class",
#         "subtitle": "Unit: metric tons per annum"    
#         },
#     {
#         "df": SI_data_results_flows_maint_mat,
#         "sheet_name": "Rslt_Flows_maint_mat",
#         "title": "Results: Material flows of mobility infrastructure maintenance and replacement per SSP region and material category",
#         "subtitle": "Unit: metric tons per annum"    
#         },
#     {
#         "df": SI_data_results_flows_maint_type,
#         "sheet_name": "Rslt_Flows_maint_class",
#         "title": "Results: Material flows of mobility infrastructure maintenance and replacement per SSP region and infrastructure class",
#         "subtitle": "Unit: metric tons per annum"    
#         },
#     {
#         "df": SI_data_results_emiss,
#         "sheet_name": "Rslt_Emissions",
#         "title": "Results: Global embodied CO2 emissions of mobility infrastructure per material category",
#         "subtitle": "Unit: GtCO2 per annum"    
#         },
#     {
#         "df": SI_corresp,
#         "sheet_name": "Corresp_region",
#         "title": "Correspondence table of country codes to country names and allocation to income level and SSP region",
#         "subtitle": ""    
#         }
# ]

# output_path = "output/data/SI_fig_data.xlsx"

# with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
    
#     for sheet in sheets:
#         pd.DataFrame().to_excel(writer, sheet_name=sheet["sheet_name"], index=False, header=False)

# wb = load_workbook(output_path)

# for sheet in sheets:
    
#     df = sheet["df"]
#     ws = wb[sheet["sheet_name"]]

#     ws.cell(row=1, column=1, value=sheet["title"]).font = Font(bold=True)
#     ws.cell(row=2, column=1, value=sheet["subtitle"])

#     for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), start=4):
#         for c_idx, value in enumerate(row, start=1):
#             ws.cell(row=r_idx, column=c_idx, value=value)

#     ws.freeze_panes = 'A5'

# wb.save(output_path)

# #%% Clean-up and notes
# #%%% Clean-up
# # Delete redundant intermediate variables

# variables_to_keep = { 
#     'scenarios_overview_stocks',
#     'scenarios_overview_stocks_roads',
#     'scenarios_overview_stocks_rail',
#     'scenarios_overview_flows',
#     'scenarios_overview_flows_exp',
#     'scenarios_overview_flows_maint',
#     'stocks_forecast_comb_aggr',
#     'stocks_forecast_comb_ssp',
#     'stocks_forecast_MESSAGE',
#     'stocks_forecast_ScP1', 
#     'stocks_forecast_ScP2',
#     'stocks_forecast_ScP3',
#     'stocks_forecast_ScP4',
#     'stocks_forecast_ScP5',
#     'stocks_forecast_ScP6',
#     'stocks_forecast_ScP7',
#     'corresp_regions',
#     'corresp_types',
#     'input_pop',
#     'scenario_labels',
#     'col_mat',
#     'ord_mat',
#     'col_typ',
#     'col_typ_aggr',
#     'ord_typ',
#     'ord_typ_aggr',
#     'col_inc',
#     'ord_inc',
#     'col_ssp',
#     'ord_ssp',
#     'ord_ssp_box',
#     'col_scen',
#     'linetype_scen',
#     'select_sensit',
#     'fig_width',
#     'fig_height',
#     'font_size_norm',
#     'font_size_small',
#     'sensit_levels',
#     'scenarios_to_plot',
#     'scenario_labels',
#     'os',
#     'np',
#     'pd',
#     'plt',
#     'ticker',
#     'gridspec',
#     'LinearSegmentedColormap',
#     'sns',
#     'gpd'}

# current_globals = globals().copy()

# for var_name in current_globals:
#     if var_name not in variables_to_keep and var_name not in {'__name__', '__doc__', '__builtins__'}:
#         del globals()[var_name]

# #%%% Data filter

# # Scenario-specific filter

# # # Scenario comparison (total)

# # zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2060]
# # zfilt = zfilt.groupby(['Scenario', 'Year', 'Sensit'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # # Region

# # zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['ISO3_CODE'] == 'R12_SAS']
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP2']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # # Material

# # zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['Material'] == 'iron_steel']
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt.groupby(['Material', 'Scenario', 'Year', 'Type'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # # Type

# # # stocks_forecast_comb_ssp['Type'].unique()

# # zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'high']
# # zfilt = zfilt[zfilt['Type'].isin(['Subway_underground', 'Subway_elevated', 'Subway_groundlevel', 'Subway_station'])]
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt.groupby(['Scenario', 'Year'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # Material/Type_pub filter (calcultate share)

# # zfilt_corresp = corresp_types[['Type_new', 'Type_pub']]
# # zfilt_corresp = zfilt_corresp.rename(columns={'Type_new': 'Type'})

# # zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt[zfilt['Material'].isin(['iron_steel'])]
# # zfilt = pd.merge(zfilt, zfilt_corresp, on=['Type'], how='inner')
# # zfilt = zfilt[zfilt['Type_pub'].isin(['Rail'])]
# # zfilt = zfilt.groupby(['Scenario', 'Year', 'Material', 'Type_pub'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # zfilt = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt[zfilt['Material'].isin(['iron_steel'])]
# # zfilt = zfilt.groupby(['Scenario', 'Year', 'Material'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # # Country filter

# # stocks_forecast_comb_aggr['Type'].unique()

# # zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['ISO3_CODE'] == 'FJI']
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt[zfilt['Type'] == 'Railway_station']
# # zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # # Scenario comparison filter

# # zfilt = stocks_forecast_comb[stocks_forecast_comb['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['ISO3_CODE'] == 'IND']
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt[zfilt['Type'] == 'rail_railway']
# # zfilt = zfilt.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# # zfilt['Stocks'] = zfilt['Stocks'] / 1e9 # Gt
# # print(zfilt)

# # Scenario comparison filter (total flows)

# zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2060]
# zfilt = (zfilt.groupby(['Scenario', 'Year', 'Sensit'])[['Flows_total']].sum().reset_index())
# zfilt['Flows_total'] = zfilt['Flows_total'] / 1e9 # Gt
# zfilt = zfilt.pivot(index=['Scenario', 'Year'], columns='Sensit', values='Flows_total').reset_index()
# print(zfilt)

# # Scenario comparison filter (maintenance flows)

# zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2060]
# zfilt = (zfilt.groupby(['Scenario', 'Year', 'Sensit'])[['Flows_maint']].sum().reset_index())
# zfilt['Flows_maint'] = zfilt['Flows_maint'] / 1e9 # Gt
# zfilt = zfilt.pivot(index=['Scenario', 'Year'], columns='Sensit', values='Flows_maint').reset_index()
# print(zfilt)

# # Scenario comparison filter (expansion flows)

# zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Year'] == 2060]
# zfilt = (zfilt.groupby(['Scenario', 'Year', 'Sensit'])[['Flows_exp']].sum().reset_index())
# zfilt['Flows_exp'] = zfilt['Flows_exp'] / 1e9 # Gt
# zfilt = zfilt.pivot(index=['Scenario', 'Year'], columns='Sensit', values='Flows_exp').reset_index()
# print(zfilt)

# # Scenario comparison filter (flows_maint and flows_exp in higher and lower income regions, Reference)

# zfilt = stocks_forecast_ScP1[(stocks_forecast_ScP1['Year'] == 2060) & (stocks_forecast_ScP1['Sensit'] == 'mean')].copy()
# zfilt['income_group'] = zfilt['region_code'].map({'HI':  'higher income', 'UMI': 'higher income', 'LI':  'lower income', 'LMI': 'lower income'})
# zfilt = (zfilt.groupby('income_group')[['Flows_maint', 'Flows_exp']].sum().reset_index())
# zfilt['Flows_maint'] = zfilt['Flows_maint'] / 1e9 # Gt
# zfilt['Flows_exp']   = zfilt['Flows_exp']   / 1e9 # Gt
# print(zfilt)

# # Scenario comparison filter (flows_maint and flows_exp in higher and lower income regions, StockConv)

# region_map = {'HI':  'higher income', 'UMI': 'higher income', 'LI':  'lower income', 'LMI': 'lower income'}

# zfilt = stocks_forecast_ScP2[(stocks_forecast_ScP2['Year'] == 2060) & (stocks_forecast_ScP2['Sensit'] == 'mean')].copy()
# zfilt['income_group'] = zfilt['region_code'].map({'HI':  'higher income', 'UMI': 'higher income', 'LI':  'lower income', 'LMI': 'lower income'})
# zfilt = (zfilt.groupby('income_group')[['Flows_maint', 'Flows_exp']].sum().reset_index())
# zfilt['Flows_maint'] = zfilt['Flows_maint'] / 1e9 # Gt
# zfilt['Flows_exp']   = zfilt['Flows_exp']   / 1e9 # Gt
# print(zfilt)

# # # Scenario comparison filter (per capita)

# # input_pop_2024 = input_pop[input_pop['Year'] == 2024]
# # input_pop_2024 = input_pop_2024.rename(columns={'Pop': 'Pop_2024'})

# # zfilt = stocks_forecast_comb_aggr[stocks_forecast_comb_aggr['Sensit'] == 'mean']
# # zfilt = zfilt[zfilt['Year'] == 2024]
# # zfilt = zfilt[zfilt['Scenario'] == 'ScP1']
# # zfilt = zfilt.groupby(['ISO3_CODE', 'Sensit', 'Year'])[['Stocks']].sum().reset_index()
# # zfilt = pd.merge(zfilt, input_pop_2024, on=['ISO3_CODE', 'Year'], how='inner')
# # zfilt['Stocks_cap'] = zfilt['Stocks'] / zfilt['Pop_2024'] 
# # print(zfilt)

# # # Top 10 countries with most change in material stocks (2024-2060)

# # zfilt_2024 = stocks_forecast_comb[(stocks_forecast_comb['Year'] == 2024) & (stocks_forecast_comb['Scenario'] == 'ScP2')]
# # zfilt_2060 = stocks_forecast_comb[(stocks_forecast_comb['Year'] == 2060) & (stocks_forecast_comb['Scenario'] == 'ScP2')]
# # stocks_2024 = zfilt_2024.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# # stocks_2060 = zfilt_2060.groupby(['ISO3_CODE', 'Scenario', 'Year'])[['Stocks']].sum().reset_index()
# # stocks_comparison = pd.merge(stocks_2024, stocks_2060, on=['ISO3_CODE', 'Scenario'], suffixes=('_2024', '_2060'))
# # stocks_comparison['Stock_Change_Gt'] = (stocks_comparison['Stocks_2060'] - stocks_comparison['Stocks_2024']) / 1e9
# # stocks_comparison['Unit'] = 'Gt'
# # stocks_comparison_sorted = stocks_comparison.sort_values(by='Stock_Change_Gt', ascending=False)
# # top_10_countries = stocks_comparison_sorted[['ISO3_CODE', 'Scenario', 'Stocks_2024', 'Stocks_2060', 'Stock_Change_Gt', 'Unit']].head(10)
# # print(top_10_countries)

# # # Total stocks and flows in year X (per scenario)

# # rslt_global_total_yr = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# # rslt_global_total_yr = rslt_global_total_yr[rslt_global_total_yr['Year'] == 2060]
# # rslt_global_total_yr = rslt_global_total_yr.groupby(['Scenario', 'Year', 'Sensit'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# # rslt_global_total_yr['Flows_total'] = rslt_global_total_yr['Flows_exp'] + rslt_global_total_yr['Flows_maint'] 
# # rslt_global_total_yr.to_excel('output/data/filter/rslt_global_total_yr.xlsx', index=False)
# # print(rslt_global_total_yr)

# # # Stocks percentage change

# # rslt_global_total_change = stocks_forecast_comb_ssp[(stocks_forecast_comb_ssp['Scenario'] == 'ScP7') & (stocks_forecast_comb_ssp['Sensit'] == 'mean')] 
# # rslt_global_total_change = rslt_global_total_change[rslt_global_total_change['Year'].isin([2024, 2060])].groupby(['Year'])[['Stocks']].sum().reset_index()
# # rslt_global_total_change = rslt_global_total_change.set_index('Year').T
# # rslt_global_total_change['Percentage Change'] = ((rslt_global_total_change[2060] - rslt_global_total_change[2024]) / rslt_global_total_change[2024] * 100)
# # rslt_global_total_change = rslt_global_total_change.reset_index(drop=True)
# # print(rslt_global_total_change)

# # Stocks and flows per material and type in 2024

# rslt_global_mat_type_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# rslt_global_mat_type_2024 = rslt_global_mat_type_2024[rslt_global_mat_type_2024['Year'] == 2024]
# rslt_global_mat_type_2024 = rslt_global_mat_type_2024[rslt_global_mat_type_2024['Sensit'] == "mean"]
# rslt_global_mat_type_2024 = rslt_global_mat_type_2024.groupby(['Scenario', 'Year', 'Sensit','Material', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# rslt_global_mat_type_2024.to_excel('output/data/filter/rslt_global_mat_type_2024.xlsx', index=False)

# # # Stocks and flows per material in 2024

# # rslt_global_mat_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# # rslt_global_mat_2024 = rslt_global_mat_2024[rslt_global_mat_2024['Year'] == 2024]
# # rslt_global_mat_2024 = rslt_global_mat_2024.groupby(['Scenario', 'Year', 'Sensit', 'Material'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# # rslt_global_mat_2024.to_excel('output/data/filter/rslt_global_mat_2024.xlsx', index=False)

# # # Stocks and flows per type in 2024

# # rslt_global_type_2024 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Scenario'] == 'ScP1']
# # rslt_global_type_2024 = rslt_global_type_2024[rslt_global_type_2024['Year'] == 2024]
# # rslt_global_type_2024 = rslt_global_type_2024.groupby(['Scenario', 'Year', 'Sensit', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# # rslt_global_type_2024.to_excel('output/data/filter/rslt_global_type_2024.xlsx', index=False)

# # # Stocks and flows per material in 2060

# # rslt_global_mat_2060 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Year'] == 2060]
# # rslt_global_mat_2060 = rslt_global_mat_2060.groupby(['Scenario', 'Year', 'Sensit', 'Material'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# # rslt_global_mat_2060.to_excel('output/data/filter/rslt_global_mat_2060.xlsx', index=False)

# # # Stocks and flows per type in 2060

# # rslt_global_type_2060 = stocks_forecast_comb_ssp[stocks_forecast_comb_ssp['Year'] == 2060]
# # rslt_global_type_2060 = rslt_global_type_2060.groupby(['Scenario', 'Year', 'Sensit', 'Type'])[['Stocks', 'Flows_exp', 'Flows_maint']].sum().reset_index()
# # rslt_global_type_2060.to_excel('output/data/filter/rslt_global_type_2060.xlsx', index=False)

# # # Dataframe comparison

# # # Select the relevant columns for comparison
# # columns_to_compare = ['ISO3_CODE', 'Type', 'Material', 'Variable', 'Sensit']
# # # Create a unique identifier for each row in both dataframes
# # df1['unique_combination'] = df1[columns_to_compare].astype(str).agg('_'.join, axis=1)
# # df2['unique_combination'] = df2[columns_to_compare].astype(str).agg('_'.join, axis=1)
# # # Find the unique combinations in each dataframe
# # unique_in_df1 = set(df1['unique_combination'])
# # unique_in_df2 = set(df2['unique_combination'])
# # # Identify combinations only in ScP2 or only in ScP3
# # only_in_df1 = unique_in_df1 - unique_in_df1
# # only_in_df2 = unique_in_df2 - unique_in_df2
# # # Filter the original dataframes to get the full details of these rows
# # rows_only_in_df1 = df1[df1['unique_combination'].isin(only_in_df1)]
# # rows_only_in_df2 = df2[df2['unique_combination'].isin(only_in_df2)]  
