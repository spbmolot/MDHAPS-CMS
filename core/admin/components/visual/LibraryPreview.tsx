import type { FieldValues } from '../../lib/fieldValues';
import { isBlockDesign } from '../../../../packages/visual/design';

// These small diagrams use only validated colours and geometry. A saved layout may
// contain private drafts, images or stale markup; never render any of it here.
function Row({ block, y, height }: { block: FieldValues; y: number; height: number }) {
  const design = isBlockDesign(block._design) ? block._design : {};
  const ink = design.color ?? 'var(--primary)';
  const kind = block.type;
  const compact = height < 25;
  const middle = height / 2;
  const columnCount = design.columns ?? 3;
  const width = 90 / columnCount;
  function figure() {
    if (kind === 'container') {
      const tracks = design.tracks ?? [1, 1];
      const total = tracks.reduce((n, w) => n + w, 0);
      return tracks.map((w, i) => {
        const start = tracks.slice(0, i).reduce((n, value) => n + value, 0);
        const size = (w * 92) / total;
        return (
          <g key={i} transform={`translate(${4 + (92 * start) / total} 0)`}>
            <rect
              x={1}
              width={size - 2}
              y={height * 0.09}
              height={height * 0.82}
              rx={1}
              opacity=".18"
            />
            <rect
              x={size * 0.16}
              width={size * 0.48}
              y={height * 0.25}
              height={height * 0.19}
              rx=".8"
            />
            <rect
              x={size * 0.16}
              width={size * 0.68}
              y={height * 0.58}
              height={height * 0.11}
              rx=".6"
              opacity=".6"
            />
          </g>
        );
      });
    }
    if (kind === 'hero')
      return (
        <>
          <rect x={6} y={middle - height * 0.23} width={42} height={height * 0.13} rx={1.5} />
          <rect x={6} y={middle} width={33} height={height * 0.07} rx={1} opacity=".5" />
          <rect
            x={6}
            y={middle + height * 0.17}
            width={19}
            height={height * 0.1}
            rx={1}
            opacity=".8"
          />
          <rect x={56} y={height * 0.12} width={38} height={height * 0.76} rx={2} opacity=".16" />
          <circle cx={83} cy={height * 0.31} r={Math.min(4, height * 0.12)} opacity=".8" />
          <path
            d={`M58 ${height * 0.8}L70 ${height * 0.3}L79 ${height * 0.62}L85 ${middle}L92 ${height * 0.8}Z`}
            opacity=".65"
          />
        </>
      );
    if (kind === 'faq')
      return [0, 1, 2].map((i) => (
        <g key={i} transform={'translate(0 ' + height * (0.2 + i * 0.3) + ')'}>
          <rect x={7} y={-height * 0.03} width={i === 1 ? 59 : 44} height={height * 0.06} rx={1} />
          {!compact && <path d="M85 0h7M88.5 -3.5v7" stroke={ink} strokeWidth="1.5" />}
          <rect x={7} y={height * 0.12} width={85} height=".8" opacity=".25" />
        </g>
      ));
    if (kind === 'quote')
      return (
        <>
          <path
            transform={`translate(8 ${height * 0.3}) scale(${compact ? 0.5 : 1} ${height / 48})`}
            d="M0 21V12Q0 1 10 0L10 4Q5 5 5 12H10V21ZM14 21V12Q14 1 24 0L24 4Q19 5 19 12H24V21Z"
          />
          <rect x={39} y={height * 0.3} width={52} height={height * 0.08} rx="1" />
          <rect x={39} y={height * 0.46} width={42} height={height * 0.08} rx="1" opacity=".7" />
          <rect x={39} y={height * 0.67} width={23} height={height * 0.05} rx="1" opacity=".5" />
        </>
      );
    if (kind === 'cta')
      return (
        <>
          <rect x={7} y={middle - height * 0.11} width={46} height={height * 0.09} rx={1} />
          <rect
            x={7}
            y={middle + height * 0.05}
            width={34}
            height={height * 0.06}
            rx={1}
            opacity=".5"
          />
          <rect x={64} y={middle - height * 0.15} width={28} height={height * 0.3} rx={2} />
        </>
      );
    if (['features', 'gallery', 'service_grid', 'pricing', 'stats', 'steps'].includes(String(kind)))
      return Array.from({ length: columnCount }, (_, i) => (
        <g key={i} transform={'translate(' + (5 + i * width) + ' 0)'}>
          {kind === 'stats' ? (
            <>
              <rect x={2} width={width * 0.65} y={height * 0.26} height={height * 0.28} rx={1.5} />
              <rect
                x={2}
                width={width * 0.8}
                y={height * 0.67}
                height={height * 0.07}
                rx={1}
                opacity=".6"
              />
            </>
          ) : kind === 'steps' ? (
            <>
              <circle cx={width / 2} cy={height * 0.35} r={Math.min(6, height * 0.22)} />
              <rect
                x={3}
                width={width - 6}
                y={height * 0.66}
                height={height * 0.06}
                rx={1}
                opacity=".6"
              />
            </>
          ) : (
            <>
              <rect
                x={1}
                width={width - 3}
                y={height * 0.1}
                height={height * 0.8}
                rx={2}
                opacity={kind === 'pricing' && i === 1 ? 0.32 : 0.15}
              />
              <rect
                x={4}
                width={width - 10}
                y={height * 0.22}
                height={height * (kind === 'gallery' ? 0.55 : 0.12)}
                rx={1}
              />
              {!compact && kind !== 'gallery' && (
                <>
                  <rect
                    x={4}
                    width={width - 12}
                    y={height * 0.45}
                    height={height * 0.07}
                    rx={1}
                    opacity=".55"
                  />
                  <rect
                    x={4}
                    width={width - 10}
                    y={height * 0.65}
                    height={height * (kind === 'pricing' ? 0.14 : 0.07)}
                    rx={1}
                    opacity={kind === 'pricing' ? 1 : 0.55}
                  />
                </>
              )}
            </>
          )}
        </g>
      ));
    return (
      <>
        <rect x={12} y={height * 0.22} width={42} height={height * 0.12} rx={1} />
        {[0, 1, 2].map((i) => (
          <rect
            key={i}
            x={12}
            y={height * (0.45 + i * 0.14)}
            width={i === 2 ? 49 : 75}
            height={height * 0.06}
            opacity=".55"
            rx={1}
          />
        ))}
      </>
    );
  }
  return (
    <g transform={'translate(0 ' + y + ')'} fill={ink}>
      <rect
        width={100}
        height={height}
        rx={3}
        fill={design.background || ink}
        opacity={design.background ? 1 : 0.07}
      />
      {figure()}
    </g>
  );
}

export default function LibraryPreview({ blocks }: { blocks: FieldValues[] }) {
  const rows = blocks.slice(0, 5);
  const step = 68 / Math.max(1, rows.length);
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      width="74"
      height="54"
      viewBox="0 0 100 66"
      className="shrink-0 rounded-lg border border-border bg-surface p-1 rtl:-scale-x-100"
    >
      {rows.map((block, i) => (
        <Row key={i} block={block} y={i * step} height={step - 2} />
      ))}
    </svg>
  );
}
