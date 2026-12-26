import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { useSymbolList } from "@/hooks/queries";
import { Ticker } from "@/types";

// The selected chart ticker, stored in the URL so the navbar search and the dashboard can
// share it without passing props.
export function useSelectedTicker() {
    const [params, setParams] = useSearchParams();
    const { data: symbols } = useSymbolList();

    // The URL holds only the symbol; the name comes from the symbol list. A missing param
    // means the default ticker, while an empty one means the search was cleared.
    const symbol = (params.get("symbol") ?? "AAPL").toUpperCase();
    const ticker = useMemo<Ticker>(
        () =>
            symbols?.find((t) => t.symbol === symbol) ?? { symbol, name: symbol },
        [symbols, symbol],
    );

    function selectTicker(newTicker: Ticker | null) {
        setParams((prev) => {
            prev.set("symbol", newTicker?.symbol ?? "");
            return prev;
        });
    }

    return { ticker, selectTicker };
}
