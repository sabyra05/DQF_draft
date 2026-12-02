import influxdb_client
from pydantic import ValidationError
import pandas as pd
import numpy as np

from .pydantic_models import adapter
from .settings import settings

token = settings.INFLUXDB_TOKEN
org = settings.INFLUXDB_ORGANIZATION
url = settings.INFLUXDB_URL
bucket = settings.INFLUXDB_BUCKET
symbol = 'BTCUSDT'
minutes = int(input('Enter timedelta in minutes: '))

client = influxdb_client.InfluxDBClient(url=url, token=token, org=org)
query_api = client.query_api()

records: list[dict] = []

query = f'''
            from(bucket: "{bucket}")
            |> range(start: -{minutes}m)
            |> filter(fn: (r) => r._measurement == "tickers")
            |> filter(fn: (r) => r.symbol == "{symbol.upper()}")
            |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
        '''

df = query_api.query_data_frame(query)
df = df.drop(columns=['result', 'table', '_start', '_stop', '_measurement'])
df = df.rename(columns={'_time': 'time'})

try:
    adapter.validate_python(df.to_dict(orient="records"))
except ValidationError as e:
    print('data is not valid')


df.to_parquet('./data_files/raw_data.parquet')