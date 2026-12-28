from fastapi import FastAPI

api = FastAPI(title="Parcel desk")


@api.get("/quote")
def quote(grams: int):
    return {"cents": 0 if grams <= 500 else 450}
