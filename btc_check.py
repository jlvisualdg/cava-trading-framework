import yfinance as yf
t    = yf.Ticker("BTC-USD")
hist = t.history(period="1d", interval="5m")
if not hist.empty:
    price  = float(hist["Close"].iloc[-1])
    change = float(hist["Close"].iloc[-1] - hist["Open"].iloc[0])
    pct    = change / float(hist["Open"].iloc[0]) * 100
    print(f"BTC-USD  ${price:,.2f}  ({'+' if change>=0 else ''}{change:,.0f}  {pct:+.2f}% today)")
