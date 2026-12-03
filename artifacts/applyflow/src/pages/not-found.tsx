import { Link } from 'react-router-dom';
import { usePageMeta } from '@/hooks/use-page-meta';

export default function NotFound() {
  usePageMeta('Page not found', 'This ApplyFlow AI page does not exist.');
  return (
    <div className="rise flex min-h-[60vh] flex-col items-start justify-center">
      <p className="font-mono text-xs text-muted-foreground">HTTP 404</p>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight">No route matches this path.</h1>
      <p className="mt-2 text-sm text-muted-foreground">The address may be mistyped, or it belongs to a later phase that has no page yet.</p>
      <Link to="/" data-testid="link-home" className="mt-6 inline-flex h-9 items-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:opacity-90">Back to overview</Link>
    </div>
  );
}
