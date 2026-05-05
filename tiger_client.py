"""Tiger Trade OpenAPI Client"""
import os, logging

def load_config():
    cf = os.path.join(os.path.dirname(__file__), 'tiger_openapi_config (Sim).properties')
    if not os.path.exists(cf): return None
    c = {}
    with open(cf) as f:
        for line in f:
            line = line.strip()
            if '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                c[k.strip()] = v.strip()
    return c

def get_client():
    """Init Tiger Trade clients. Returns (TradeClient, QuoteClient) or (None, error_msg)."""
    c = load_config()
    if not c: return None, 'Config file not found'

    import tigeropen  # Let it fail with full traceback if not installed

    try:
        from tigeropen.trade.trade_client import TradeClient
        from tigeropen.quote.quote_client import QuoteClient
        from tigeropen.tiger_open_client import TigerOpenClientConfig

        cfg = TigerOpenClientConfig()
        cfg.private_key = c.get('private_key_pk1','')
        cfg.tiger_id = c.get('tiger_id','')
        cfg.account = c.get('account','')
        cfg.license = c.get('license','')
        cfg.language = 'en_US'
        cfg.secret_key = c.get('secret_key','')
        cfg.timezone = 'US/Eastern'
        cfg.charset = 'UTF-8'
        cfg.sign_type = 'RSA'
        cfg.version = '1.0'

        tc = TradeClient(cfg)
        qc = QuoteClient(cfg)
        return tc, qc
    except Exception as e:
        import traceback
        return None, f'{e}\n{traceback.format_exc()[-500:]}'

def get_all_options(ticker):
    """Get ALL option expirations and chains for a ticker."""
    tc, qc = get_client()
    if tc is None:
        return {'available': False, 'message': str(qc)}

    try:
        all_chains = []

        # Try getting expirations
        try:
            import pandas as pd
            exp_df = qc.get_option_expirations(ticker)
            if isinstance(exp_df, pd.DataFrame) and not exp_df.empty:
                exp_list = exp_df.iloc[:,0].tolist()  # First column has expirations
            elif hasattr(exp_df, '__iter__'):
                exp_list = list(exp_df)
            else:
                exp_list = [str(exp_df)] if exp_df else []
        except Exception as e:
            return {'available': False, 'message': f'Expirations error: {e}'}

        if not exp_list:
            return {'available': False, 'message': 'No option expirations found for this ticker'}

        for exp in exp_list[:5]:  # Limit to first 5 expirations
            try:
                chain = qc.get_option_chain(ticker, str(exp))
                calls = [{'strike': o.strike, 'bid': o.bid, 'ask': o.ask, 'volume': o.volume,
                          'delta': getattr(o,'delta',None), 'implied_volatility': getattr(o,'implied_volatility',None)}
                         for o in chain.calls] if hasattr(chain, 'calls') else []
                puts = [{'strike': o.strike, 'bid': o.bid, 'ask': o.ask, 'volume': o.volume,
                         'delta': getattr(o,'delta',None), 'implied_volatility': getattr(o,'implied_volatility',None)}
                        for o in chain.puts] if hasattr(chain, 'puts') else []
                if calls or puts:
                    all_chains.append({'expiry': str(exp), 'calls': calls, 'puts': puts})
            except Exception as e:
                all_chains.append({'expiry': str(exp), 'calls': [], 'puts': [], 'error': str(e)})

        return {'available': True, 'ticker': ticker, 'chains': all_chains}
    except Exception as e:
        import traceback
        return {'available': False, 'message': f'{e}\n{traceback.format_exc()[-300:]}'}
