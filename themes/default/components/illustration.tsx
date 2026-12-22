import { useId } from 'react';

interface Motifs {
  dots: string;
  spark: string;
}

// Use inline SVGs so the artwork changes with the reader's palette.
// Scope paint servers to each instance, even when two posts share a cover.
export function Illustration({
  name,
  className,
}: {
  name: keyof typeof prints;
  className: string;
}) {
  const id = useId();
  const workshop = name === 'workshop';
  const spacing = workshop ? 7 : 6;
  const Art = prints[name];
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      className={className}
      viewBox={workshop ? '0 0 660 436' : '0 0 540 320'}
      preserveAspectRatio={workshop ? 'xMidYMid meet' : 'xMidYMid slice'}
      fill="none"
    >
      <defs>
        <pattern id={id + '-dots'} width={spacing} height={spacing} patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r={workshop ? 1.15 : 1} fill="var(--brand-ink)" />
        </pattern>
        <path id={id + '-spark'} d="M0-22C1-7 5-2 20 0 5 2 1 7 0 22-1 7-5 2-20 0-5-2-1-7 0-22Z" />
      </defs>
      <Art dots={`url(#${id}-dots)`} spark={`#${id}-spark`} />
    </svg>
  );
}

const prints = {
  workshop: ({ dots, spark }: Motifs) => (
    <>
      <ellipse
        cx="335"
        cy="208"
        rx="245"
        ry="184"
        fill="var(--brand-pale)"
        transform="rotate(-12 335 208)"
      />
      <circle cx="170" cy="146" r="100" fill={dots} opacity=".46" />
      <path
        d="M143 245C30 275-4 332 100 354c120 26 481-9 536-131 22-50-20-93-99-96"
        stroke="var(--brand)"
        strokeWidth="2"
      />
      <path
        d="M415 44q50-41 98-18"
        stroke="var(--brand-mid)"
        strokeWidth="2"
        strokeDasharray="5 6"
      />
      <use href={spark} x="519" y="29" fill="#ff8654" />
      <use href={spark} x="56" y="213" fill="var(--brand)" />
      <use href={spark} transform="translate(109 56) scale(.72)" fill="#ff8654" />
      <use href={spark} transform="translate(607 268) scale(.66)" fill="var(--brand-ink)" />
      <ellipse cx="341" cy="370" rx="231" ry="19" fill="var(--brand)" opacity=".2" />

      <g
        transform="rotate(-8 314 220)"
        stroke="var(--brand-ink)"
        strokeLinejoin="round"
        strokeWidth="3"
      >
        <path d="m124 133-39 180 201 52q15 17 36 1l208-58-26-180Z" fill="var(--brand-ink)" />
        <path d="m115 127-34 174 207 58q15 16 36 0l204-61-23-174Z" fill="var(--brand)" />
        <path d="m119 132-24 157 206 61q10 5 20-2l194-60-21-163Z" fill="var(--brand-light)" />
        <path
          d="M98 278q115-12 209 65 61-65 203-62m-410-14q114-17 207 68 54-66 203-63"
          strokeWidth="1.7"
        />
        <path d="M100 273q120 9 211 69l4-185Q204 80 123 100Z" fill="#fffbf1" />
        <path d="M490 84q-115-8-175 73l-4 185q61-69 197-79Z" fill="#fffdf7" />
        <path
          d="M315 157q51-73 111-72-66 20-87 131l-28 126Z"
          fill="var(--brand-pale)"
          stroke="none"
        />
        <path d="m153 135 1 81q55 4 116 49l5-93q-55-34-122-37Z" fill="#ff9253" stroke="none" />
        <circle cx="242" cy="190" r="17" fill="#fff4b5" stroke="none" />
        <path
          d="M153 213q19-51 51-25 23 21 67 38l-1 39q-66-41-117-45Z"
          fill="var(--brand)"
          stroke="none"
        />
        <path d="M153 220q56-6 117 45l1-28q-50-47-118-17Z" fill="var(--brand-ink)" stroke="none" />
        <path
          d="M151 238q43 4 112 43m-114-31q44 6 81 27M367 231q37-32 106-33m-107 50q37-33 108-33m-108 49q39-31 110-33m-110 50q18-18 65-26"
          strokeWidth="5"
        />
        <path
          d="M365 189q40-61 105-64m-106 78q45-58 107-60"
          stroke="var(--brand-mid)"
          strokeWidth="9"
        />
        <path d="m218 311-3 74-16-18-19 7 4-80q19 6 34 17Z" fill="#ff8451" />
        <path
          d="M414 310q77 8 119 54 26 26-27 36m53-91 30 17"
          stroke="var(--brand-mid)"
          strokeWidth="2.5"
          strokeDasharray="6 6"
        />
      </g>

      <g
        transform="translate(193 58) rotate(-12)"
        stroke="var(--brand-ink)"
        strokeWidth="3"
        strokeLinejoin="round"
      >
        <rect width="98" height="98" x="6" y="7" rx="9" fill="var(--brand-ink)" />
        <rect width="98" height="98" rx="9" fill="#a7ead2" />
        <path
          fill="var(--brand-ink)"
          stroke="none"
          d="M17 79v-4c6 0 8-4 10-10l19-46h10l21 50c1 4 3 5 9 6v4H51v-4c9 0 11-1 8-8l-3-9H36l-3 8c-2 6-1 8 8 9v4Zm21-26h16l-8-21Z"
        />
      </g>

      <g
        transform="translate(523 54) rotate(37)"
        stroke="var(--brand-ink)"
        strokeLinejoin="round"
        strokeWidth="3.5"
      >
        <path d="M2 45V12q0-13 14-13h27q14 0 14 13v33Z" fill="#ff8c63" />
        <path d="M2 32h55v197l-27 61L2 229Z" fill="#ffdd94" />
        <path d="M3 50h53v181l-18-6-9 10-13-10-13 6Z" fill="#ffb646" />
        <path d="M38 50v175l18 6V50Z" fill="#ff844e" />
        <path d="M3 50v181l13-6V50Z" fill="#ffde9a" />
        <path d="m20 269 10 21 9-21Z" fill="var(--brand-ink)" />
        <rect y="32" width="59" height="20" rx="3" fill="var(--brand-pale)" />
        <path d="M1 41h57" strokeWidth="1.5" />
      </g>
      <use href={spark} x="580" y="116" fill="var(--brand)" />
      <path d="M210 411q67 21 136 3" stroke="var(--brand)" strokeWidth="3" strokeLinecap="round" />
    </>
  ),
  calendar: ({ dots, spark }: Motifs) => (
    <>
      <path fill="color-mix(in srgb, var(--brand-pale) 24%, #ffdf8e)" d="M0 0h540v320H0z" />
      <circle
        cx="260"
        cy="165"
        r="128"
        fill="color-mix(in srgb, var(--brand-light) 24%, #ffc769)"
      />
      <circle cx="337" cy="156" r="108" fill={dots} opacity=".52" />
      <path d="M104 139q-106 167 195 105t117-172" stroke="#bf6526" strokeWidth="2" />
      <use href={spark} x="98" y="77" fill="var(--brand-ink)" />
      <use href={spark} x="446" y="168" fill="#fffaf0" />
      <g
        stroke="var(--brand-ink)"
        strokeWidth="3.5"
        transform="rotate(-9 270 160)"
        strokeLinecap="round"
      >
        <rect x="143" y="68" width="232" height="190" fill="var(--brand-ink)" rx="15" />
        <rect x="137" y="61" width="232" height="190" fill="#fffcf0" rx="15" />
        <path d="M137 108V76a15 15 0 0 1 15-15h202a15 15 0 0 1 15 15v32Z" fill="#fe8150" />
        <path d="M174 47v32m52-32v32m52-32v32m52-32v32" strokeWidth="11" />
        <path
          d="M171 142h.1m39 0h.1m39 0h.1m39 0h.1m39 0h.1m-156 36h.1m39 0h.1m39 0h.1m-79 36h.1m39 0h.1"
          strokeWidth="15"
        />
        <circle cx="250" cy="178" r="16" fill="var(--brand)" />
        <circle cx="354" cy="231" r="58" fill="var(--brand-ink)" />
        <circle cx="351" cy="226" r="58" fill="var(--brand-mid)" />
        <path d="M351 190v36l24 14" strokeWidth="8" stroke="#fffaf1" />
      </g>
    </>
  ),
  camera: ({ dots, spark }: Motifs) => (
    <>
      <path fill="color-mix(in srgb, var(--brand-pale) 35%, #ffcaad)" d="M0 0h540v320H0z" />
      <circle
        cx="276"
        cy="160"
        r="130"
        fill="color-mix(in srgb, var(--brand-light) 25%, #ff9f94)"
      />
      <circle cx="158" cy="161" r="92" fill={dots} opacity=".52" />
      <path
        d="M109 94q-46 4-56 68Q49 288 320 235T449 79"
        stroke="var(--brand-mid)"
        strokeWidth="2"
      />
      <use href={spark} x="123" y="66" fill="#fff9ea" />
      <use href={spark} x="443" y="227" fill="var(--brand)" />
      <g
        transform="rotate(9 271 154)"
        strokeWidth="3"
        strokeLinejoin="round"
        stroke="var(--brand-ink)"
      >
        <rect x="143" y="88" width="269" height="165" rx="18" fill="var(--brand-ink)" />
        <rect x="151" y="71" width="46" height="26" rx="5" fill="#ff8c56" />
        <path
          d="M137 98q0-15 16-15h58l20-31h80l20 31h60q16 0 16 16v133q0 16-16 16H153q-16 0-16-16Z"
          fill="#fff9eb"
        />
        <path d="M137 129h270v86H137Z" fill="var(--brand)" />
        <path d="M160 149v45m9-45v45m9-45v45M252 74h39" strokeWidth="4" strokeLinecap="round" />
        <path d="M352 96h34v20h-34Z" fill="#a7e8cf" />
        <circle cx="275" cy="163" r="75" fill="var(--brand-ink)" />
        <circle cx="271" cy="159" r="75" fill="#fff9eb" />
        <circle cx="271" cy="159" r="61" fill="var(--brand-ink)" />
        <circle cx="271" cy="159" r="40" fill="var(--brand)" stroke="var(--brand-light)" />
        <circle cx="271" cy="159" r="25" fill="var(--brand-ink)" />
        <circle cx="253" cy="141" r="13" fill="#fffcf0" stroke="none" />
        <circle cx="292" cy="173" r="6" fill="#fffcf0" stroke="none" />
        <path d="m384 63 16-25m-32 18V37m31 40 26-10" strokeWidth="5" strokeLinecap="round" />
      </g>
    </>
  ),
  frame: ({ dots, spark }: Motifs) => (
    <>
      <path fill="var(--brand-pale)" d="M0 0h540v320H0z" />
      <circle cx="272" cy="165" r="133" fill="var(--brand-light)" />
      <circle cx="391" cy="120" r="80" fill={dots} opacity=".6" />
      <path
        d="M164 99C54 63-10 195 92 239s349-62 375-93q42-51-9-66"
        stroke="var(--brand-mid)"
        strokeWidth="2"
      />
      <use href={spark} x="462" y="236" fill="var(--brand-mid)" />
      <use href={spark} x="104" y="54" fill="#fff9ed" />
      <use href={spark} x="425" y="66" fill="#fff9ed" />
      <g
        transform="translate(269 156) rotate(-10)"
        stroke="var(--brand-ink)"
        strokeWidth="3"
        strokeLinejoin="round"
      >
        <rect
          x="-128"
          y="-85"
          width="245"
          height="184"
          fill="var(--brand-mid)"
          rx="8"
          transform="rotate(-8)"
        />
        <rect
          x="-126"
          y="-95"
          width="245"
          height="184"
          fill="#ffad77"
          rx="6"
          transform="rotate(-8)"
        />
        <rect x="-113" y="-88" width="242" height="186" rx="5" fill="var(--brand-ink)" />
        <rect x="-118" y="-94" width="242" height="186" rx="5" fill="#fffaf0" />
        <path fill="#ff9254" d="M-103-79h212V57h-212z" />
        <circle cx="54" cy="-35" r="28" fill="#fff0ac" stroke="none" />
        <path d="m-103 16 64-59 68 67 44-36 36 38v31h-212Z" fill="var(--brand)" stroke="none" />
        <path d="M-103 27q55-49 141 5 41-15 71 7v18h-212Z" fill="var(--brand-ink)" stroke="none" />
        <path d="M-103 57c88-53 111 10 212-38v38Z" fill="#9de4cc" stroke="none" />
        <path d="M-103-79h212V57h-212z" />
        <path
          d="M-91-48v-19h19m151 0h18v19M-91 26v19h19m151 0h18V26"
          stroke="#fff"
          strokeWidth="4"
        />
        <circle r="3" cy="74" fill="#f58047" stroke="none" />
        <path d="M70 15 82 92l16-21 23 35 17-12-23-32 26-6Z" fill="var(--brand-ink)" />
        <path d="M70 9 82 86l16-21 23 35 17-12-23-32 26-6Z" fill="#fffaf0" />
      </g>
      <path
        d="m409 117 20-12m-21 25 20 3m-29-27 8-20"
        stroke="var(--brand-ink)"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </>
  ),
  dashboard: ({ dots, spark }: Motifs) => (
    <>
      <path fill="color-mix(in srgb, var(--brand-pale) 24%, #bdddf7)" d="M0 0h540v320H0z" />
      <circle
        cx="255"
        cy="146"
        r="127"
        fill="color-mix(in srgb, var(--brand-light) 24%, #98c4fb)"
      />
      <circle cx="190" cy="161" r="102" fill={dots} opacity=".55" />
      <use href={spark} x="93" y="63" fill="var(--brand-mid)" />
      <use href={spark} x="444" y="211" fill="#ffa16c" />
      <path d="M44 208q-1 90 236 46t190-145" stroke="var(--brand-mid)" strokeWidth="2" />
      <g
        transform="rotate(-7 270 160)"
        stroke="var(--brand-ink)"
        strokeWidth="3"
        strokeLinejoin="round"
      >
        <rect x="143" y="71" width="262" height="192" fill="var(--brand-ink)" rx="12" />
        <rect x="136" y="64" width="262" height="192" fill="#fff9ef" rx="12" />
        <path d="M136 93V76q0-12 12-12h238q12 0 12 12v17Z" fill="var(--brand)" />
        <path d="M154 79h.1m14 0h.1m14 0h.1" strokeWidth="7" strokeLinecap="round" />
        <path d="M170 227v-31h32v31m20 0v-56h32v56m20 0v-72h32v72m20 0v-99h32v99" fill="#a8dfc8" />
        <path d="M160 227h211" />
        <path d="m174 162 57-35 57 3 82-80h-37m37 0v38" stroke="#ef6c34" strokeWidth="11" />
      </g>
      <use href={spark} x="458" y="74" fill="#fffaf0" />
    </>
  ),
  key: ({ dots, spark }: Motifs) => (
    <>
      <path fill="color-mix(in srgb, var(--brand-pale) 24%, #b0e5dd)" d="M0 0h540v320H0z" />
      <circle
        cx="267"
        cy="165"
        r="122"
        fill="color-mix(in srgb, var(--brand-light) 24%, #79d1c4)"
      />
      <circle cx="164" cy="161" r="82" fill={dots} opacity=".52" />
      <path
        d="M103 87q-77 23-43 107t242 45q213-39 166-131Q433 53 374 88"
        stroke="var(--brand-mid)"
        strokeWidth="2"
      />
      <use href={spark} x="95" y="85" fill="var(--brand)" />
      <use href={spark} x="358" y="60" fill="#fff9eb" />
      <g stroke="var(--brand-ink)" strokeLinejoin="round" strokeWidth="3.5">
        <g transform="rotate(-11 216 169)">
          <path d="M168 143V99a51 51 0 0 1 102 0v44h-23v-44a28 28 0 0 0-56 0v44Z" fill="#fff9eb" />
          <rect x="148" y="121" width="154" height="138" rx="15" fill="var(--brand-ink)" />
          <rect x="142" y="115" width="154" height="138" rx="15" fill="var(--brand)" />
          <path d="M210 186a22 22 0 1 1 18 0l6 32h-30Z" fill="#fff9eb" />
        </g>
        <g transform="rotate(27 363 170)">
          <path
            d="M350 155a48 48 0 1 1 32 0v94h-48v-21h17v-15h-17v-23h16Z"
            fill="var(--brand-ink)"
          />
          <path d="M344 152a48 48 0 1 1 32 0v94h-48v-21h17v-15h-17v-23h16Z" fill="#ffb261" />
          <circle
            cx="360"
            cy="99"
            r="17"
            fill="color-mix(in srgb, var(--brand-pale) 24%, #b0e5dd)"
          />
        </g>
      </g>
    </>
  ),
  letters: ({ dots, spark }: Motifs) => (
    <>
      <path fill="color-mix(in srgb, var(--brand-pale) 24%, #acdfd3)" d="M0 0h540v320H0z" />
      <circle
        cx="265"
        cy="165"
        r="126"
        fill="color-mix(in srgb, var(--brand-light) 24%, #78ccbc)"
      />
      <circle cx="170" cy="183" r="89" fill={dots} opacity=".45" />
      <path
        d="M58 173Q13 268 248 257T481 133q-2-43-63-30"
        stroke="var(--brand-mid)"
        strokeWidth="2"
      />
      <g stroke="var(--brand-ink)" strokeWidth="3">
        <g transform="translate(110 95) rotate(-14)">
          <rect width="166" height="169" x="6" y="6" rx="18" fill="var(--brand-ink)" />
          <rect width="166" height="169" rx="18" fill="#ffae64" />
          <path
            transform="translate(-9 -10) scale(1.82)"
            fill="var(--brand-ink)"
            stroke="none"
            d="M17 79v-4c6 0 8-4 10-10l19-46h10l21 50c1 4 3 5 9 6v4H51v-4c9 0 11-1 8-8l-3-9H36l-3 8c-2 6-1 8 8 9v4Zm21-26h16l-8-21Z"
          />
        </g>
        <g transform="translate(278 64) rotate(13)">
          <rect width="150" height="166" x="5" y="7" rx="17" fill="var(--brand-ink)" />
          <rect width="150" height="166" rx="17" fill="var(--brand-mid)" />
          <path
            fill="#fffceb"
            fillRule="evenodd"
            stroke="none"
            d="M25 135v-6q10 0 16-12l14-28q-24-6-24-28 0-30 47-30h51v6q-13 0-13 8v76q0 8 13 8v6H78v-6q12 0 12-8V93H80l-21 42Zm65-50V39H79q-21 0-21 23 0 23 20 23Z"
          />
        </g>
        <path
          d="M307 253q-39 38-92 20l17-10m-17 10 12 19M205 43q34-27 76-7l-15 6m15-6-6-15"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      </g>
      <use href={spark} x="440" y="218" fill="#fffdf2" />
      <use href={spark} x="100" y="75" fill="var(--brand-mid)" />
    </>
  ),
  conversation: ({ dots, spark }: Motifs) => (
    <>
      <path fill="color-mix(in srgb, var(--brand-pale) 24%, #ffceac)" d="M0 0h540v320H0z" />
      <circle
        cx="256"
        cy="169"
        r="131"
        fill="color-mix(in srgb, var(--brand-light) 24%, #ffac7a)"
      />
      <circle cx="364" cy="169" r="92" fill={dots} opacity=".58" />
      <path d="M43 176q6 111 196 80t242-145q17-65-94-32" stroke="#bb6345" strokeWidth="2" />
      <g
        transform="rotate(-8 270 160)"
        stroke="var(--brand-ink)"
        strokeWidth="3.5"
        strokeLinejoin="round"
      >
        <path
          d="M162 63h121a62 62 0 0 1 0 124h-64l-58 39 4-39h-3a62 62 0 0 1 0-124Z"
          fill="var(--brand-ink)"
        />
        <path
          d="M162 55h121a62 62 0 0 1 0 124h-64l-58 39 4-39h-3a62 62 0 0 1 0-124Z"
          fill="#fff7e6"
        />
        <path d="M146 102h146m-146 24h65" strokeWidth="7" strokeLinecap="round" />
      </g>
      <g
        transform="rotate(9 350 190)"
        stroke="var(--brand-ink)"
        strokeWidth="3.5"
        strokeLinejoin="round"
      >
        <path
          d="M293 133h89a52 52 0 0 1 0 104h-3l8 36-54-36h-40a52 52 0 0 1 0-104Z"
          fill="var(--brand-ink)"
        />
        <path
          d="M293 125h89a52 52 0 0 1 0 104h-3l8 36-54-36h-40a52 52 0 0 1 0-104Z"
          fill="var(--brand-mid)"
        />
        <g fill="#fff8ee" stroke="none">
          <circle cx="295" cy="178" r="11" />
          <circle cx="335" cy="178" r="11" />
          <circle cx="375" cy="178" r="11" />
        </g>
      </g>
      <use href={spark} x="406" y="81" fill="#fff8ee" />
      <use href={spark} x="86" y="220" fill="var(--brand)" />
    </>
  ),
};
