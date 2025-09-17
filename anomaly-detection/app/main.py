from fastapi import FastAPI, Request, HTTPException, Depends, Query, status
from fastapi.responses import JSONResponse
import subprocess
import json
import os
import jwt
from dotenv import load_dotenv
from influxdb_client import InfluxDBClient

from app.prediction import getWeeklyForecast, getMonthlyForecast

load_dotenv()
JWT_TOKEN_SECRET = os.getenv("JWT_TOKEN_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
INFLUX_URL = os.getenv("INFLUX_URL")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN")
INFLUX_ORG = os.getenv("INFLUX_ORG")

app = FastAPI()

# JWT Verification
def verifyJwt(request: Request):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, JWT_TOKEN_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

@app.get("/anomaly")
async def getAnomaly(
    orgId: str = Query(...),
    clientId: str = Query(...),
    _: dict = Depends(verifyJwt)
):
    try:
        result = subprocess.run(
            ["python3", "app/anomaly.py", orgId, clientId],
            capture_output=True,
            text=True,
            check=True
        )
        output = json.loads(result.stdout)
        return JSONResponse(content=output)
    except subprocess.CalledProcessError as e:
        return JSONResponse(status_code=500, content={"error": "Script failed", "details": e.stderr})
    except json.JSONDecodeError:
        return JSONResponse(status_code=500, content={"error": "Invalid JSON output from script"})

@app.get("/predict-weekly")
def predictWeeklyForecast(
    orgId: str = Query(...),
    clientId: str = Query(...),
    _: dict = Depends(verifyJwt)
):
    return getWeeklyForecast(orgId, clientId)

@app.get("/predict-monthly")
def predictMonthlyForecast(
    orgId: str = Query(...),
    clientId: str = Query(...),
    _: dict = Depends(verifyJwt)
):
    return getMonthlyForecast(orgId, clientId)

# InfluxDB Check Endpoint
@app.get("/health/influxdb")
def checkInfluxdbConnection():
    try:
        client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
        health = client.ping()
        client.close()

        if health:
            return {"status": "ok", "message": "Connected to InfluxDB successfully"}
        else:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "fail", "message": "InfluxDB not responding"}
            )

    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"status": "error", "message": "InfluxDB connection failed", "details": str(e)}
        )
