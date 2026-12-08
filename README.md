# Solana Long-Tail Anomaly Agent

**Data by [CoinGecko API](https://www.coingecko.com/en/api)**

An autonomous Python agent that watches low-cap ("long-tail") Solana tokens, flags unusual price and volume behavior, checks the token's Solana on-chain pool data, and explains each alert with an LLM. Results are shown on a live web dashboard.

Built for the **Long Tail hackathon** (CoinGecko API × Superteam, 1–15 Dec 2026) · Track: **AI Agents**

![Dashboard](docs/screenshot.png)

## Submission details
| | |
|---|---|
| **Project name** | Solana Long-Tail Anomaly Agent |
| **Track** | AI Agents |
| **Repository** | https://github.com/pekcanmami-web/solana-longtail-agent |
| **Live demo** | https://solana-longtail-agent.onrender.com (free hosting: first load may take about a minute) |
| **Demo video** | https://youtu.be/Ran1cZzDauA |
| **Team on X** | [@Omerajuz](https://x.com/Omerajuz) |


**Role of the CoinGecko API.** CoinGecko is the agent's data source end to end:
- `/coins/markets` (category `solana-ecosystem`, with 1h/24h change) is polled every cycle to discover and screen long-tail Solana tokens.
- `/coins/{id}` resolves a flagged token to its Solana mint address.
- `/onchain/networks/solana/tokens/{mint}/pools` returns Solana pool liquidity, 24h volume and buy/sell counts for each flagged token.
- `/coins/{id}/market_chart` feeds the dashboard's price and volume charts.

**How the project uses Solana.** The agent only covers Solana tokens. For every alert it resolves the token's SPL mint address and reads Solana on-chain pool data through CoinGecko's onchain endpoints (liquidity, 24h volume, buys/sells, buyers/sellers). That on-chain context is passed to the LLM and shown on the dashboard, with a link to the mint on Solscan.

## Why

Most tooling follows the big names. The long tail, tokens with a market cap of roughly $0.5M–$100M, is where pumps, dumps and thin-liquidity churn happen, and where a quick "is this move unusual, and is there real liquidity behind it?" check is most useful. This agent does that continuously and writes a short, grounded explanation for each alert.

## How it works

```
CoinGecko API ──► Detector ──► Onchain enrichment ──► Groq LLM ──► SQLite ──► FastAPI ──► Dashboard
 (markets, 60s)   (2 layers)    (Solana pools)       (top alerts)
```

1. **Screening.** Every cycle the agent pulls Solana-ecosystem markets and keeps tokens in the long-tail range (market cap $0.5M–$100M, minimum 24h volume).
2. **Detection.** Two layers combined into one score:
   - *Stateless:* 1h move ≥ 5%, 24h move ≥ 20%, or 24h volume / market cap ≥ 0.5. Works from the first scan.
   - *Rolling window:* volume ≥ 3× its own recent median, or price ≥ 10% away from its recent median. Starts after a few scans.
   - Liquid-staking tokens and tokenized assets are excluded (`EXCLUDE_SYMBOLS` in `config.py`) because they trip the volume rules without being real pump behavior.
3. **On-chain enrichment.** For the alerts that will be analyzed, the agent looks up the Solana mint and pulls pool data from CoinGecko's onchain API.
4. **AI analysis (Groq).** The highest-scoring new alerts go to an LLM together with the market and on-chain metrics. It returns a risk level (low / medium / high), a two-sentence summary and up to three hypotheses. The prompt forbids inventing news or events, and the dashboard labels the output as hypotheses. Each token is analyzed at most once per 30 minutes and at most 3 tokens per cycle, which keeps the agent inside free-tier rate limits. If the LLM or on-chain call fails, the alert is still stored.
5. **Dashboard.** FastAPI serves a single-page app: ranked alerts, trigger reasons, AI analysis, Solana on-chain stats and a 24h/7d price and volume chart per token.

## Quick start

```bash
git clone https://github.com/pekcanmami-web/solana-longtail-agent.git
cd solana-longtail-agent
pip install -r requirements.txt
cp .env.example .env     # Windows: copy .env.example .env
# put your keys into .env
python api.py
```

Open http://localhost:8000. The agent starts with the server and the first alerts appear after the first scan. To run only the agent in the console: `python main.py`.

### Configuration

Secrets live in `.env` (see `.env.example`), which is git-ignored.

| Variable | Purpose |
|---|---|
| `COINGECKO_API_KEY` | CoinGecko API key (Analyst plan) |
| `COINGECKO_BASE_URL` / `COINGECKO_KEY_HEADER` | `https://pro-api.coingecko.com/api/v3` and `x-cg-pro-api-key` for Pro/Analyst keys |
| `GROQ_API_KEY` | LLM analysis (optional; without it alerts are stored without AI text) |
| `GROQ_MODEL` | Defaults to `openai/gpt-oss-120b` |
| `ANALYSIS_LANG` | Language of AI summaries (default `English`) |
| `POLL_SECONDS` | Scan interval (default 60) |

Detection thresholds, the long-tail range and rate-limit settings are in `config.py`.

## Security

- API keys are read from `.env`; only `.env.example` with placeholders is committed.
- The browser never talks to CoinGecko or the LLM, only to this app's own `/api/*` endpoints.
- Dashboard text is rendered with `textContent`, so LLM output cannot inject HTML.

## Tests

```bash
python test_detector.py
python test_pipeline.py
python test_onchain.py
python test_api.py
```

They cover the detector, the database, LLM response parsing (mocked LLM), the on-chain summary (mocked CoinGecko responses) and the API endpoints.

## Limitations

- Polling every 60 seconds, not streaming. CoinGecko's WebSocket is the first planned upgrade.
- `/coins/markets` reports 24h volume, so volume spikes appear gradually; the turnover rule partly compensates.
- Tokens without a Solana mint on CoinGecko get no on-chain data.
- The rolling-window history lives in memory and restarts empty.
- Thresholds are hand-tuned heuristics, not a trained model. Alerts are signals to investigate, not financial advice.

## Roadmap

- WebSocket price stream for lower latency
- Holder concentration and mint-authority checks over Solana RPC
- Alert delivery to Telegram/Discord
- Threshold backtesting on historical CoinGecko data

## License

MIT
