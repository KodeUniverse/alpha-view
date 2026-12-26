import { PriceData } from "@/types";
import { CHART_COLOR_TOKENS } from "@/utils/colors";
import { computeQuantMetrics } from "@/utils/quant";
import SeriesSwatch from "./SeriesSwatch.tsx";
import { EquitySeries } from "./types.ts";
import { Card, Group, Table, Text } from "@mantine/core";
import { useMemo } from "react";

interface Stat {
    label: string;
    // Null when there is nothing to compute it from.
    value: string | null;
    color?: string;
}

const currency = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    signDisplay: "exceptZero",
});

function formatPercent(value: number): string {
    return `${(value * 100).toFixed(2)}%`;
}

function computeStats(equity: PriceData[]): Stat[] {
    const values = equity.map((point) => point.value);
    const metrics = computeQuantMetrics(values);
    const hasCurve = values.length > 1;
    const pnl = hasCurve ? values[values.length - 1] - values[0] : 0;
    const color = hasCurve
        ? `var(${pnl >= 0 ? CHART_COLOR_TOKENS.up : CHART_COLOR_TOKENS.down})`
        : undefined;

    return [
        { label: "Net P&L", value: hasCurve ? currency.format(pnl) : null, color },
        {
            label: "Total Return",
            value: hasCurve
                ? `${pnl > 0 ? "+" : ""}${formatPercent(pnl / values[0])}`
                : null,
            color,
        },
        { label: "Sharpe", value: metrics?.sharpeRatio.toFixed(2) ?? null },
        { label: "Sortino", value: metrics?.sortinoRatio.toFixed(2) ?? null },
        { label: "Max Drawdown", value: metrics && formatPercent(metrics.maxDrawdown) },
        { label: "Vol (Ann.)", value: metrics && formatPercent(metrics.volatility) },
        { label: "VaR (95%, 1D)", value: metrics && formatPercent(metrics.var95) },
        // These need a trade log, which an equity curve alone cannot provide.
        { label: "Trades", value: null },
        { label: "Win Rate", value: null },
        { label: "Profit Factor", value: null },
    ];
}

function BacktestStats({ series }: { series: EquitySeries[] }) {
    const rows = useMemo(
        () => series.map((s) => ({ series: s, stats: computeStats(s.equity) })),
        [series],
    );
    // Labels do not depend on the data, so an empty selection still has a header.
    const labels = useMemo(() => computeStats([]).map((stat) => stat.label), []);

    return (
        <Card style={{ flexShrink: 0 }}>
            <Text fw={700} size="lg" mb="xs">
                Summary
            </Text>
            <div style={{ overflowX: "auto" }}>
                <Table
                    verticalSpacing={6}
                    horizontalSpacing="xs"
                    style={{
                        fontSize: "var(--font-size-sm)",
                        fontVariantNumeric: "tabular-nums",
                        whiteSpace: "nowrap",
                    }}
                >
                    <Table.Thead>
                        <Table.Tr>
                            <Table.Th aria-label="Name" />
                            {labels.map((label) => (
                                <Table.Th
                                    key={label}
                                    ta="right"
                                    fz="xs"
                                    style={{ color: "var(--color-text-secondary)" }}
                                >
                                    {label}
                                </Table.Th>
                            ))}
                        </Table.Tr>
                    </Table.Thead>
                    <Table.Tbody>
                        {rows.map(({ series: s, stats }) => (
                            <Table.Tr key={s.id}>
                                <Table.Td>
                                    <Group gap={8} wrap="nowrap">
                                        <SeriesSwatch
                                            colorToken={s.colorToken}
                                            dashed={s.kind === "benchmark"}
                                        />
                                        <Text size="sm" fw={600}>
                                            {s.name}
                                        </Text>
                                    </Group>
                                </Table.Td>
                                {stats.map((stat) => (
                                    <Table.Td
                                        key={stat.label}
                                        ta="right"
                                        fw={600}
                                        style={{ color: stat.color }}
                                    >
                                        {stat.value ?? "—"}
                                    </Table.Td>
                                ))}
                            </Table.Tr>
                        ))}
                    </Table.Tbody>
                </Table>
            </div>
        </Card>
    );
}

export default BacktestStats;
