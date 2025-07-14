from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
import subprocess
import json

app = FastAPI()

@app.get("/anomaly")
async def get_anomaly(orgId: str = Query(...), clientId: str = Query(...)):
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
        return JSONResponse(status_code=500, content={"error": "Invalid JSON output from Python script"})
