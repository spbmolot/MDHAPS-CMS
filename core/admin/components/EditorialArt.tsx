import { useId } from 'react';

/** A landscape unfolding from a book. All artwork is local and decorative. */
export function Flight() {
  return (
    <g>
      <path d="M0 30 114 0 74 83 52 48Z" fill="#fff" />
      <path d="M0 30 114 0 38 42Z" fill="#fafbfc" />
      <path d="M38 42 114 0 53 50 38 70Z" fill="var(--brand)" />
      <path d="m38 70 15-20 11 10Z" fill="var(--brand-ink)" />
      <path d="M53 50 114 0 74 83Z" fill="var(--brand-pale)" />
    </g>
  );
}

function Cypress({
  x,
  y,
  size = 1,
  fill = 'var(--brand-ink)',
}: {
  x: number;
  y: number;
  size?: number;
  fill?: string;
}) {
  return (
    <g transform={`translate(${x},${y}) scale(${size})`}>
      <path d="M0 0v-39" stroke={fill} strokeWidth="3" />
      <path d="M0-16C-24-16-4-130 0-130S23-16 0-16" fill={fill} />
    </g>
  );
}

export function EditorialArt() {
  const prefix = useId();
  return (
    <svg aria-hidden="true" className="w-full" viewBox="0 0 600 630" fill="none">
      <defs>
        <linearGradient id={prefix + 'dawn'} x2="0" y2="1">
          <stop stopColor="var(--brand-light)" />
          <stop offset=".85" stopColor="#ffdfc0" />
        </linearGradient>
        <linearGradient id={prefix + 'dusk'} x2="0" y2="1">
          <stop stopColor="var(--brand-ink)" />
          <stop offset="1" stopColor="var(--brand)" />
        </linearGradient>
        <clipPath id={prefix + 'arch'}>
          <path d="M76 488V267a224 224 0 0 1 448 0v221Z" />
        </clipPath>
        <linearGradient id={prefix + 'page'}>
          <stop stopColor="#fffefa" />
          <stop offset=".68" stopColor="#f5f8f9" />
          <stop offset="1" stopColor="var(--brand-pale)" />
        </linearGradient>
      </defs>
      <path
        d="M62 469V267a238 238 0 1 1 476 0v202"
        stroke="var(--brand)"
        strokeOpacity=".5"
        strokeDasharray="2 6"
      />
      <g clipPath={`url(#${prefix}arch)`}>
        <path className="dark:hidden" fill={`url(#${prefix}dawn)`} d="M40 0h520v544H40z" />
        <path className="hidden dark:block" fill={`url(#${prefix}dusk)`} d="M40 0h520v544H40z" />
        <circle cx="389" cy="237" r="100" stroke="#fff7dc" strokeOpacity=".6" />
        <circle cx="389" cy="237" r="81" fill="#ffe6a8" />
        <path
          d="M303 251h245m-483-59h160m-126 27h62"
          stroke="#fff"
          strokeOpacity=".5"
          strokeWidth="2"
        />
        <path
          d="M-7 169q32-25 66 0 30-48 81-13 29-9 67 13M399 219q18-15 36-11 11-18 36-10 37-41 94 21"
          fill="#fff"
          opacity=".65"
        />
        <path
          d="M41 267Q154 241 236 285T411 285Q488 247 587 258V481H41Z"
          fill="var(--brand-light)"
        />
        <path d="M0 226Q122 224 230 303T547 331L611 491H0Z" fill="var(--brand-mid)" />
        <path d="M30 400C237 414 367 286 572 278V490H30Z" fill="var(--brand)" />
        <path
          d="M215 375Q287 336 359 347C478 367 503 300 570 308V486H215Z"
          fill="var(--brand-mid)"
        />
        <path d="M322 491c-151-109 229-141 27-167 265 27-72 61 45 167Z" fill="#f5c2a7" />
        <Cypress x={148} y={383} size={1.32} />
        <Cypress x={177} y={383} size={0.86} />
        <Cypress x={211} y={386} size={0.59} />
        <Cypress x={439} y={349} size={0.68} />
        <Cypress x={458} y={355} size={0.89} />
        <path d="M0 299q185 23 320 195H0Z" fill="var(--brand-ink)" />
        <path d="M311 498q93-143 289-150v163Z" fill="var(--brand-ink)" />
        <path
          d="M61 253C214 335 317 273 282 209 249 147 173 269 283 229Q326 207 336 145"
          stroke="var(--brand-ink)"
          strokeWidth="2"
          strokeDasharray="6 6"
          strokeLinecap="round"
        />
        <g fill="#fff8e5">
          <path d="M222 80q0 16-14 18 14 1 14 18 2-17 15-18-13-2-15-18M461 172q0 9-8 10 8 1 8 10 1-9 9-10-8-1-9-10" />
          <circle cx="261" cy="121" r="2" />
          <circle cx="291" cy="73" r="3" />
        </g>
      </g>
      <g transform="translate(297 80) rotate(-9 60 40) scale(1.15)">
        <Flight />
      </g>
      <g stroke="var(--brand-mid)" strokeWidth="2.6" strokeLinecap="round">
        <path d="M61 168v34m-17-17h34M535 274v24m-12-12h24M533 112v16m-8-8h16" />
      </g>
      <ellipse cx="304" cy="548" rx="254" ry="24" fill="var(--brand-ink)" opacity=".15" />
      <g fill="var(--brand-ink)">
        <path d="M147 460Q29 380 23 295q61 8 124 165" />
        <path d="M117 457Q30 429 12 386q55 0 105 71" />
        <path d="M153 465q-77-99-41-189 46 56 41 189" />
      </g>
      <g fill="#70cabf">
        <path d="M449 482q23-119 129-174-12 84-129 174" />
        <path d="M480 470q36-82 104-77-36 53-104 77" />
        <path d="M442 472q-7-91 47-166 13 76-47 166" />
      </g>
      <path
        d="M40 314q45 38 98 150m322 13q57-103 102-146"
        stroke="var(--brand-pale)"
        strokeWidth="1.6"
      />
      <path
        d="M40 471Q168 444 300 526 418 443 560 471v64Q410 510 319 562h-38Q184 512 40 535Z"
        fill="var(--brand-ink)"
      />
      <path
        d="M48 466Q168 433 300 509 428 429 552 466v56Q421 503 300 549 176 502 48 522Z"
        fill="var(--brand-light)"
      />
      <path
        d="M52 509Q173 489 300 545 421 484 548 509M52 499Q173 479 300 534 421 471 548 499"
        stroke="#fafafa"
        strokeWidth="3"
      />
      <path
        d="M49 481Q163 440 300 529 425 444 551 481V465Q427 405 300 500 160 408 49 465Z"
        fill="#f8fafb"
      />
      <path d="M57 454Q166 371 300 491v33Q150 426 57 454" fill="var(--brand-pale)" />
      <path d="M58 452Q197 341 300 487v37Q183 396 58 452" fill={`url(#${prefix}page)`} />
      <path d="M542 452Q433 371 300 491v33Q450 426 542 452" fill="var(--brand-pale)" />
      <path d="M542 452Q403 341 300 487v37Q417 396 542 452" fill="#fffdf9" />
      <path d="M391 488q18-13 34-14v105l-17-12-17 21Z" fill="#f58658" />
      <path d="M280 570h40" stroke="var(--brand-mid)" strokeWidth="5" strokeLinecap="round" />
    </svg>
  );
}
