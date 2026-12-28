from copy import deepcopy
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .observe import observed_settle
from .settlement import settle


class Payment(BaseModel):
    amount: int = Field(gt=0, le=10000000, strict=True)


def create_bank(provider=settle):
    api = FastAPI(title="Northstar sandbox")
    accounts = {}
    lock = Lock()

    def lookup(account):
        if account not in accounts:
            raise HTTPException(404, "Account not found")
        return accounts[account]

    @api.post("/accounts")
    def create():
        key = str(uuid4())
        accounts[key] = {"id": key, "balance": 100000, "debits": [], "transfers": {}}
        return deepcopy(accounts[key])

    @api.get("/accounts/{account}")
    def read(account: str):
        with lock:
            return deepcopy(lookup(account))

    @api.post("/accounts/{account}/payments")
    def pay(account: str, body: Payment):
        with lock:
            key = str(uuid4())
            row = {"id": key, "amount": body.amount, "state": "pending", "attempts": 0}
            lookup(account)["transfers"][key] = row
            return row.copy()

    @api.post("/accounts/{account}/payments/{payment}/settle")
    def submit(
        account: str,
        payment: str,
        request: Request,
        response: Response,
        timeout: bool = False,
    ):
        with lock:
            wallet = lookup(account)
            if payment not in wallet["transfers"]:
                raise HTTPException(404, "Payment not found")
            if provider is settle and request.headers.get("x-ri-observe") == "1":
                return observed_settle(
                    wallet, wallet["transfers"][payment], timeout, response
                ).copy()
            return provider(wallet, wallet["transfers"][payment], timeout).copy()

    return api


api = create_bank()
