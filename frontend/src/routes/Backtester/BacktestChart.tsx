import EquityChart from "./EquityChart.tsx";
import { EquitySeries } from "./types.ts";
import { Box, Button, Card, Group, Stack, Text } from "@mantine/core";
import { IconPlayerPlayFilled } from "@tabler/icons-react";

interface BacktestChartProps {
    periodId: string;
    periodLabel: string;
    series: EquitySeries[];
}

function BacktestChart({ periodId, periodLabel, series }: BacktestChartProps) {
    return (
        <Card style={{ flex: 1, minHeight: 360 }}>
            <Group p="xs" justify="space-between" align="flex-start" wrap="nowrap" mb="xs">
                <Stack gap={2} style={{ minWidth: 0 }}>
                    <Group gap={8} wrap="nowrap">
                        <Text size="32px" fw={700} truncate style={{ lineHeight: 1.2 }}>
                            Equity Curves
                        </Text>
                        <Box
                            style={{
                                border: "1px solid var(--color-border-primary)",
                                borderRadius: 3,
                                padding: "1px 6px",
                                flexShrink: 0,
                            }}
                        >
                            <Text
                                size="xs"
                                fw={600}
                                tt="uppercase"
                                c="dimmed"
                                style={{ letterSpacing: "0.06em", lineHeight: 1.6 }}
                            >
                                Sample data
                            </Text>
                        </Box>
                    </Group>
                    <Text size="sm" c="dimmed" truncate>
                        {periodLabel}
                    </Text>
                </Stack>
                {/* TODO: run the backtest once there is an engine behind it. */}
                <Button
                    variant="filled"
                    size="compact-sm"
                    leftSection={<IconPlayerPlayFilled size={12} />}
                    styles={{
                        root: { borderRadius: 3, paddingInline: 10, flexShrink: 0 },
                        label: { fontSize: "var(--font-size-sm)" },
                    }}
                >
                    Run backtest
                </Button>
            </Group>
            <Card style={{ flex: 1, minHeight: 0 }}>
                <EquityChart series={series} periodId={periodId} />
            </Card>
        </Card>
    );
}

export default BacktestChart;
