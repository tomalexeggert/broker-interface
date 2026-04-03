import os
import json
from dotenv import load_dotenv
import bitget.bitget_api as baseApi
from bitget.exceptions import BitgetAPIException

load_dotenv()

API_KEY = os.getenv("BITGET_API_KEY")
SECRET_KEY = os.getenv("BITGET_SECRET_KEY")
PASSPHRASE = os.getenv("BITGET_PASSPHRASE")

print("API key loaded:", API_KEY is not None)
print("Secret loaded:", SECRET_KEY is not None)
print("Passphrase loaded:", PASSPHRASE is not None)

client = baseApi.BitgetApi(API_KEY, SECRET_KEY, PASSPHRASE)

try:
    params = {"productType": "usdt-futures"}
    response = client.get("/api/v2/mix/market/contracts", params)

    contracts = response["data"]

    print("Anzahl Contracts:", len(contracts))
    print("\nErste 10 Symbole:\n")

    for item in contracts[:10]:
        print({
            "symbol": item["symbol"],
            "baseCoin": item["baseCoin"],
            "quoteCoin": item["quoteCoin"],
            "minTradeNum": item["minTradeNum"],
            "maxLever": item["maxLever"],
            "symbolStatus": item["symbolStatus"]
        })

    with open("contracts_response.json", "w", encoding="utf-8") as f:
        json.dump(response, f, indent=2, ensure_ascii=False)

    print("\nResponse wurde in contracts_response.json gespeichert.")

except BitgetAPIException as e:
    print("Bitget error:", e.message)
except Exception as e:
    print("General error:", str(e))