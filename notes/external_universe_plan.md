1. Separate "candidate universe" from "current holdings"

Right now your optimizer probably only sees tickers already in the portfolio. You need a second, larger universe table that includes:

Everything currently held (unchanged)
A curated candidate pool per asset class (e.g., top N by liquidity/AUM in each of equities, bonds, crypto, commodities)

Keep this pool curated, not "everything the data feed offers" — an unconstrained universe makes the optimizer noisy and slow, and produces recommendations users won't trust (obscure microcaps, illiquid altcoins). A reasonable starting filter: minimum liquidity/volume, minimum track record (e.g., 2+ years of price history), and exclusion of anything with data gaps.

2. Recommendation engine — three signals, combined

Since you want all three, structure them as separate scoring modules that feed into one ranked list, rather than one black-box score. This keeps it explainable (important for a user-facing dashboard).

a) Diversification / correlation benefit

Compute each candidate's correlation to the existing portfolio's return series (not just pairwise to individual holdings).
Score = marginal reduction in portfolio variance if a small allocation were added (marginal risk contribution). This is cheap to compute: it's essentially the covariance of the candidate with the current portfolio, normalized.

b) Expected return / optimization score

Run your existing optimizer (mean-variance, risk parity, whatever you use) over the union of current holdings + candidates, but don't let it dump the full budget into new assets. Cap new-asset weight per rebalance (e.g., no more than 5–10% combined) so it produces additive suggestions rather than a full portfolio overhaul.
Watch out for a classic Markowitz trap: new assets with short histories or noisy estimates get overweighted because the optimizer thinks they're "free lunch." Shrink expected returns/covariances for candidates that lack long history (Ledoit-Wolf shrinkage, or a simple Black-Litterman prior anchored to asset-class benchmarks) so the optimizer doesn't over-trust thin data.

c) Factor / thematic gap-filling

Define a small set of exposures you're tracking (region, sector, duration, market-cap, crypto beta, commodity type, growth/value, etc.).
Compute the portfolio's current exposure vector, compare to a target/benchmark exposure, and flag which candidates would close the biggest gaps.

Combine: normalize each of the three sub-scores (e.g., z-scores), weight them (configurable — could even be a slider in the UI), and produce a final ranked list with each sub-score shown separately. That transparency matters a lot for user trust in a financial tool.

3. Guardrails (important for anything touching real money)
Position limits: cap how much of the portfolio can shift into "new" assets per recommendation cycle.
Asset-class limits: prevent the optimizer from suddenly suggesting 30% crypto because it happened to have great trailing returns.
Liquidity/tradability filters: don't recommend something the user's brokerage can't actually execute.
Tax/cost awareness (if applicable): adding new positions has different tax lot implications than rebalancing existing ones — worth at least flagging, even if you don't model it precisely.
Since this touches investment decisions, keep a visible disclaimer that this is not personalized financial advice.
4. Streamlit UI changes
New tab/section: "Discover" or "Expand Portfolio," separate from the existing "Rebalance" view, so you don't conflate the two mental models.
Table of candidates with: ticker/name, asset class, the three sub-scores, and a combined score — sortable/filterable.
Click-through detail view per candidate: correlation chart vs. current portfolio, exposure it fills, historical performance.
"Add to portfolio" action that feeds the candidate into your existing rebalance optimizer as a new constraint/holding with weight 0, so the existing rebalancing flow naturally picks it up.
Optional: weight sliders for how much to prioritize diversification vs. return vs. factor-gap in the combined score, so users can tune it live.
5. Suggested build order
Candidate universe table + screening filters (foundation)
Correlation/diversification scoring (simplest, high value, no optimizer changes needed)
Factor exposure scoring (requires defining your factor taxonomy)
Extend optimizer to accept the full universe with shrinkage/caps
Combined ranking + new UI tab
Guardrails and disclaimers last, but don't ship without them
