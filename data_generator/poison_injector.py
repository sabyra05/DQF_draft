import json
import pandas as pd
import numpy as np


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
        self.available_correlated_pairs = [('price_range', 'log_amount'), ('price_range', 'log_total_qty'), ('log_amount', 'log_total_qty')]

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

    def is_correlate(self, fields: list[str], clean_df: pd.DataFrame):
        if len(fields) < 2:
            raise ValueError(f'[is_correlate] Amount of fields has to be more than one')

        if len(set(fields)) != len(fields):
            raise ValueError(f'[is_correlate] Duplicated fields were given')

        corr_df = clean_df[fields].corr()

        return bool(corr_df.to_numpy().min() >= 0.3)

    def generate_pair_corr_break(self, fields: list[str], clean_df: pd.DataFrame, n: int):
        coin = self.rng.choice([True, False], size=n)

        field_1 = fields[0]
        field_2 = fields[1]

        field_1_q02, field_1_q15, field_1_q85, field_1_q98 = clean_df[field_1].quantile([0.02, 0.15, 0.85, 0.98])
        field_2_q02, field_2_q15, field_2_q85, field_2_q98 = clean_df[field_2].quantile([0.02, 0.15, 0.85, 0.98])

        low_1 = self.rng.uniform(field_1_q02, field_1_q15, size=n)
        high_1 = self.rng.uniform(field_1_q85, field_1_q98, size=n)

        low_2 = self.rng.uniform(field_2_q02, field_2_q15, size=n)
        high_2 = self.rng.uniform(field_2_q85, field_2_q98, size=n)

        new_values_1 = np.where(coin, high_1, low_1)
        new_values_2 = np.where(coin, low_2, high_2)

        return new_values_1, new_values_2

    def generate_coin_mask(self, n: int, k: int):
        masks = self.rng.choice([True, False], size=(n, k))

        only_true = masks.all(axis=1)
        only_false = ~masks.any(axis=1)

        not_valid_rows = np.where(only_true | only_false)[0]
        random_columns = self.rng.integers(0, k, size=len(not_valid_rows))

        masks[not_valid_rows, random_columns] = ~masks[not_valid_rows, random_columns]

        return masks

    def inject_correlation_break(self, n: int, fields: list[str]):
        clean_df = self.df[self.df['is_poisoned'] == False]
        k = len(fields)

        for i in fields:
            if i not in self.available_fields:
                raise ValueError(f'[inject_correlation_break] Field "{i}" does not exist or not available!')

        if len(clean_df) < n:
            raise ValueError(f'[inject_correlation_break] There is not enough clean rows to poison, n = {n}, clean_rows = {len(clean_df)}')


        if not self.is_correlate(list(fields), clean_df):
            raise ValueError(f'[inject_correlation_break] Fields {fields} do not correlate!')

        ranks = clean_df[fields].rank(pct=True, method='first')
        ranks_mask = (ranks.mean(axis=1) > 0.75) | (ranks.mean(axis=1) < 0.25)
        candidates = clean_df[ranks_mask]

        target_rows = self.rng.choice(candidates.index, size=n, replace=False)

        masks = self.generate_coin_mask(n, k)

        changes_by_field = {}

        for col_idx, field in enumerate(fields):
            coin_mask = masks[:, col_idx]

            u = ranks.loc[target_rows, field].to_numpy()

            u_new = np.where(coin_mask, 1-u, u)

            new_values = np.quantile(clean_df[field], u_new)

            old_values = self.df.loc[target_rows, field].to_numpy().copy()

            deltas = new_values - old_values

            self.df.loc[target_rows, field] = new_values

            changes_by_field.update({
                field: {
                    'old_values': old_values,
                    'new_values': new_values,
                    'deltas': deltas
                }
            })

        self.df.loc[target_rows, 'is_poisoned'] = True
        self.df.loc[target_rows, 'anomaly_type'] = 'correlation_break'

        anomaly_metas = []

        for i in range(n):
            changes = {}
            for field, value in changes_by_field.items():
                changes.update({
                    field: {
                        'old': round(float(value['old_values'][i]), 6),
                        'new': round(float(value['new_values'][i]), 6),
                        'delta': round(float(value['deltas'][i]), 6)
                    }
                })

            anomaly_meta = json.dumps({'op': 'correlation_break', 'changes': changes})
            anomaly_metas.append(anomaly_meta)

        self.df.loc[target_rows, 'anomaly_meta'] = anomaly_metas
        self.df.to_parquet('./data_files/poisoned_data.parquet')


    def generate_garbage_masks(self, n: int, fields: list[str]):
        # 0 = no changes, 1 = nan, 2 = inf, 3 = -inf
        k = len(fields)
        masks = self.rng.choice([0, 1, 2, 3], size=(n, k), p=[0.7, 0.1, 0.1, 0.1])

        not_valid_rows = np.where((masks == 0).all(axis=1))[0]
        random_columns = self.rng.integers(0, k, size=len(not_valid_rows))

        masks[not_valid_rows, random_columns] = self.rng.choice([1, 2, 3], size=(len(not_valid_rows)))

        return masks

    def inject_garbage(self, n: int, fields: list[str]):
        clean_df = self.df[self.df['is_poisoned'] == False]

        if len(fields) < 1:
            raise ValueError(f'[inject_garbage] At least 1 field should be passed!')

        for i in fields:
            if i not in self.available_fields:
                raise ValueError(f'[inject_garbage] Field "{i}" does not exist or not available!')

        if len(clean_df) < n:
            raise ValueError(
                f'[inject_garbage] There is not enough clean rows to poison, n = {n}, clean_rows = {len(clean_df)}')

        target_rows = self.rng.choice(clean_df.index, size=n, replace=False)
        masks = self.generate_garbage_masks(n, fields)

        changes_by_field = {}

        for col_idx, field in enumerate(fields):
            garbage_masks = masks[:, col_idx]
            old_values = clean_df.loc[target_rows, field].to_numpy(dtype=float).copy()
            new_values = old_values.copy()

            new_values[garbage_masks == 1] = np.nan
            new_values[garbage_masks == 2] = np.inf
            new_values[garbage_masks == 3] = -np.inf

            self.df.loc[target_rows, field] = new_values

            changes_by_field.update({
                field: {
                    'old_values': old_values,
                    'new_values': new_values,
                    'mask': garbage_masks,
                    'deltas': None
                }
            })

        self.df.loc[target_rows, 'is_poisoned'] = True
        self.df.loc[target_rows, 'anomaly_type'] = 'garbage'

        anomaly_metas = []

        for i in range(n):
            changes = {}
            for field, value in changes_by_field.items():

                if value.get('mask')[i] == 0:
                    continue

                else:
                    changes.update({
                        field: {
                            'old': round(float(value['old_values'][i]), 6),
                            'new': str(value['new_values'][i]),
                            'delta': None
                        }
                    })

            anomaly_meta = json.dumps({'op': 'garbage', 'changes': changes})
            anomaly_metas.append(anomaly_meta)

        self.df.loc[target_rows, 'anomaly_meta'] = anomaly_metas
        self.df.to_parquet('./data_files/poisoned_data.parquet')

    def inject_regime_shift(self, fields: list[str], start_pct: int, factor: float = None):
        if start_pct <= 0 or start_pct >= 100:
            raise ValueError(f'[inject_regime_shift] Start index has to be in a range between 0 and 100!')

        if len(fields) < 1:
            raise ValueError(f'[inject_regime_shift] At least 1 field should be passed!')

        for i in fields:
            if i not in self.available_fields:
                raise ValueError(f'[inject_regime_shift] Field "{i}" does not exist or not available!')

        if self.df['is_poisoned'].any():
            raise ValueError(f'[inject_regime_shift] Already poisoned data can not shift regime!')

        start_idx = int(start_pct / 100 * len(self.df))
        target_df = self.df.iloc[start_idx:]

        has_non_negative = bool(set(fields) & {'timedelta', 'price_range', 'log_amount'})

        if has_non_negative and factor is not None and factor < 0:
            raise ValueError('[inject_regime_shift] Fields ["timedelta", "price_range", "log_amount"] can not have negative factor!')

        if factor is None:
            if has_non_negative:
                factor = self.rng.uniform(3, 5)
            else:
                factor = self.rng.choice([1, -1]) * self.rng.uniform(3, 5)

        changes_by_field = {}

        for i in fields:
            std = self.df.iloc[:start_idx][i].std()
            old_values = target_df[i].to_numpy(dtype="float64").copy()
            new_values = old_values.copy() + factor * std

            self.df.loc[target_df.index, i] = new_values

            changes_by_field.update({
                i: {
                    'delta': round(float(factor * std), 6),
                    'factor': round(float(factor), 6),
                    'std': round(float(std), 6),
                    'start_idx': start_idx
                }
            })


        self.df.loc[target_df.index, 'anomaly_meta'] = json.dumps({
            'op': 'regime_shift',
            'changes': changes_by_field
        })
        self.df.loc[target_df.index, 'is_poisoned'] = True
        self.df.loc[target_df.index, 'anomaly_type'] = 'regime_shift'
        self.df.to_parquet('./data_files/poisoned_data.parquet')










injector = Injector()
# injector.inject_correlation_break(6, fields=['price_range', 'log_price_return', 'log_total_qty'])
injector.inject_correlation_break(15000, fields=['log_amount', 'log_total_qty'])
# injector.inject_garbage(15000, fields=['log_amount', 'log_total_qty', 'price_range', 'log_price_return'])
# injector.inject_regime_shift(fields=['log_amount', 'log_total_qty', 'price_range', 'log_price_return'], start_pct=33, factor=8)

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




