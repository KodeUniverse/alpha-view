import pyramidGif from "@/assets/pyramid-transparent.gif";
import alphaLogo from "@/assets/alpha-view-logo.png";
import { Group, ActionIcon } from "@mantine/core";
import SearchBar from "@/components/SearchBar/SearchBar.tsx";
import { useSelectedTicker } from "@/hooks/useSelectedTicker";
import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useMantineColorScheme, useComputedColorScheme } from "@mantine/core";
import { IconSun, IconMoon } from "@tabler/icons-react";

function ThemeToggle({ styles }: { styles?: React.CSSProperties }) {
    const { setColorScheme } = useMantineColorScheme();
    const computedColorScheme = useComputedColorScheme();

    return (
        <ActionIcon
            onClick={() =>
                setColorScheme(computedColorScheme === "dark" ? "light" : "dark")
            }
            variant="default"
            size="lg"
            aria-label="Toggle color scheme"
            style={styles}
        >
            {computedColorScheme === "dark" ? (
                <IconSun size={18} />
            ) : (
                <IconMoon size={18} />
            )}
        </ActionIcon>
    );
}

function TickerSearch() {
    const { ticker, selectTicker } = useSelectedTicker();

    return (
        <SearchBar
            value={ticker}
            onTickerSelect={selectTicker}
            styles={{ marginLeft: 8 }}
        />
    );
}

function Navbar() {
    const { pathname, search } = useLocation();

    // The last /charts query string, so the Charts link restores the selected ticker
    // without putting it in other routes' URLs. AppLayout keeps this Navbar mounted across
    // routes, which is what lets the state survive a page switch.
    const [chartsSearch, setChartsSearch] = useState("");
    useEffect(() => {
        if (pathname === "/charts") setChartsSearch(search);
    }, [pathname, search]);

    return (
        <Group justify="center" align="center" w="100%" h={100} px="md">
            <Group component="nav" align="center" gap="lg" flex={1} miw="30%">
                <NavLink
                    to={{ pathname: "/charts", search: chartsSearch }}
                    className="nav-link"
                >
                    Charts
                </NavLink>
                <NavLink to="/backtest" className="nav-link">
                    Backtesting
                </NavLink>
            </Group>
            <Group justify="center" align="center">
                <img
                    src={pyramidGif}
                    alt="Logo icon, picture of spinning pyramid"
                    width="100"
                    height="100"
                />
                <img src={alphaLogo} alt="AlphaView Logo" width="300" height="40" />
                {pathname === "/charts" && <TickerSearch />}
            </Group>
            <Group flex={1} align="center" miw="30%">
                <ThemeToggle styles={{ marginLeft: "auto" }} />
            </Group>
        </Group>
    );
}

export default Navbar;
