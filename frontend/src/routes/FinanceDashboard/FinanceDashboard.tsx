import NewsFeed from "./NewsFeed.jsx";
import ChartArea from "./ChartArea.jsx";
import MetricsCard from "./MetricsCard.tsx";
import WatchlistCard from "./WatchlistPanel.jsx";
import { useSelectedTicker } from "@/hooks/useSelectedTicker";
import { Group, Stack } from "@mantine/core";

export function FinanceDashboard() {
    const { ticker, selectTicker } = useSelectedTicker();

    return (
        <Group gap="md" p="md" h="100%" align="stretch" wrap="nowrap">
            <NewsFeed length={30} cardStyles={{ width: "20%", height: "100%" }} />
            <Stack w={"65%"}>
                <ChartArea
                    ticker={ticker}
                    cardStyles={{
                        flex: 1,
                        minWidth: 0,
                        height: "100%",
                    }}
                />
                <MetricsCard
                    ticker={ticker}
                    columns={6}
                    styles={{ overflow: "visible" }}
                />
            </Stack>
            <WatchlistCard
                cardStyles={{ width: "15%", height: "100%" }}
                onTickerSelect={selectTicker}
                selectedSymbol={ticker.symbol}
            />
        </Group>
    );
}
