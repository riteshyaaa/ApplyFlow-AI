import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Lock } from 'lucide-react';
import { getGetFoundationQueryKey, useGetFoundation } from '@workspace/api-client-react';
import { NAV_ITEMS, getAvailabilityCopy, type NavKey } from '@/lib/navigation';
import { usePageMeta } from '@/hooks/use-page-meta';
import { PageHeader, Panel, Tag } from '@/components/af/primitives';

export default function AvailabilityPage({ navKey }: { navKey: NavKey }) {
  const item = NAV_ITEMS.find((i) => i.key === navKey)!;
  const copy = getAvailabilityCopy(navKey)!;
  usePageMeta(copy.title, `${copy.title} arrives in Phase ${item.availableInPhase} of ApplyFlow AI. ${copy.summary}`);
  const foundation = useGetFoundation({ query: { queryKey: getGetFoundationQueryKey(), staleTime: 10 * 60_000 } });
  const milestone = foundation.data?.milestones.find((m) => m.phase === item.availableInPhase);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Not yet available · Phase ${item.availableInPhase}`}
        title={copy.title}
        description={copy.summary}
      />
      <div className="rise grid gap-5 md:grid-cols-[1.4fr_1fr]" style={{ animationDelay: '60ms' }}>
        <div className="rounded-lg border bg-card p-6 dot-grid" data-testid="status-availability">
          <div className="flex h-9 w-9 items-center justify-center rounded-md border bg-background">
            <Lock className="h-4 w-4 text-muted-foreground" />
          </div>
          <h2 className="mt-4 text-lg font-semibold tracking-tight">Arrives in Phase {item.availableInPhase}</h2>
          <p className="mt-2 max-w-prose text-sm leading-relaxed text-muted-foreground">{copy.whyNotYet}</p>
          <p className="mt-4 text-sm text-muted-foreground">Nothing on this page is collected, stored or simulated today.</p>
          <div className="mt-6 flex flex-wrap gap-2">
            <Link to="/" data-testid="link-back-overview" className="inline-flex h-9 items-center gap-1.5 rounded-md border bg-background px-3 text-sm font-medium transition-colors hover:bg-muted">
              <ArrowLeft className="h-3.5 w-3.5" /> Overview
            </Link>
            <Link to="/how-it-works" data-testid="link-architecture" className="group inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90">
              See the planned architecture <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
            </Link>
          </div>
        </div>
        <div className="space-y-5">
          <Panel title="What this will include" meta={<Tag tone="planned">planned</Tag>}>
            <ul className="space-y-2.5 text-sm">
              {copy.whatWillExist.map((w) => (
                <li key={w} className="flex gap-2.5"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-muted-foreground" />{w}</li>
              ))}
            </ul>
          </Panel>
          <Panel title="Roadmap entry" meta="from /api/v1/foundation">
            {foundation.isLoading ? (
              <div className="h-10 animate-pulse rounded bg-muted" />
            ) : milestone ? (
              <div data-testid="text-milestone">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-muted-foreground">P{milestone.phase}</span>
                  <span className="text-sm font-medium">{milestone.title}</span>
                  <Tag tone={milestone.status === 'available' ? 'ok' : milestone.status === 'planned' ? 'planned' : 'primary'}>{milestone.status}</Tag>
                </div>
                <p className="mt-1.5 text-sm text-muted-foreground">{milestone.description}</p>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">{foundation.isError ? 'Roadmap metadata could not be loaded.' : 'No roadmap entry published for this phase yet.'}</p>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
