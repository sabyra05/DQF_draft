# DQF (Data Quality Firewall) — Draft

> **Status:** Work in Progress (math prototyping & experiments)

This is a draft sandbox for **DQF** — a streaming Data Quality Firewall that validates incoming data in real time with $O(1)$ memory instead of batching rows into a DataFrame.

Here I'm working through the math step by step, testing ideas on real `BTCUSDT` market data (from my own Binance WebSocket $\to$ InfluxDB collector), and checking everything visually before turning it into a clean Python package.

## What I'm Exploring Here
* Feature engineering for time series (stationarity, log-returns, log-scaling volume and trade counts).
* Multivariate anomaly detection (covariance matrix, Mahalanobis distance, $\chi^2$ threshold).
* Streaming $O(1)$ updates (Multivariate Welford, EWMC, Sherman–Morrison inverse updates).
* Protecting the model state from outliers (gated updates), heavy tails ($P^2$ quantiles), and regime shifts (BOCPD).
* Probabilistic sketches (HyperLogLog, Count-Min Sketch).

## Repository Structure

```text
DQF_draft/
├── data_generator/   # InfluxDB snapshot export & exploration scripts/notebooks
├── DQF_Notes/        # Personal Obsidian notes (in Russian)
├── data_files/       # Local .parquet snapshots (gitignored)
├── main.py           # Entrypoint for local scripts
└── requirements.txt  # Dependencies
```

> **Note on `DQF_Notes/`:**  
> My Obsidian notes in `DQF_Notes/` are written in **Russian** — it's my personal study notebook so I can really dig into the math and understand every concept properly in my own words.

## Progress

* **Module 0 — Sandbox & Chaos Injector**
  * [x] **0.1** Export local `.parquet` snapshot (~130k rows of `BTCUSDT`) from InfluxDB
  * [x] **0.2** Feature engineering (`log_price_return`, `price_range`, `log_amount`, `log_total_qty`, `timedelta`) & distribution plots
  * [ ] **0.3** Chaos Injector (spikes, correlation breaks, `NaN`/`Inf`, regime shifts)
* **Module 1 — Geometry of Normality (1D vs Multivariate)**
  * [ ] **1.1–1.2** 1D Z-score vs 2D correlated data cloud
  * [ ] **1.3–1.5** Covariance ellipse, Mahalanobis distance $D_M^2$, $\chi^2$ threshold & Precision/Recall
* **Module 2 — Streaming Math ($O(1)$ Memory)**
  * [ ] **2.1–2.3** Streaming mean, 1D & Multivariate Welford (checked against `np.cov`)
  * [ ] **2.4** EWMC with forgetting factor $\alpha$
* **Module 3 — Speed & Numerical Stability**
  * [ ] **3.1** Sherman–Morrison $O(d^2)$ precision updates
  * [ ] **3.2** Warmup, ridge regularization, `np.isfinite` check, symmetrization & Cholesky resync
* **Module 4 — Firewall Immunity**
  * [ ] **4.1** Gated updates (preventing state poisoning)
  * [ ] **4.2** $P^2$ streaming quantile for heavy-tailed distributions
  * [ ] **4.3** BOCPD for regime shift detection
* **Module 5 — Probabilistic Sketches**
  * [ ] **5.1** HyperLogLog
  * [ ] **5.2** Count-Min Sketch
* **Module 6 — Packaging DQF**
  * [ ] Move verified math into a clean Python package with tests and benchmarks
