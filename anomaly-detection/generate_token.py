import jwt
import datetime
import os

JWT_TOKEN_SECRET = os.getenv("JWT_TOKEN_SECRET", "12345")

payload = {
    "iss": "service-a",
    "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=30)
}

token = jwt.encode(payload, JWT_TOKEN_SECRET, algorithm="HS256")
print(token)