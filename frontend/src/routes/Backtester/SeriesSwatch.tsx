interface SeriesSwatchProps {
    colorToken: string;
    dashed?: boolean;
}

/** A short sample of a chart line. */
function SeriesSwatch({ colorToken, dashed = false }: SeriesSwatchProps) {
    return (
        <span
            aria-hidden
            style={{
                display: "inline-block",
                width: 18,
                flexShrink: 0,
                borderTop: `3px ${dashed ? "dashed" : "solid"} var(${colorToken})`,
            }}
        />
    );
}

export default SeriesSwatch;
