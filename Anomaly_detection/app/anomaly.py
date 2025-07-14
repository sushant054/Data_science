import pandas as pd
import sys
import json
import math
from datetime import datetime
from scipy.stats import linregress, zscore
from influxdb_client import InfluxDBClient

# InfluxDB config
INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "secret-token"
INFLUX_ORG = "myorganisation"
INFLUX_BUCKET = "your-bucket"

# Step 1: Get orgId and clientId from command-line arguments
org_id = sys.argv[1]
client_id = sys.argv[2]

# Step 2: Query InfluxDB
client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
query_api = client.query_api()

query = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -24mo)
  |> filter(fn: (r) => r["_measurement"] == "tours")
  |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> filter(fn: (r) => r.client_id == "{client_id}" and r.organization_id == "{org_id}")
  |> keep(columns: ["_time", "client_id", "client_name", "organization_id", "organization_name", "number_of_guests", "status"])
'''

tables = query_api.query(query)

rows = []
for table in tables:
    for record in table.records:
        rows.append({
            "startDate": record.get_time(),
            "client_id": record.values.get("client_id"),
            "client_name": record.values.get("client_name"),
            "organization_id": record.values.get("organization_id"),
            "organization_name": record.values.get("organization_name"),
        })

client.close()

# Step 3: Convert to DataFrame
df = pd.DataFrame(rows)

if df.empty:
    print(json.dumps([]))
    sys.exit(0)

# Step 4: Prepare data
df['Date'] = pd.to_datetime(df['startDate'])
df['Month'] = df['Date'].dt.to_period('M').apply(lambda r: r.start_time)
plot_df = df.groupby(['organization_id', 'organization_name', 'client_id', 'client_name', 'Month']) \
            .size().reset_index(name='Trips')
plot_df = plot_df.sort_values('Month')

# Step 5: Linear regression
if len(plot_df) < 3:
    print(json.dumps([]))
    sys.exit(0)

x = range(len(plot_df))
y = plot_df['Trips'].values
slope, intercept, r, p, std_err = linregress(x, y)
start_val = y[0]
end_val = y[-1]
drop_pct = round(((start_val - end_val) / start_val) * 100, 1) if end_val < start_val else 0.0

# Step 6: Z-score drop
plot_df['Z_score'] = zscore(plot_df['Trips'])
plot_df['sudden_drop'] = plot_df['Z_score'] < -2
zscore_row = plot_df[plot_df['sudden_drop']].head(1)
zscore_month = zscore_row['Month'].values[0] if not zscore_row.empty else None
zscore_drop_pct = (
    round(((zscore_row['Trips'].shift(1) - zscore_row['Trips']) / zscore_row['Trips'].shift(1)).values[0] * 100, 1)
    if not zscore_row.empty else 0.0
)

# Step 7: Rolling max drop
plot_df['rolling_max_3'] = plot_df['Trips'].shift(1).rolling(3).max()
plot_df['drop_pct'] = (plot_df['rolling_max_3'] - plot_df['Trips']) / plot_df['rolling_max_3']
multi_drop_row = plot_df[plot_df['drop_pct'] > 0.5].head(1)
rollmax_month = multi_drop_row['Month'].values[0] if not multi_drop_row.empty else None
rollmax_drop_pct = round(multi_drop_row['drop_pct'].values[0] * 100, 1) if not multi_drop_row.empty else 0.0

# Step 8: Classification
status = "Normal ✅"
if slope < -2 and zscore_month and rollmax_month:
    status = "All Three 🔻📉⚠️"
elif slope < -2 and zscore_month:
    status = "Gradual 📉 + Sudden ⚠️"
elif slope < -2 and rollmax_month:
    status = "Gradual 📉 + Multi-step 🔻"
elif zscore_month and rollmax_month:
    status = "Sudden ⚠️ + Multi-step 🔻"
elif slope < -2:
    status = "Gradual Decline 📉"
elif zscore_month:
    status = "Sudden Drop ⚠️"
elif rollmax_month:
    status = "Multi-step Decline 🔻"

# Step 9: Output
trend = [
    {"month": m.strftime('%Y-%m-%d'), "trips": int(t)}
    for m, t in zip(plot_df['Month'], plot_df['Trips'])
]

result = {
    "organization_id": org_id,
    "organization_name": df['organization_name'].iloc[0],
    "client_id": client_id,
    "client_name": df['client_name'].iloc[0],
    "status": status,
    "overall_drop_pct": drop_pct,
    "linreg": {
        "slope": round(slope, 2),
        "drop_pct": drop_pct,
        "start_month": plot_df['Month'].iloc[0].strftime('%Y-%m-%d'),
        "end_month": plot_df['Month'].iloc[-1].strftime('%Y-%m-%d')
    },
    "zscore": {
        "month": pd.to_datetime(zscore_month).strftime('%Y-%m-%d') if zscore_month else None,
        "drop_pct": zscore_drop_pct
    },
    "rolling_max": {
        "month": pd.to_datetime(rollmax_month).strftime('%Y-%m-%d') if rollmax_month else None,
        "drop_pct": rollmax_drop_pct
    },
    "trend": trend
}

print(json.dumps([result], indent=2))
