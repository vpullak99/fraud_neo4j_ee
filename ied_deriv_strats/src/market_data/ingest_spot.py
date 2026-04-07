import pandas as pd 
import yfinance as yf 

def fetch_spot_data(symbol, start, end) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    hist = ticker.history(start=start, end=end)
    hist.reset_index(inplace=True)
    hist['symbol'] = symbol
    hist = hist[['symbol', 'Date', 'Open', 'High', 'Low', 'Close', 'Volume']]
    hist.columns = ['symbol', 'date', 'open', 'high', 'low', 'close', 'volume']
    return hist 