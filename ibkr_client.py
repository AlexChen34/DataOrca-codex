"""IBKR TWS API Client — Stock & Options Data
Uses ib_insync library (pip install ib_insync).
Requires: TWS running with API enabled on localhost:7497
Docs: https://www.interactivebrokers.com/campus/ibkr-api-page/twsapi-doc/
"""

IB_AVAILABLE = False
_ib = None

import asyncio

try:
    from ib_insync import *
    IB_AVAILABLE = True
except ImportError:
    pass

def _ensure_event_loop():
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

def connect(host='127.0.0.1', port=7497, clientId=10):
    """Connect to TWS/IB Gateway. Returns IB instance or None."""
    global _ib
    if not IB_AVAILABLE:
        return None
    try:
        if _ib and _ib.isConnected():
            return _ib
        _ensure_event_loop()
        _ib = IB()
        _ib.connect(host, port, clientId=clientId, timeout=10)
        return _ib
    except Exception:
        return None

def disconnect():
    global _ib
    if _ib and _ib.isConnected():
        _ib.disconnect()
    _ib = None

def get_session():
    """Check if TWS is connected and authenticated."""
    ib = connect()
    return ib is not None and ib.isConnected()

def get_stock_contract(symbol, exchange='SMART', currency='USD'):
    """Create a stock contract."""
    return Stock(symbol, exchange, currency)

def get_option_contract(symbol, expiry, strike, right, exchange='SMART', currency='USD'):
    """Create an option contract. right='C' or 'P'"""
    return Option(symbol, expiry, strike, right, exchange, currency=currency)

def get_historical_bars(contract, duration='10 Y', barSize='1 day', whatToShow='TRADES'):
    """Get historical OHLCV bars.
    duration: '1 D', '1 W', '1 M', '1 Y', '10 Y'
    barSize: '1 min', '5 mins', '1 hour', '1 day', '1 week'
    """
    ib = connect()
    if not ib:
        return {'available': False, 'message': 'TWS not connected'}
    try:
        bars = ib.reqHistoricalData(
            contract, endDateTime='', durationStr=duration,
            barSizeSetting=barSize, whatToShow=whatToShow,
            useRTH=True, formatDate=1
        )
        data = [{'date': str(b.date), 'open': b.open, 'high': b.high,
                 'low': b.low, 'close': b.close, 'volume': b.volume} for b in bars]
        return {'available': True, 'data': data, 'count': len(data)}
    except Exception as e:
        return {'available': False, 'message': str(e)}

def get_option_chain_data(symbol, exchange='SMART'):
    """Get full option chain for a stock."""
    ib = connect()
    if not ib:
        return {'available': False, 'message': 'TWS not connected'}
    try:
        contract = Stock(symbol, exchange, 'USD')
        ib.qualifyContracts(contract)

        # Request option chain
        chains = ib.reqSecDefOptParams(
            contract.symbol, '', contract.secType, contract.conId)

        all_chains = []
        for chain in chains[:5]:  # limit to first 5 expirations
            exp = chain.expirations[0] if chain.expirations else ''
            strikes = chain.strikes
            calls = [{'strike': s, 'expiry': exp, 'right': 'C'} for s in strikes[:20]]
            puts = [{'strike': s, 'expiry': exp, 'right': 'P'} for s in strikes[:20]]
            all_chains.append({'expiry': exp, 'calls': calls, 'puts': puts})

        return {'available': True, 'ticker': symbol, 'chains': all_chains}
    except Exception as e:
        return {'available': False, 'message': str(e)}

def get_market_price(contract):
    """Get current market price for a contract."""
    ib = connect()
    if not ib:
        return None
    try:
        ticker = ib.reqMktData(contract, '', False, False)
        ib.sleep(1)
        price = ticker.last if ticker.last and ticker.last > 0 else ticker.close
        ib.cancelMktData(contract)
        return price if price and price > 0 else None
    except Exception:
        return None

def get_account_summary():
    """Get account value, cash, margin."""
    ib = connect()
    if not ib:
        return {}
    try:
        summary = ib.accountSummary()
        return {s.tag: s.value for s in summary}
    except Exception:
        return {}

def get_positions_list():
    """Get current positions."""
    ib = connect()
    if not ib:
        return []
    try:
        positions = ib.positions()
        return [{'symbol': p.contract.symbol, 'shares': p.position,
                 'avgCost': p.avgCost, 'marketPrice': p.contract.lastPrice if hasattr(p.contract, 'lastPrice') else 0}
                for p in positions]
    except Exception:
        return []

def place_order(contract, action, quantity, orderType='MKT'):
    """Place an order. action='BUY' or 'SELL'."""
    ib = connect()
    if not ib:
        return {'error': 'TWS not connected'}
    try:
        if not hasattr(contract, 'conId') or not contract.conId:
            ib.qualifyContracts(contract)
        order = MarketOrder(action, quantity) if orderType == 'MKT' else LimitOrder(action, quantity, 0)
        trade = ib.placeOrder(contract, order)
        ib.sleep(1)
        return {'orderId': trade.order.orderId, 'status': trade.orderStatus.status}
    except Exception as e:
        return {'error': str(e)}
