import Navbar from "@/components/Navbar/Navbar.tsx";
import { Stack } from "@mantine/core";
import { Outlet } from "react-router-dom";

function AppLayout() {
    return (
        <Stack h="100%" gap={0}>
            <Navbar />
            <Outlet />
        </Stack>
    );
}

export default AppLayout;
