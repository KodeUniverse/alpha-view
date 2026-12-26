import { ActionIcon, Card, Group, Stack, Tabs, Text, UnstyledButton } from "@mantine/core";
import SeriesSwatch from "./SeriesSwatch.tsx";
import { IconPlus } from "@tabler/icons-react";
import { useState } from "react";

interface SavedItem {
    id: string;
    name: string;
    detail: string;
    // Set for items drawn on the chart, so the list and the legend match.
    colorToken?: string;
    dashed?: boolean;
}

interface SavedList {
    title: string;
    addLabel: string;
    items: SavedItem[];
    selectedIds: string[];
    onSelect: (id: string) => void;
}

/** One list shows a plain title; several show their titles as tabs. */
function SavedListCard({ lists }: { lists: SavedList[] }) {
    const [activeTitle, setActiveTitle] = useState<string | null>(lists[0].title);
    const active = lists.find((list) => list.title === activeTitle) ?? lists[0];

    return (
        <Card style={{ flex: 1, minHeight: 0 }}>
            <Tabs
                value={active.title}
                onChange={setActiveTitle}
                style={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}
            >
                <Group justify="space-between" wrap="nowrap" mb="xs">
                    {lists.length === 1 ? (
                        <Text fw={700} size="lg">
                            {active.title}
                        </Text>
                    ) : (
                        <Tabs.List style={{ gap: 12, flexWrap: "nowrap" }}>
                            {lists.map((list) => (
                                <Tabs.Tab
                                    key={list.title}
                                    value={list.title}
                                    px={0}
                                    py={6}
                                    fw={700}
                                    c={list === active ? undefined : "dimmed"}
                                >
                                    {list.title}
                                </Tabs.Tab>
                            ))}
                        </Tabs.List>
                    )}
                    {/* TODO: open a create form once saving exists. */}
                    <ActionIcon variant="subtle" size="sm" aria-label={active.addLabel}>
                        <IconPlus size={16} />
                    </ActionIcon>
                </Group>
                {lists.length === 1 ? (
                    <SavedItems list={active} />
                ) : (
                    lists.map((list) => (
                        <Tabs.Panel
                            key={list.title}
                            value={list.title}
                            style={{ flex: 1, minHeight: 0, overflowY: "auto" }}
                        >
                            <SavedItems list={list} />
                        </Tabs.Panel>
                    ))
                )}
            </Tabs>
        </Card>
    );
}

function SavedItems({ list }: { list: SavedList }) {
    return (
        <Stack gap={8} style={{ minHeight: 0, overflowY: "auto" }}>
            {list.items.map((item) => (
                <SavedListItem
                    key={item.id}
                    item={item}
                    isSelected={list.selectedIds.includes(item.id)}
                    onSelect={() => list.onSelect(item.id)}
                />
            ))}
        </Stack>
    );
}

interface SavedListItemProps {
    item: SavedItem;
    isSelected: boolean;
    onSelect: () => void;
}

function SavedListItem({ item, isSelected, onSelect }: SavedListItemProps) {
    return (
        <UnstyledButton
            className="watchlist-select-button"
            aria-pressed={isSelected}
            onClick={onSelect}
            style={{
                padding: "8px 10px",
                border: `1px solid var(${isSelected ? "--color-highlighted" : "--color-background-tertiary"})`,
                borderRadius: 10,
                flexShrink: 0,
            }}
        >
            <Group gap={8} justify="space-between" wrap="nowrap">
                <Text fw={700} size="sm" truncate>
                    {item.name}
                </Text>
                {isSelected && item.colorToken && (
                    <SeriesSwatch colorToken={item.colorToken} dashed={item.dashed} />
                )}
            </Group>
            <Text size="xs" c="dimmed" truncate>
                {item.detail}
            </Text>
        </UnstyledButton>
    );
}

export default SavedListCard;
