import pandas as pd
from prophet import Prophet
from influxdb_client import InfluxDBClient

# InfluxDB Config
INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "secret-token"
INFLUX_ORG = "myorganisation"
INFLUX_BUCKET = "your-bucket"

def get_influx_data(orgId, clientId, window: str):
    client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
    query_api = client.query_api()

    query = f'''
    from(bucket: "{INFLUX_BUCKET}")
      |> range(start: -24mo)
      |> filter(fn: (r) => r["_measurement"] == "tours")
      |> filter(fn: (r) => r.client_id == "{clientId}" and r.organization_id == "{orgId}")
      |> filter(fn: (r) => r["_field"] == "number_of_guests")
      |> aggregateWindow(every: {window}, fn: count, createEmpty: false)
      |> yield(name: "trips")
    '''

    tables = query_api.query(query)
    client.close()

    rows = []
    for table in tables:
        for record in table.records:
            rows.append({
                "ds": record.get_time(),
                "y": record.get_value()
            })

    df = pd.DataFrame(rows)
    if df.empty:
        return None

    df["ds"] = pd.to_datetime(df["ds"]).dt.tz_localize(None)
    return df


def weekly_forecast(orgId, clientId):
    df = get_influx_data(orgId, clientId, "1w")
    if df is None:
        return {"error": "No data found for the given organization and client."}

    model = Prophet()
    model.fit(df)

    future = model.make_future_dataframe(periods=4, freq="W")
    forecast = model.predict(future)

    result = []
    last_actual = df.iloc[-1]

    for row in forecast.tail(4).itertuples():
        change = ((row.yhat - last_actual.y) / last_actual.y) * 100
        trend = "Upward 📈" if change > 0 else "Downward 📉"
        result.append({
            "forecast_week": row.ds.strftime("%Y-%m-%d"),
            "predicted_trips": round(row.yhat),
            "change_percent": round(change, 2),
            "trend": trend
        })

    return {
        "organization_id": orgId,
        "client_id": clientId,
        "weekly_results": result
    }


def monthly_forecast(orgId, clientId):
    df = get_influx_data(orgId, clientId, "1mo")
    if df is None:
        return {"error": "No data found for the given organization and client."}

    model = Prophet()
    model.fit(df)

    future = model.make_future_dataframe(periods=2, freq="M")
    forecast = model.predict(future)

    result = []
    last_actual = df.iloc[-1]

    for row in forecast.tail(2).itertuples():
        change = ((row.yhat - last_actual.y) / last_actual.y) * 100
        trend = "Upward 📈" if change > 0 else "Downward 📉"
        result.append({
            "forecast_month": row.ds.strftime("%Y-%m-%d"),
            "predicted_trips": round(row.yhat),
            "change_percent": round(change, 2),
            "trend": trend
        })

    return {
        "organization_id": orgId,
        "client_id": clientId,
        "monthly_results": result
    }
