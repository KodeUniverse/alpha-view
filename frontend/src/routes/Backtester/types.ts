import { PriceData } from "@/types";

/** One line on the comparison chart, and one row of the summary. */
export interface EquitySeries {
    id: string;
    name: string;
    kind: "strategy" | "benchmark";
    colorToken: string;
    equity: PriceData[];
}
