// PLACEHOLDER DATA for the layout. Nothing here comes from a real backtest. Delete this file
// once strategies, periods and results come from the backend.
import { PriceData } from "@/types";

export interface Strategy {
    id: string;
    name: string;
    description: string;
}

export interface Benchmark {
    id: string;
    name: string;
    description: string;
}

export interface TestPeriod {
    id: string;
    name: string;
    // ISO dates (YYYY-MM-DD), parsed and displayed as UTC.
    start: string;
    end: string;
}

export const SAMPLE_STRATEGIES: Strategy[] = [
    { id: "sma-cross", name: "SMA Crossover", description: "20 / 50 day, long only" },
    { id: "bollinger", name: "Bollinger Reversion", description: "Buy lower band, exit at mean" },
    { id: "momentum", name: "12-1 Momentum", description: "Monthly rebalance, top decile" },
];

export const SAMPLE_BENCHMARKS: Benchmark[] = [
    { id: "spy", name: "S&P 500", description: "SPY, buy and hold" },
    { id: "qqq", name: "Nasdaq 100", description: "QQQ, buy and hold" },
    { id: "60-40", name: "60/40 Portfolio", description: "SPY / AGG, monthly rebalance" },
];

export const SAMPLE_PERIODS: TestPeriod[] = [
    { id: "2025", name: "Full Year 2025", start: "2025-01-01", end: "2025-12-31" },
    { id: "2022", name: "2022 Bear Market", start: "2022-01-03", end: "2022-10-14" },
    { id: "covid", name: "COVID Crash", start: "2020-02-03", end: "2020-06-30" },
];

const STARTING_EQUITY = 100_000;
const DAY_MS = 24 * 60 * 60 * 1000;

// Seeded, so a given strategy and period always draw the same curve.
function seededRandom(seed: string): () => number {
    let state = 0;
    for (const char of seed) state = (state * 31 + char.charCodeAt(0)) | 0;
    return () => {
        state = (state + 0x6d2b79f5) | 0;
        let t = Math.imul(state ^ (state >>> 15), 1 | state);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

/** A random walk over the period's weekdays. Not a simulation of the strategy. */
export function sampleEquityCurve(source: Strategy | Benchmark, period: TestPeriod): PriceData[] {
    const random = seededRandom(`${source.id}:${period.id}`);
    const end = Date.parse(period.end);
    const curve: PriceData[] = [];
    let equity = STARTING_EQUITY;
    for (let t = Date.parse(period.start); t <= end; t += DAY_MS) {
        const time = new Date(t);
        if (time.getUTCDay() === 0 || time.getUTCDay() === 6) continue;
        if (curve.length > 0) equity *= 1 + (random() - 0.48) * 0.02;
        curve.push({ time, value: equity });
    }
    return curve;
}
