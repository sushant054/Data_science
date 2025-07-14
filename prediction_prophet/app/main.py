from fastapi import FastAPI, Query
from app.predict import weekly_forecast, monthly_forecast

app = FastAPI()

@app.get("/predict-weekly")
def predict_weekly(orgId: str = Query(...), clientId: str = Query(...)):
    return weekly_forecast(orgId, clientId)

@app.get("/predict-monthly")
def predict_monthly(orgId: str = Query(...), clientId: str = Query(...)):
    return monthly_forecast(orgId, clientId)
