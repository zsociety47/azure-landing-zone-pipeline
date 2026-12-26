"""Queue trigger lowers stock. Daily timer sends the restock email."""
import logging
import os

import azure.functions as func
from azure.identity import ManagedIdentityCredential, get_bearer_token_provider
from openai import OpenAI

from db import SqlStore
from stock import SaleError, apply_sale, env, parse_sale, post_logic_app, restock_email

app = func.FunctionApp()
STORE = SqlStore()


@app.service_bus_queue_trigger(
    arg_name="msg",
    queue_name="%SALES_QUEUE%",
    connection="ServiceBusConnection",
)
def stock_sale(msg: func.ServiceBusMessage) -> None:
    sale_id, product_id, quantity = parse_sale(msg.get_body())
    result = apply_sale(STORE, sale_id, product_id, quantity)
    logging.info("INVENTORY_SALE %s %s", sale_id, result)


def ask_model(products, sales):
    endpoint = os.environ.get("OPENAI_ENDPOINT", "").strip()
    deployment = os.environ.get("OPENAI_DEPLOYMENT", "").strip()
    client_id = os.environ.get("SQL_IDENTITY_CLIENT_ID", "").strip()
    if not endpoint or not deployment or not client_id:
        return None
    try:
        token_provider = get_bearer_token_provider(
            ManagedIdentityCredential(client_id=client_id),
            "https://ai.azure.com/.default",
        )
        client = OpenAI(
            base_url=endpoint.rstrip("/") + "/openai/v1/",
            api_key=token_provider,
        )
        below = [item for item in products if item["stock"] < item["minimum"]]
        response = client.chat.completions.create(
            model=deployment,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Write two short sentences of restock advice. "
                        "Use only the numbers given. Invent nothing."
                    ),
                },
                {
                    "role": "user",
                    "content": "products=%s sales_count=%s below=%s"
                    % (products, len(sales), below),
                },
            ],
        )
        return (response.choices[0].message.content or "").strip() or None
    except Exception:
        logging.exception("restock model call failed")
        return None


@app.timer_trigger(schedule="0 0 13 * * *", arg_name="timer", run_on_startup=False)
def restock_email_daily(timer: func.TimerRequest) -> None:
    products = STORE.list_products()
    sales = STORE.sales_last_30_days()
    advice = ask_model(products, sales)
    payload = restock_email(products, sales, advice)
    post_logic_app(env("LOGIC_APP_CALLBACK_URL"), payload)
    logging.info("INVENTORY_RESTOCK sent")
