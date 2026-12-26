import { buildChartOptions } from "@/components/StockChart";
import { getComputedColor } from "@/utils/colors";
import SeriesSwatch from "./SeriesSwatch.tsx";
import { EquitySeries } from "./types.ts";
import { Group, Text, useComputedColorScheme } from "@mantine/core";
import { createChart, IChartApi, ISeriesApi, LineSeries, LineStyle } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const axisCurrency = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
});

// Day strings rather than timestamps: these are daily points, with no timezone to shift them.
function toDay(date: Date): string {
    return date.toISOString().slice(0, 10);
}

function chartOptions() {
    return buildChartOptions({
        interactive: true,
        showHorizAxis: true,
        showVertAxis: true,
        showGrid: true,
        override: {
            autoSize: true,
            localization: { priceFormatter: (value: number) => axisCurrency.format(value) },
            timeScale: { lockVisibleTimeRangeOnResize: true },
        },
    });
}

interface EquityChartProps {
    series: EquitySeries[];
    // Changing this refits the time axis; toggling a line does not, so zoom is kept.
    periodId: string;
}

function EquityChart({ series, periodId }: EquityChartProps) {
    const containerRef = useRef<HTMLDivElement>(null);
    const chartRef = useRef<IChartApi | null>(null);
    const linesRef = useRef(new Map<string, ISeriesApi<"Line">>());
    const fittedPeriodRef = useRef<string | null>(null);
    const colorScheme = useComputedColorScheme();
    // Position of the hovered day. Every curve in a period shares the same days.
    const [hoverIndex, setHoverIndex] = useState<number | null>(null);

    // Build once. Must stay above the effect that draws the lines.
    useEffect(() => {
        if (!containerRef.current) return;
        const chart = createChart(containerRef.current, chartOptions());
        chartRef.current = chart;
        chart.subscribeCrosshairMove((param) => {
            setHoverIndex(param.point && param.logical != null ? param.logical : null);
        });
        return () => {
            chart.remove();
            chartRef.current = null;
            linesRef.current.clear();
            fittedPeriodRef.current = null;
        };
    }, []);

    useEffect(() => {
        chartRef.current?.applyOptions(chartOptions());
    }, [colorScheme]);

    // Add, update and remove lines in place.
    useEffect(() => {
        const chart = chartRef.current;
        if (!chart) return;
        const lines = linesRef.current;
        const ids = new Set(series.map((s) => s.id));
        for (const [id, line] of lines) {
            if (ids.has(id)) continue;
            chart.removeSeries(line);
            lines.delete(id);
        }
        const wasEmpty = lines.size === 0;
        for (const s of series) {
            let line = lines.get(s.id);
            if (!line) {
                line = chart.addSeries(LineSeries, { lineWidth: 2, priceLineVisible: false });
                lines.set(s.id, line);
            }
            line.applyOptions({
                color: getComputedColor(s.colorToken),
                lineStyle: s.kind === "benchmark" ? LineStyle.Dashed : LineStyle.Solid,
            });
            line.setData(s.equity.map((p) => ({ time: toDay(p.time), value: p.value })));
        }
        if (series.length > 0 && (wasEmpty || fittedPeriodRef.current !== periodId)) {
            chart.timeScale().fitContent();
            fittedPeriodRef.current = periodId;
        }
    }, [series, periodId, colorScheme]);

    const days = series[0]?.equity ?? [];
    const hovered = hoverIndex != null ? days[hoverIndex] : undefined;
    const index = hovered && hoverIndex != null ? hoverIndex : days.length - 1;

    return (
        <>
            <Group mb="xs" style={{ columnGap: 20, rowGap: 4, flexShrink: 0 }}>
                {series.length === 0 && (
                    <Text size="sm" c="dimmed">
                        Select a strategy or benchmark to plot it.
                    </Text>
                )}
                {days[index] && (
                    <Text size="xs" c="dimmed" style={{ fontVariantNumeric: "tabular-nums" }}>
                        {toDay(days[index].time)}
                    </Text>
                )}
                {series.map((s) => (
                    <Group key={s.id} gap={6} wrap="nowrap">
                        <SeriesSwatch colorToken={s.colorToken} dashed={s.kind === "benchmark"} />
                        <Text size="xs" fw={600}>
                            {s.name}
                        </Text>
                        <Text
                            size="xs"
                            style={{
                                color: "var(--color-text-secondary)",
                                fontVariantNumeric: "tabular-nums",
                            }}
                        >
                            {s.equity[index] ? currency.format(s.equity[index].value) : "—"}
                        </Text>
                    </Group>
                ))}
            </Group>
            <div
                ref={containerRef}
                style={{ width: "100%", flex: 1, minHeight: 0, overflow: "hidden" }}
            />
        </>
    );
}

export default EquityChart;
