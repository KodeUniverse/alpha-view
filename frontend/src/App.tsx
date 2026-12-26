import "./App.css";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import AppLayout from "@/components/AppLayout/AppLayout.tsx";
import { FinanceDashboard, Backtester } from "./routes";

function App() {
    const queryClient = new QueryClient();

    return (
        <QueryClientProvider client={queryClient}>
            <BrowserRouter>
                <Routes>
                    <Route path="/" element={<Navigate to="/charts" replace />} />
                    <Route element={<AppLayout />}>
                        <Route path="/charts" element={<FinanceDashboard />} />
                        <Route path="/backtest" element={<Backtester />} />
                    </Route>
                </Routes>
            </BrowserRouter>
        </QueryClientProvider>
    );
}
export default App;
