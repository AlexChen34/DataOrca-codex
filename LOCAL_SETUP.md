# Local Setup Notes

This repository is sanitized for GitHub. Keep real broker/API credentials only in local, gitignored files.

## Streamlit Port

This copied workspace runs on:

```bash
http://localhost:8526
```

The local `.streamlit/config.toml` file is intentionally gitignored. If you clone this repository later and want the same port, either run:

```bash
streamlit run app.py --server.port 8526
```

or create `.streamlit/config.toml` locally:

```toml
[server]
port = 8526
address = "localhost"
headless = true
```

## Main Local Config

Copy `config.example.json` to `config.json` and fill local-only values:

```bash
copy config.example.json config.json
```

`config.json` is gitignored.

## IBKR

IBKR/TWS uses localhost by default:

- Host: `127.0.0.1`
- Port: `7497`
- Client ID: configured in code or `config.json`

The app now checks IBKR only when requested, so normal page loads stay fast.
