import yfinance as yf

ticker = yf.Ticker("TSLA")

print(ticker.info["longName"])
 

for key, value in ticker.info.items():
    print(f"{key}: {value}")


print("P/E Ratio:", ticker.info.get("trailingPE"))
