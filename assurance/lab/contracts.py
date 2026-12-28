from typing import Literal

from fastapi.responses import JSONResponse

Version = Literal["v1", "v2"]
Example = Literal["success", "optional", "wrong-unit", "error"]


def contract(version: Version, example: Example):
    if example == "error":
        return JSONResponse(
            {"error": "INSUFFICIENT" if version == "v1" else "LIMIT"}, status_code=409
        )
    payload = {
        "amount": 2500,
        "unit": "dollar" if example == "wrong-unit" else "cent",
        "state": "settled" if version == "v1" else "posted",
    }
    if example == "optional":
        payload["reference"] = "demo-25"
    return payload
