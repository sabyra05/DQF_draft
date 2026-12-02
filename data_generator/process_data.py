import pandas as pd
import numpy as np

df = pd.read_parquet('./data_files/raw_data.parquet')

result_df = pd.DataFrame()
result_df['time'] = df['time']
result_df['timedelta'] = (df['time'] - df['time'].shift(1)).dt.total_seconds() * 1000
result_df['avg_price'] = df['avg_price']
result_df['price_range'] = (df['max_price'] - df['min_price']) / df['avg_price']
result_df['log_price_return'] = np.log(df['avg_price']) - np.log(df['avg_price'].shift(1))
result_df['log_amount'] = np.log1p(df['amount'])
result_df['log_total_qty'] = np.log(df['total_qty'] + 10 ** (-8))

result_df = result_df.drop([0])
result_df = result_df.reset_index(drop=True)

print(result_df.head())

result_df.to_parquet('./data_files/processed_data.parquet')