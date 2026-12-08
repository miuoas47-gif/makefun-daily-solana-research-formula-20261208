#!/usr/bin/env python3
"""The Daily Solana Research Formula.

Entrypoint for make.fun bounty
u-cukimbekk-the-daily-solana-research-formula-6210d10f.

Prints the formula to stdout and writes it to
$MAKEFUN_OUTPUT_DIR/entry.txt (fallback /output).
Fully deterministic: no randomness, no clock, no network.
"""

import os
import stat

FORMULA = """THE DAILY SOLANA RESEARCH FORMULA
=====================================
A practical AI workflow for one researcher, one chain, one day.
Runs every day at 07:00 UTC, takes ~25 minutes of machine time,
and ends with either a short brief or silence. Silence is a valid
output: most days nothing is worth acting on.

0. WHAT THIS FORMULA IS
-----------------------
A fixed order of checks over named data, with named thresholds.
Any check that cannot read its data is SKIPPED and logged as a gap,
never guessed. The formula never invents a price, a count, or a
quote. If two or more of the four primary feeds are down, the run
aborts and alerts "FEEDS DOWN" once, instead of publishing a brief
built on half the picture.

1. DATA IT READS (every run, in this order)
-------------------------------------------
P1  Price + volume: CoinGecko SOL/USD spot and 24h volume, plus the
    Binance SOL/USDT perpetual (mark price, funding rate, open
    interest) via the Binance public REST API.
P2  On-chain activity: Helius Enhanced Transactions API and the
    Solana RPC getBlock / getTransaction for the top 20 validators
    by stake; daily active addresses, new addresses, and total
    transaction count from the Helius DAS API.
P3  DEX flow: Jupiter aggregator quote volume and Raydium / Orca
    pool TVL and 24h volume via the Jupiter Price API v3 and the
    Raydium public API.
P4  Sentiment + news: LunarCrush social volume and Galaxy Score for
    SOL, Santiment social dominance, and the CoinDesk / The Block
    Solana news feeds (headlines only, no paywalled text).
P5  Model outputs: the previous day's brief (this formula's own
    output), a 7-day and 30-day rolling baseline file kept in the
    run directory, and the funding-rate z-score history.

2. THE ORDER THE DAILY CHECKS RUN IN
-------------------------------------
Step 1  (07:00) Fetch P1-P4. Timeout 30 s per source, retry once.
        Record fetch failures in the run log.
Step 2  (07:03) Compute the daily numbers: SOL 24h return, 7-day
        return, 30-day return, realized volatility (30-day, close
        to close), volume / 30-day median volume, funding rate and
        its 30-day z-score, open-interest change, DEX volume share,
        active-address change vs 7-day median.
Step 3  (07:06) Score the four signal families (see section 3).
        Each family yields a score from -2 to +2 and a one-line
        reason citing the exact numbers.
Step 4  (07:10) Combine: total = price + onchain + flow + sentiment,
        range -8..+8. Write the brief (see section 5) whenever the
        run completes, even on a quiet day.
Step 5  (07:12) Alert routing (see section 4). Dedup against the
        alert ledger before sending anything.
Step 6  (07:15) Archive the brief and the numbers to the run
        directory. Prune archives older than 90 days.

3. WHAT SEPARATES NOISE FROM SOMETHING WORTH ACTING ON
-------------------------------------------------------
A signal counts only when it clears its threshold AND survives its
own confirmation rule. One loud number is noise; two independent
families agreeing is a signal.

PRICE family (P1):
  +2  24h return > +8% AND volume > 1.8x its 30-day median.
  +1  24h return > +4% with volume > 1.2x median.
  -2  24h return < -8% AND volume > 1.8x median.
  -1  24h return < -4% with volume > 1.2x median.
   0  Anything else. A move on thin volume is noise: a 5% move on
      0.6x median volume scores 0 and is noted as "thin".

ON-CHAIN family (P2):
  +2  Active addresses > 1.5x their 7-day median AND new addresses
      up > 25% day over day.
  +1  Active addresses > 1.25x median, or transaction count > 1.3x
      median with fees stable.
  -2  Transaction count < 0.6x median AND active addresses down
      > 20% (chain going quiet while price falls).
  -1  Active addresses down > 15% with no price move.
   0  Otherwise. A single whale transfer is never a signal.

FLOW family (P3 + funding; score is DIRECTIONAL, + means upside):
  -2  Funding rate z-score > +2.5 (crowded longs) while open
      interest rises > 10% in 24h: overheating, downside risk
      over the next 48h despite the green tape.
  +2  Funding rate z-score < -2.5 with open interest rising:
      crowded shorts, a squeeze setup, upside risk.
  +1  DEX volume share of SOL spot rising 3 days in a row.
  -1  Open interest down > 15% in 24h with price flat:
      de-risking, not a reversal.
   0  Otherwise. Funding alone, without open interest, is noise.

SENTIMENT family (P4):
  +1  LunarCrush Galaxy Score > 75 AND social volume > 2x its
      7-day median, with price confirming (+2% or more).
  -1  Galaxy Score < 35 AND social dominance falling while price
      rises: rally nobody believes, watch for a fade.
   0  Otherwise. Sentiment that contradicts price scores 0 and is
      flagged "divergence" for the next day's watchlist, never
      acted on the same day.

COMBINATION RULES:
  * total >= +4 or <= -4: a real regime shift. Brief leads with it.
  * total in [-3, +3]: normal day. Brief is three lines.
  * Two families at +2 or -2 in the same direction: upgrade the
    total by 1 (conviction bonus), capped so the total stays in
    -8..+8. Two families disagreeing by 2 or more in opposite
    directions: downgrade confidence to LOW and say so.
  * Confidence is HIGH only when total magnitude >= 4 and at
    least two families agree. Otherwise MEDIUM or LOW.

4. HOW ALERTS ARE RAISED, ROUTED AND KEPT FROM REPEATING
---------------------------------------------------------
TIERS:
  T1 CRITICAL: total <= -6 or >= +6, or any single family at -2
     with price confirming. Send immediately to Telegram (primary)
     and email (backup). Subject line carries the total and the
     two strongest reasons, e.g. "SOL -7: -11% on 2.1x volume,
     funding z +2.9".
  T2 WATCH: total in [-5, -4] or [+4, +5], or a family at +2/-2
     alone. Send once to Telegram only, as a single message.
  T3 DAILY: the brief itself, every day, to the Telegram channel
     and the archive. No other routing.

DEDUP (the part that keeps the formula livable):
  * One alert per tier per 24h window, keyed by (tier, direction,
    dominant reason). A second trigger with the same key is logged
    and dropped, not sent.
  * A T2 that escalates to T1 within the same window sends once,
    as T1, and the T2 is marked superseded.
  * A re-alert for the same key is allowed only after 24h, or
    when the total moves by 3 or more in the same direction.
  * The alert ledger is a plain append-only file; every send and
    every drop is one line with the key, the total, and the time.
  * Quiet Sundays: if total is in [-1, +1] and no family scored
    beyond +-1, the run sends nothing but the T3 brief. No
    "still quiet" pings, ever.

ROUTING:
  * Telegram bot via the Bot API, chat id from the run's config
    file, never hard-coded in the formula.
  * Email via SMTP, same config file, only as T1 backup and only
    if Telegram returns an error.
  * Every alert carries its evidence line: the numbers, not an
    opinion. "SOL -9.4% (24h), volume 2.3x median, funding z
    +2.6, active addresses -18%".

5. THE DAILY BRIEF (what a run hands over)
-------------------------------------------
Line 1: date, SOL price, 24h return, total score, confidence.
Line 2: the two strongest family scores with their numbers.
Line 3: what would change the read tomorrow (the watchlist: e.g.
  "funding z above +2.5", "active addresses back above 1.25x").
Then, only on T1/T2 days, a fourth line: the action the formula
suggests and its expiry ("no chase after 48h without confirmation").

6. HOW THE LOOP SURVIVES A QUIET SUNDAY AND A VIOLENT DAY
-----------------------------------------------------------
Quiet Sunday: all scores near zero, volume 0.5x median. The run
still completes, writes "QUIET: total 0, confidence HIGH, nothing
to do", and sends only the T3 brief. The baselines still update,
so Monday's comparisons stay honest.
Violent day: price -14%, volume 3.1x median, funding z +3.1.
Total -7, T1 fires once. The next check does not re-fire: the
dedup ledger holds the key for 24h. The brief says plainly what
would invalidate the read (a close back above the breakdown level
with volume). The formula never averages down, never doubles an
alert, and never sends a second T1 for the same move.
Feed outage: if P1 is down, no price score is published at all;
the brief says "PRICE FEED DOWN" and the run ends after step 2.
A brief built on a missing feed is worse than no brief.

7. WEEKLY REVIEW (every Monday, 07:00, as a review step of the run)
-------------------------------------------------------------------
Compare the week's totals against the week's actual 7-day return.
Count: alerts sent, alerts dropped by dedup, false T2s (total
moved back inside +-2 within 48h). If false T2s are more than half
of T2s for two weeks running, raise the T2 band to +-5. Thresholds
change only here, never mid-week, and the change is logged with
the reason. The formula is a formula: it changes on a schedule,
not on a feeling.
"""

OUTPUT_NAME = "entry.txt"


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, OUTPUT_NAME)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(FORMULA)
    os.chmod(path, 0o644)
    print(FORMULA, end="")


if __name__ == "__main__":
    main()
