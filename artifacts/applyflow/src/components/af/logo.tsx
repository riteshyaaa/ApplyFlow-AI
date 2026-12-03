export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden fill="none">
      <rect x="1" y="1" width="22" height="22" rx="6" className="fill-primary" />
      <path d="M6 15.5h3.2l2.3-7 2.3 7H18" stroke="hsl(var(--primary-foreground))" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="18" cy="15.5" r="1.4" fill="hsl(var(--primary-foreground))" />
    </svg>
  );
}
