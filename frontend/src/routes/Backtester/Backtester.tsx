import AssistantChat from "./AssistantChat.tsx";
import BacktestChart from "./BacktestChart.tsx";
import BacktestStats from "./BacktestStats.tsx";
import SavedListCard from "./SavedListCard.tsx";
import {
    SAMPLE_BENCHMARKS,
    SAMPLE_PERIODS,
    SAMPLE_STRATEGIES,
    sampleEquityCurve,
    TestPeriod,
} from "./sampleData.ts";
import { EquitySeries } from "./types.ts";
import { SERIES_COLOR_TOKENS } from "@/utils/colors";
import { Group, Stack } from "@mantine/core";
import { useMemo, useState } from "react";

// Colors belong to the item, not to its place in the selection, so toggling one line never
// recolors another. Wraps past the last token, which the sample lists do not reach.
const PLOTTABLE = [
    ...SAMPLE_STRATEGIES.map((s) => ({ ...s, kind: "strategy" as const })),
    ...SAMPLE_BENCHMARKS.map((b) => ({ ...b, kind: "benchmark" as const })),
].map((item, i) => ({
    ...item,
    colorToken: SERIES_COLOR_TOKENS[i % SERIES_COLOR_TOKENS.length],
}));

const dateFormat = new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
});

function formatRange(period: TestPeriod): string {
    return dateFormat.formatRange(new Date(period.start), new Date(period.end));
}

export function Backtester() {
    // Strategies and benchmarks share one selection: each selected id is one line.
    const [selectedIds, setSelectedIds] = useState([
        SAMPLE_STRATEGIES[0].id,
        SAMPLE_BENCHMARKS[0].id,
    ]);
    const [period, setPeriod] = useState(SAMPLE_PERIODS[0]);

    const series = useMemo<EquitySeries[]>(
        () =>
            PLOTTABLE.filter((item) => selectedIds.includes(item.id)).map((item) => ({
                ...item,
                equity: sampleEquityCurve(item, period),
            })),
        [selectedIds, period],
    );

    function toggleSelected(id: string) {
        setSelectedIds((prev) =>
            prev.includes(id) ? prev.filter((other) => other !== id) : [...prev, id],
        );
    }

    function listItems(kind: EquitySeries["kind"]) {
        return PLOTTABLE.filter((item) => item.kind === kind).map((item) => ({
            ...item,
            detail: item.description,
            dashed: kind === "benchmark",
        }));
    }

    return (
        <Group
            gap="md"
            p="md"
            align="stretch"
            wrap="nowrap"
            style={{ flex: 1, minHeight: 640 }}
        >
            <Stack w="18%" style={{ flexShrink: 0 }}>
                <SavedListCard
                    lists={[
                        {
                            title: "Strategies",
                            addLabel: "Add strategy",
                            items: listItems("strategy"),
                            selectedIds,
                            onSelect: toggleSelected,
                        },
                        {
                            title: "Benchmarks",
                            addLabel: "Add benchmark",
                            items: listItems("benchmark"),
                            selectedIds,
                            onSelect: toggleSelected,
                        },
                    ]}
                />
                <SavedListCard
                    lists={[
                        {
                            title: "Test Periods",
                            addLabel: "Add test period",
                            items: SAMPLE_PERIODS.map((p) => ({ ...p, detail: formatRange(p) })),
                            selectedIds: [period.id],
                            onSelect: (id) =>
                                setPeriod((prev) => SAMPLE_PERIODS.find((p) => p.id === id) ?? prev),
                        },
                    ]}
                />
            </Stack>
            <Stack style={{ flex: 1, minWidth: 0 }}>
                <BacktestChart
                    periodId={period.id}
                    periodLabel={`${period.name} · ${formatRange(period)}`}
                    series={series}
                />
                <BacktestStats series={series} />
            </Stack>
            <AssistantChat cardStyles={{ width: "22%", flexShrink: 0 }} />
        </Group>
    );
}
