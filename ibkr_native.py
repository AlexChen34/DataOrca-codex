"""IBKR TWS Native API Client
Direct wrapper around ibapi (the official TWS API).
Requires: TWS API installed at D:/TWS API/source/pythonclient
          TWS running with API enabled on localhost:7497
Usage:   python ibkr_native.py  (standalone test)
"""

import sys
sys.path.insert(0, r'D:\TWS API\source\pythonclient')

import threading
import time

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order


class IBKRApp(EWrapper, EClient):
    """Event-driven TWS client. Overrides EWrapper methods to capture data."""

    def __init__(self):
        EClient.__init__(self, self)
        self._connected = False
        self._req_id = 0

        self._contract_details = []
        self._contract_done = threading.Event()

        self._hist_data = []
        self._hist_done = threading.Event()
        self._hist_error = None

        self._opt_chains = []
        self._opt_done = threading.Event()

        self._mkt_price = None
        self._mkt_done = threading.Event()

        self._account_values = {}
        self._account_done = threading.Event()

        self._positions = []
        self._positions_done = threading.Event()

        self._order_status = None
        self._order_done = threading.Event()

        # ── per-reqId batch market data ──────────────────────────
        self._opt_mkt = {}
        self._opt_mkt_done = {}

    # ── connection ──────────────────────────────────────────────

    def error(self, reqId, errorTime, errorCode, errorString, advancedOrderRejectJson=''):
        if errorCode in (2104, 2106, 2158, 2170):
            return
        print(f"[IBKR] Error reqId={reqId} code={errorCode}: {errorString}")

    def connectAck(self):
        self._connected = True
        print("[IBKR] Connected to TWS")

    def connectionClosed(self):
        self._connected = False
        print("[IBKR] Connection closed")

    def next_req_id(self):
        self._req_id += 1
        return self._req_id

    def nextValidId(self, orderId):
        self._req_id = orderId
        print(f"[IBKR] Next valid order ID: {orderId}")

    # ── contract details ────────────────────────────────────────

    def contractDetails(self, reqId, contractDetails):
        self._contract_details.append(contractDetails)

    def contractDetailsEnd(self, reqId):
        self._contract_done.set()

    # ── historical data ─────────────────────────────────────────

    def historicalData(self, reqId, bar):
        self._hist_data.append({
            'date': bar.date,
            'open': bar.open,
            'high': bar.high,
            'low': bar.low,
            'close': bar.close,
            'volume': bar.volume,
        })

    def historicalDataEnd(self, reqId, start, end):
        self._hist_done.set()

    def historicalDataUpdate(self, reqId, bar):
        pass

    # ── option chain ────────────────────────────────────────────

    def securityDefinitionOptionParameter(self, reqId, exchange, underlyingConId,
                                          tradingClass, multiplier,
                                          expirations, strikes):
        self._opt_chains.append({
            'exchange': exchange,
            'underlyingConId': underlyingConId,
            'tradingClass': tradingClass,
            'multiplier': multiplier,
            'expirations': list(expirations) if expirations else [],
            'strikes': list(strikes) if strikes else [],
        })

    def securityDefinitionOptionParameterEnd(self, reqId):
        self._opt_done.set()

    # ── market data ──────────────────────────────────────────────

    def tickPrice(self, reqId, tickType, price, attrib):
        # backward compat: single-request mode
        if tickType in (1, 2, 4, 6, 9, 68, 69):
            self._mkt_price = price
            self._mkt_done.set()
        # per-reqId batch mode
        if reqId not in self._opt_mkt:
            self._opt_mkt[reqId] = {}
        if tickType == 1:
            self._opt_mkt[reqId]['bid'] = price
        elif tickType == 2:
            self._opt_mkt[reqId]['ask'] = price
        elif tickType == 4:
            self._opt_mkt[reqId]['last'] = price
        elif tickType == 9:
            self._opt_mkt[reqId]['close'] = price

    def tickSize(self, reqId, tickType, size):
        if reqId not in self._opt_mkt:
            self._opt_mkt[reqId] = {}
        if tickType == 8:
            self._opt_mkt[reqId]['volume'] = size
        elif tickType == 0:
            self._opt_mkt[reqId]['bidSize'] = size
        elif tickType == 3:
            self._opt_mkt[reqId]['askSize'] = size

    def tickSnapshotEnd(self, reqId):
        self._mkt_done.set()
        if reqId in self._opt_mkt_done:
            self._opt_mkt_done[reqId].set()

    def tickOptionComputation(self, reqId, tickType, tickAttrib,
                              impliedVol, delta, optPrice, pvDividend,
                              gamma, vega, theta, undPrice):
        if reqId not in self._opt_mkt:
            self._opt_mkt[reqId] = {}
        if 'greeks' not in self._opt_mkt[reqId]:
            self._opt_mkt[reqId]['greeks'] = {}
        self._opt_mkt[reqId]['greeks'][tickType] = {
            'impliedVol': impliedVol,
            'delta': delta,
            'optPrice': optPrice,
            'gamma': gamma,
            'vega': vega,
            'theta': theta,
            'undPrice': undPrice,
        }
        # Signal completion for calculateOptionPrice requests
        if reqId in self._opt_mkt_done:
            self._opt_mkt_done[reqId].set()

    # ── account summary ──────────────────────────────────────────

    def accountSummary(self, reqId, account, tag, value, currency):
        self._account_values[tag] = value

    def accountSummaryEnd(self, reqId):
        self._account_done.set()

    # ── positions ────────────────────────────────────────────────

    def position(self, account, contract, position, avgCost):
        self._positions.append({
            'account': account,
            'symbol': contract.symbol,
            'secType': contract.secType,
            'exchange': contract.exchange,
            'position': position,
            'avgCost': avgCost,
        })

    def positionEnd(self):
        self._positions_done.set()

    # ── orders ───────────────────────────────────────────────────

    def openOrder(self, orderId, contract, order, orderState):
        pass

    def orderStatus(self, orderId, status, filled, remaining, avgFillPrice,
                    permId, parentId, lastFillPrice, clientId, whyHeld, mktCapPrice):
        self._order_status = {
            'orderId': orderId,
            'status': status,
            'filled': filled,
            'remaining': remaining,
            'avgFillPrice': avgFillPrice,
        }
        self._order_done.set()


# ── module-level singleton ──────────────────────────────────────

_app = None
_thread = None
_lock = threading.Lock()


def _run_loop(app):
    """Run the TWS message loop in a background thread."""
    app.run()


def connect(host='127.0.0.1', port=7497, clientId=1, timeout=8):
    """Connect to TWS. Starts message loop in a background thread. Returns IBKRApp or None."""
    global _app, _thread

    with _lock:
        if _app is not None and _app._connected and _app.isConnected():
            return _app

        # Clean up old disconnected app
        if _app is not None:
            try:
                _app.disconnect()
            except Exception:
                pass
            _app = None

        app = IBKRApp()
        app.connect(host, port, clientId)

        _thread = threading.Thread(target=_run_loop, args=(app,), daemon=True)
        _thread.start()

        # Wait for full handshake: connectAck + serverVersion set
        waited = 0
        while not app._connected and waited < timeout:
            time.sleep(0.5)
            waited += 0.5

        if not app._connected:
            app.disconnect()
            _thread = None
            return None

        # Wait for server version negotiation to complete
        while app.serverVersion() is None and waited < timeout + 2:
            time.sleep(0.5)
            waited += 0.5

        _app = app
        return _app


def disconnect():
    """Disconnect from TWS."""
    global _app, _thread
    with _lock:
        if _app:
            _app.disconnect()
            _app = None
        _thread = None


def is_connected():
    return _app is not None and _app._connected


def get_historical_bars(symbol, duration='10 Y', barSize='1 day', timeout=30):
    """Fetch historical OHLCV bars. Returns dict with 'available', 'data', 'count'."""
    app = connect()
    if not app:
        return {'available': False, 'message': 'TWS not connected'}

    contract = Contract()
    contract.symbol = symbol
    contract.secType = 'STK'
    contract.exchange = 'SMART'
    contract.currency = 'USD'

    app._hist_data = []
    app._hist_done.clear()
    app._hist_error = None

    req_id = app.next_req_id()
    app.reqHistoricalData(
        req_id, contract, '', duration, barSize,
        'TRADES', 1, 1, False, []
    )

    if not app._hist_done.wait(timeout):
        app.cancelHistoricalData(req_id)
        return {'available': False, 'message': 'Historical data request timed out'}

    return {'available': True, 'data': app._hist_data, 'count': len(app._hist_data)}


def get_option_chain(symbol, timeout=15):
    """Fetch option chain parameters (expirations & strikes).
    Uses a fresh connection with minimal callbacks to avoid state issues."""
    import random

    class _ChainApp(EWrapper, EClient):
        def __init__(self):
            EClient.__init__(self, self)
            self.cd_done = threading.Event()
            self.opt_done = threading.Event()
            self.cd_list = []
            self.opts = []
            self._connected = False
            self._sv = None

        def error(self, reqId, errorTime, errorCode, errorString, advancedOrderRejectJson=''):
            pass

        def connectAck(self):
            self._connected = True

        def connectionClosed(self):
            self._connected = False

        def nextValidId(self, orderId):
            pass

        def contractDetails(self, reqId, contractDetails):
            self.cd_list.append(contractDetails)

        def contractDetailsEnd(self, reqId):
            self.cd_done.set()

        def securityDefinitionOptionParameter(self, reqId, exchange, underlyingConId,
                                              tradingClass, multiplier, expirations, strikes):
            self.opts.append({
                'exchange': exchange, 'underlyingConId': underlyingConId,
                'tradingClass': tradingClass, 'multiplier': multiplier,
                'expirations': list(expirations) if expirations else [],
                'strikes': list(strikes) if strikes else [],
            })

        def securityDefinitionOptionParameterEnd(self, reqId):
            self.opt_done.set()

    app = _ChainApp()
    app.connect('127.0.0.1', 7497, random.randint(100, 9999))
    t = threading.Thread(target=app.run, daemon=True)
    t.start()
    time.sleep(2)

    if not app._connected:
        app.disconnect()
        return {'available': False, 'message': 'TWS not connected'}

    # Resolve stock contract to get conId
    contract = Contract()
    contract.symbol = symbol
    contract.secType = 'STK'
    contract.exchange = 'SMART'
    contract.currency = 'USD'

    app.cd_list = []
    app.cd_done.clear()

    app.reqContractDetails(1, contract)

    if not app.cd_done.wait(timeout):
        app.disconnect()
        return {'available': False, 'message': 'Contract details request timed out'}

    con_id = app.cd_list[0].contract.conId if app.cd_list else 0

    app.opts = []
    app.opt_done.clear()

    app.reqSecDefOptParams(2, symbol, '', 'STK', con_id)

    if not app.opt_done.wait(timeout):
        app.disconnect()
        return {'available': False, 'message': 'Option chain request timed out'}

    result = {'available': True, 'ticker': symbol, 'chains': app.opts}
    app.disconnect()
    return result


def get_option_chain_data(symbol, timeout=25):
    """Fetch option chain in same format as ibkr_client for UI compatibility.
    Returns {available, ticker, chains: [{expiry, calls, puts}]}.
    """
    result = get_option_chain(symbol, timeout)
    if not result.get('available'):
        return result

    chains_out = []
    for ch in result['chains'][:5]:
        for exp in ch.get('expirations', [])[:3]:
            strikes = ch.get('strikes', [])[:20]
            calls = [{'strike': s, 'expiry': exp, 'right': 'C'} for s in strikes]
            puts = [{'strike': s, 'expiry': exp, 'right': 'P'} for s in strikes]
            chains_out.append({'expiry': exp, 'calls': calls, 'puts': puts})

    return {'available': True, 'ticker': symbol, 'chains': chains_out}


def get_option_market_batch(symbol, contracts_in, timeout=30):
    """Fetch snapshot market data (prices + Greeks) for multiple option contracts.

    Args:
        symbol: underlying ticker
        contracts_in: list of {'strike': float, 'expiry': str, 'right': 'C'|'P'}
        timeout: max seconds to wait

    Returns:
        list of dicts: strike, expiry, right, bid, ask, last, volume,
                       delta, gamma, vega, theta, impliedVol
    """
    app = connect()
    if not app:
        return [{'error': 'TWS not connected'} for _ in contracts_in]

    app._opt_mkt = {}
    app._opt_mkt_done = {}
    req_ids = []

    for ctr in contracts_in:
        contract = Contract()
        contract.symbol = symbol
        contract.secType = 'OPT'
        contract.exchange = 'SMART'
        contract.currency = 'USD'
        contract.lastTradeDateOrContractMonth = ctr['expiry']
        contract.strike = float(ctr['strike'])
        contract.right = ctr['right']
        contract.multiplier = '100'

        req_id = app.next_req_id()
        app._opt_mkt_done[req_id] = threading.Event()
        req_ids.append((req_id, ctr))
        app.reqMktData(req_id, contract, '', True, False, [])

    deadline = time.time() + timeout
    for req_id, _ in req_ids:
        remaining = deadline - time.time()
        if remaining > 0:
            app._opt_mkt_done[req_id].wait(remaining)
        app.cancelMktData(req_id)

    results = []
    for req_id, ctr in req_ids:
        mkt = app._opt_mkt.get(req_id, {})
        greeks_raw = mkt.get('greeks', {})
        greeks = greeks_raw.get(13) or greeks_raw.get(12) or greeks_raw.get(10) or {}

        results.append({
            'strike': ctr['strike'],
            'expiry': ctr['expiry'],
            'right': ctr['right'],
            'bid': mkt.get('bid'),
            'ask': mkt.get('ask'),
            'last': mkt.get('last'),
            'volume': mkt.get('volume'),
            'delta': greeks.get('delta'),
            'gamma': greeks.get('gamma'),
            'vega': greeks.get('vega'),
            'theta': greeks.get('theta'),
            'impliedVol': greeks.get('impliedVol'),
            'model': False,
        })

    return results


def get_option_model_batch(symbol, contracts_in, und_price, volatility=0.25, timeout=45):
    """Calculate theoretical option prices + Greeks for multiple contracts.
    Uses IBKR's calculateOptionPrice (no market data subscription needed).
    Uses a minimal fresh connection per call to avoid state issues.
    """
    if not contracts_in:
        return []

    import random

    class _ModelApp(EWrapper, EClient):
        def __init__(self):
            EClient.__init__(self, self)
            self._connected = False
            self.results = {}
            self.events = {}
            self._next_id = 0

        def error(self, reqId, errorTime, errorCode, errorString, advancedOrderRejectJson=''):
            if reqId > 0 and reqId in self.events:
                self.events[reqId].set()

        def connectAck(self):
            self._connected = True

        def connectionClosed(self):
            self._connected = False

        def nextValidId(self, orderId):
            self._next_id = orderId

        def tickOptionComputation(self, reqId, tickType, tickAttrib,
                                  impliedVol, delta, optPrice, pvDividend,
                                  gamma, vega, theta, undPrice):
            if reqId not in self.results:
                self.results[reqId] = {}
            if 'greeks' not in self.results[reqId]:
                self.results[reqId]['greeks'] = {}
            self.results[reqId]['greeks'][tickType] = {
                'delta': delta, 'gamma': gamma, 'vega': vega,
                'theta': theta, 'impliedVol': impliedVol, 'optPrice': optPrice,
            }
            if reqId in self.events:
                self.events[reqId].set()

    app = _ModelApp()
    app.connect('127.0.0.1', 7497, random.randint(500, 9999))
    t = threading.Thread(target=app.run, daemon=True)
    t.start()
    time.sleep(2)

    if not app._connected:
        app.disconnect()
        return [{'error': 'TWS not connected'} for _ in contracts_in]

    req_pairs = []
    for i, ctr in enumerate(contracts_in):
        contract = Contract()
        contract.symbol = symbol
        contract.secType = 'OPT'
        contract.exchange = 'SMART'
        contract.currency = 'USD'
        contract.lastTradeDateOrContractMonth = ctr['expiry']
        contract.strike = float(ctr['strike'])
        contract.right = ctr['right']
        contract.multiplier = '100'

        req_id = i + 1
        app.events[req_id] = threading.Event()

        strike = float(ctr['strike'])
        moneyness = abs(strike - und_price) / und_price if und_price > 0 else 0
        iv = volatility * (1.0 + moneyness)

        req_pairs.append((req_id, ctr))
        app.calculateOptionPrice(req_id, contract, iv, und_price, [])

    deadline = time.time() + timeout
    for req_id, _ in req_pairs:
        remaining = deadline - time.time()
        if remaining > 0:
            app.events[req_id].wait(remaining)

    results = []
    for req_id, ctr in req_pairs:
        mkt = app.results.get(req_id, {})
        greeks_raw = mkt.get('greeks', {})
        greeks = greeks_raw.get(53) or greeks_raw.get(64) or \
                 greeks_raw.get(10) or greeks_raw.get(11) or greeks_raw.get(12) or {}

        price = greeks.get('optPrice')
        results.append({
            'strike': ctr['strike'],
            'expiry': ctr['expiry'],
            'right': ctr['right'],
            'bid': price, 'ask': price, 'last': price,
            'volume': None,
            'delta': greeks.get('delta'),
            'gamma': greeks.get('gamma'),
            'vega': greeks.get('vega'),
            'theta': greeks.get('theta'),
            'impliedVol': greeks.get('impliedVol'),
            'model': True,
        })

    app.disconnect()
    return results


def get_market_price(symbol, timeout=5):
    """Get current market price for a stock. Returns float or None."""
    app = connect()
    if not app:
        return None

    contract = Contract()
    contract.symbol = symbol
    contract.secType = 'STK'
    contract.exchange = 'SMART'
    contract.currency = 'USD'

    app._mkt_price = None
    app._mkt_done.clear()

    req_id = app.next_req_id()
    app.reqMktData(req_id, contract, '', False, False, [])

    if app._mkt_done.wait(timeout):
        app.cancelMktData(req_id)
        return app._mkt_price

    app.cancelMktData(req_id)
    return None


def get_account_summary(timeout=10):
    """Get account summary (NetLiquidation, Cash, etc.). Returns dict."""
    app = connect()
    if not app:
        return {}

    app._account_values = {}
    app._account_done.clear()

    req_id = app.next_req_id()
    app.reqAccountSummary(req_id, 'All', 'NetLiquidation,TotalCashValue,AvailableFunds,'
                          'BuyingPower,FullMaintMarginReq,FullInitMarginReq,RealizedPnL,'
                          'UnrealizedPnL,GrossPositionValue')

    if not app._account_done.wait(timeout):
        app.cancelAccountSummary(req_id)
        return {}

    return dict(app._account_values)


def get_positions(timeout=10):
    """Get current positions. Returns list of dicts."""
    app = connect()
    if not app:
        return []

    app._positions = []
    app._positions_done.clear()

    app.reqPositions()

    if not app._positions_done.wait(timeout):
        app.cancelPositions()
        return []

    return list(app._positions)


def place_order(symbol, action, quantity, orderType='MKT', limitPrice=0.0, timeout=10):
    """Place a stock order. action='BUY' or 'SELL'. Returns dict with orderId, status."""
    app = connect()
    if not app:
        return {'error': 'TWS not connected'}

    contract = Contract()
    contract.symbol = symbol
    contract.secType = 'STK'
    contract.exchange = 'SMART'
    contract.currency = 'USD'

    order = Order()
    order.action = action
    order.totalQuantity = quantity
    order.orderType = orderType
    if orderType == 'LMT':
        order.lmtPrice = limitPrice

    app._order_status = None
    app._order_done.clear()

    req_id = app.next_req_id()
    app.placeOrder(req_id, contract, order)

    if not app._order_done.wait(timeout):
        return {'error': 'Order placement timed out'}

    status = dict(app._order_status)
    if not status:
        return {'error': 'No order status received'}
    return status


# ── CLI test ────────────────────────────────────────────────────

if __name__ == '__main__':
    print("Connecting to TWS on 127.0.0.1:7497 ...")
    app = connect(clientId=1)
    if not app:
        print("FAILED to connect. Is TWS running with API enabled?")
        sys.exit(1)

    print("\n--- Account Summary ---")
    summary = get_account_summary()
    for k, v in summary.items():
        print(f"  {k}: {v}")

    print("\n--- Positions ---")
    positions = get_positions()
    for p in positions:
        print(f"  {p['symbol']}: {p['position']} shares @ avg {p['avgCost']}")

    print("\n--- AAPL Market Price ---")
    price = get_market_price('AAPL')
    print(f"  AAPL: {price}")

    print("\n--- AAPL Historical (last 5 days) ---")
    bars = get_historical_bars('AAPL', duration='1 W', barSize='1 day')
    if bars['available']:
        for b in bars['data'][-5:]:
            print(f"  {b['date']} | O={b['open']:.2f} H={b['high']:.2f} L={b['low']:.2f} C={b['close']:.2f} V={b['volume']}")

    print("\n--- AAPL Option Chain ---")
    chains = get_option_chain('AAPL')
    if chains['available']:
        for c in chains['chains'][:3]:
            print(f"  {c['exchange']} expirations: {c['expirations'][:3]}... strikes: {c['strikes'][:5]}...")

    disconnect()
    print("\nDone.")
