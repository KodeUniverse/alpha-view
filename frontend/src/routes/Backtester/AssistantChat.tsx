import { ActionIcon, Card, Group, Stack, Text, Textarea, UnstyledButton } from "@mantine/core";
import { IconArrowUp } from "@tabler/icons-react";
import { useState } from "react";

interface ChatMessage {
    role: "user" | "assistant";
    text: string;
}

// Placeholder conversation, to show how the thread looks.
const SAMPLE_MESSAGES: ChatMessage[] = [
    {
        role: "user",
        text: "Create a strategy that buys when the 20-day SMA crosses above the 50-day, and sells when it crosses back below.",
    },
    {
        role: "assistant",
        text: "I saved it as SMA Crossover. It's long only and holds cash between signals. Want me to run it on Full Year 2025?",
    },
];

const SUGGESTIONS = [
    "Run this on the 2022 bear market",
    "Add a 5% stop loss",
    "Explain the max drawdown",
];

function AssistantChat({ cardStyles = {} }: { cardStyles?: React.CSSProperties }) {
    const [draft, setDraft] = useState("");

    return (
        <Card style={cardStyles}>
            <Text fw={700} size="lg" mb="sm">
                Assistant
            </Text>
            <Stack gap="md" style={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
                {SAMPLE_MESSAGES.map((message, i) => (
                    <ChatBubble key={i} message={message} />
                ))}
            </Stack>
            <Group gap={6} my="sm">
                {SUGGESTIONS.map((suggestion) => (
                    <UnstyledButton
                        key={suggestion}
                        className="watchlist-select-button"
                        onClick={() => setDraft(suggestion)}
                        style={{
                            border: "1px solid var(--color-border-primary)",
                            borderRadius: 5,
                            padding: "4px 8px",
                            fontSize: 12,
                            color: "var(--color-text-secondary)",
                        }}
                    >
                        {suggestion}
                    </UnstyledButton>
                ))}
            </Group>
            <Textarea
                aria-label="Message the assistant"
                placeholder="Describe a strategy or ask a question..."
                value={draft}
                onChange={(event) => setDraft(event.currentTarget.value)}
                autosize
                minRows={2}
                maxRows={6}
                rightSectionWidth={40}
                rightSection={
                    // TODO: send the draft once there is an assistant to answer it.
                    <ActionIcon
                        variant="filled"
                        aria-label="Send message"
                        style={{ alignSelf: "flex-end", marginBottom: 8 }}
                    >
                        <IconArrowUp size={16} />
                    </ActionIcon>
                }
                styles={{
                    input: {
                        color: "var(--color-text-primary)",
                        backgroundColor: "var(--color-background-tertiary)",
                        borderRadius: 5,
                    },
                }}
            />
        </Card>
    );
}

function ChatBubble({ message }: { message: ChatMessage }) {
    const isUser = message.role === "user";

    return (
        <Text
            size="sm"
            lh={1.5}
            style={{
                whiteSpace: "pre-wrap",
                ...(isUser && {
                    alignSelf: "flex-end",
                    maxWidth: "85%",
                    padding: "8px 12px",
                    borderRadius: 10,
                    backgroundColor: "var(--color-background-tertiary)",
                }),
            }}
        >
            {message.text}
        </Text>
    );
}

export default AssistantChat;
