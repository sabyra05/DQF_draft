import json
import pandas as pd
import numpy as np
from typing import Literal

class Injector:

    seed=12092025
    rng = np.random.default_rng(seed)
    available_fields = ['timedelta', 'price_range', 'log_price_return', 'log_amount', 'log_total_qty']

    def __init__(self):
        self.original_df = pd.read_parquet('./data_files/processed_data.parquet')
        self.df = self.original_df.copy()
        self.df['is_poisoned']: bool = False
        self.df['anomaly_type']: str | None = None
        self.df['anomaly_meta']: str | None = None

    def save_df(self):
        self.df.to_parquet('./data_files/poisoned_data.parquet')

    def is_poisoned(self, index: int) -> bool:
        return self.df.iloc[index]['is_poisoned']

    def generate_spike_values(self, n: int, field: str, clean_df: pd.DataFrame) -> np.ndarray:
        low, high = clean_df[field].quantile([0.001, 0.999])
        std = clean_df[field].std()
        factor = self.rng.uniform(2, 10, size=n)

        if field in ['timedelta', 'price_range', 'log_amount']:
            return high + factor * std
        else:
            sign = self.rng.choice([-1, 1], size=n)
            return np.where(sign == 1, high, low) + sign * factor * std


    def inject_spikes(self, n: int, field: str):
        if field not in self.available_fields:
            raise ValueError(f'[inject_spikes] Field "{field}" does not exist or not available!')

        clean_df = self.df[self.df['is_poisoned'] == False]

        if len(clean_df) < n:
            raise ValueError(f'[inject_spikes] There is not enough clean rows to poison, n = {n}, clean_rows = {len(clean_df)}')

        target_rows = self.rng.choice(clean_df.index, size=n, replace=False)
        old_values = self.df.loc[target_rows, field]
        new_values = self.generate_spike_values(n, field, clean_df)
        deltas = new_values - old_values

        self.df.loc[target_rows, field] = new_values
        self.df.loc[target_rows, 'is_poisoned'] = True
        self.df.loc[target_rows, 'anomaly_type'] = 'single_spike'

        anomaly_metas: list[str] = []
        for old_value, new_value, delta in zip(old_values, new_values, deltas):
            anomaly_metas.append(
                json.dumps(
                    {
                        'op': 'single_spike',
                        'changes': {
                            field: {
                                'old': round(float(old_value), 6),
                                'new': round(float(new_value), 6),
                                'delta': round(float(delta), 6)
                            }
                        }
                    }
                )
            )

        self.df.loc[target_rows, 'anomaly_meta'] = anomaly_metas

        self.save_df()


injector = Injector()
injector.inject_spikes(6, 'log_price_return')


'''
	dict_ = {  
    'op': 'single_spike | correlation_break | garbage | regime_shift',  
    'changes': {  
        'log_amount': {'old': 4.20, 'new': 6.20, 'delta': 2.0},  
        'log_total_qty': {'old': -1.10, 'new': 1.40, 'delta': 2.5}  
    }, # for correlation_break  
    "changes": { 
	    "log_price_return": {"old": 0.00012, "new": 0.00248, "delta": 0.00236}
	}  # for single_shift etc.}
'''




