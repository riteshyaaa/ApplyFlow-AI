import { lazy, Suspense, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { ErrorBoundary } from '@/components/error-boundary';
import { Toaster } from '@/components/ui/toaster';
import { TooltipProvider } from '@/components/ui/tooltip';
import { AppShell } from '@/components/af/app-shell';
import NotFound from '@/pages/not-found';
import Overview from '@/pages/overview';
import HowItWorks from '@/pages/how-it-works';
import SystemStatus from '@/pages/system';
import SettingsPage from '@/pages/settings';
import AvailabilityPage from '@/pages/availability';
import ReliabilityLabPage from '@/pages/reliability-lab';
import ReliabilityRunPage from '@/pages/reliability-run';
const NewAnalysis = lazy(() => import('@/pages/new-analysis'));
const RunStatusPage = lazy(() => import('@/pages/run-status'));
const RunResultsPage = lazy(() => import('@/pages/run-results'));
const HistoryPage = lazy(() => import('@/pages/history'));

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false } },
});

function RoutedErrorBoundary({ children }: { children: ReactNode }) {
  const location = useLocation();
  return <ErrorBoundary resetKey={location.pathname}>{children}</ErrorBoundary>;
}

function AppRoutes() {
  return (
    <AppShell>
      <RoutedErrorBoundary>
        <Suspense fallback={<main className="mx-auto w-full max-w-[1440px] px-4 py-10 text-sm text-muted-foreground md:px-8" aria-busy="true">Loading page…</main>}>
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/how-it-works" element={<HowItWorks />} />
            <Route path="/system" element={<SystemStatus />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/new-analysis" element={<NewAnalysis />} />
            <Route path="/runs/:runId" element={<RunStatusPage />} />
            <Route path="/runs/:runId/results" element={<RunResultsPage />} />
            <Route path="/applications" element={<AvailabilityPage navKey="applications" />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/reliability-lab" element={<ReliabilityLabPage />} />
            <Route path="/reliability-lab/runs/:runId" element={<ReliabilityRunPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
      </RoutedErrorBoundary>
    </AppShell>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={200}>
        <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, '')}>
          <AppRoutes />
        </BrowserRouter>
        <Toaster />
      </TooltipProvider>
    </QueryClientProvider>
  );
}

export default App;
