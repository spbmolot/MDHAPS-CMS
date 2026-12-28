function spruce(x: number, y: number, height: number, key: number) {
  return (
    <g key={key} transform={`translate(${x} ${y}) scale(${height / 100})`}>
      <path d="M-1 0l.5-83h1L1 0z" />
      <path d="M0-100l-3 11 1-.5-4 10 3-1-6 11 5-2-8 14 5-2 2 1-10 13 9-3-4 6-8 9 8-2 5-2-9 11-7 4 8-1 9-3-6 8-13 8 11-1 6-2 7-1 12 3 10-1-7-4-9-10 9 2 6-1-6-4-9-11 7 3 6-1-7-6-8-10 6 3 6-1-5-4-7-11 7 2-4-6-4-10 4 3-5-12 1 1z" />
    </g>
  );
}

export function CabinArt() {
  return (
    <svg width="100%" viewBox="0 0 540 380" aria-hidden="true" style={{ display: 'block' }}>
      <g style={{ clipPath: 'inset(0 round 36px) view-box' }}>
        <path fill="#a9bfaf" d="M0 0h540v380H0z" />
        <path fill="#cbd1b7" d="M0 63Q125 21 297 54T540 41v195H0z" />
        <path fill="#ead9b4" d="M0 109Q69 86 200 78T540 94v108H0z" />
        <circle cx="143" cy="81" r="44" fill="#ffe5b2" opacity=".55" />
        <circle cx="143" cy="81" r="30" fill="#fff0c9" />
        <path
          fill="#fff2d2"
          opacity=".68"
          d="M38 76l95-2 35 2zm57 17 52-4 81 3zm202-31 57-3 76 2z"
        />
        <path
          fill="none"
          stroke="#495e50"
          strokeWidth="1.6"
          strokeLinecap="round"
          d="M208 52q5-1 9 3 3-6 8-7m-30 15q4 0 6 3 2-4 6-5m49-24q5-1 8 3 2-4 7-6"
        />
        <path
          fill="#a0ad98"
          d="M0 93l68 17 66 32 77-32 49 1 28-17 33-6 60-38 44 15 32 19 83 11v120H0z"
        />
        <path fill="#829b89" d="M0 101l76 15 62 38 80-22 32 5 67-28 43-4 60-26 34-7 86-35v190H0z" />
        <path fill="#d5d9be" opacity=".65" d="M0 120q137 13 226 29t314-45v88H0z" />
        <g fill="#698875">
          {Array.from({ length: 52 }, (_, i) =>
            spruce(i * 10.8, 211, 54 + ((i * 29) % 37) + Math.abs(i - 23), i)
          )}
        </g>
        <path fill="#afbfaa" d="M0 132q128 17 187 46t353-30v73H0z" />
        <g fill="#436b5b">
          {Array.from({ length: 34 }, (_, i) =>
            spruce(i * 16.5, 237, 45 + ((i * 59) % 53) + Math.abs(i - 17) * 2, i)
          )}
        </g>
        <path fill="#90a997" opacity=".75" d="M0 185q128 35 257 21t283-43v88H0z" />
        <g fill="#214e42">
          {[
            [2, 191],
            [37, 147],
            [81, 181],
            [119, 109],
            [133, 120],
            [168, 89],
            [370, 158],
            [407, 138],
            [446, 203],
            [478, 171],
            [532, 190],
          ].map(([x, h], i) => spruce(x, 249, h, i))}
        </g>
        <path
          fill="#d4debd"
          opacity=".23"
          d="M0 178q82-6 201 20l-74-2 59 16-115-15zm340-11 53-14-49 3 196-41v15l-89 21 25 1z"
        />
        <path fill="#456d5b" d="M0 226l74-10 77 11 108-7 93-3 66 10 122-29v84H0z" />
        <path fill="#639184" d="M0 244h540v136H0z" />
        <path
          fill="#376456"
          d="M0 244h540v73l-86-25 15-3-46-2 21-6-69-7 24-4-54-2-54 18-4-6-57 54-45-58-65 5 37 5-64 8 31 3L0 336z"
        />
        <path
          fill="#89aa95"
          d="M0 334l171-13 58 11 78-17 187-5-204 20-35 13-178 10zm42-26 95-10 77-2-50 6zm263-17 62-4 33 2-71 4z"
        />
        <path
          fill="#f0ac62"
          d="M177 273l111-2-6 4-90 2zm38 11-27-3 85-1-10 4zm-9 4 77-1-20 3-68 1zm5 8 50-1-5 3-38 1zm5 6 42 1-8 2h-29zm9 8h26l-9 3h-24zm3 10h18l-5 2h-16z"
        />
        <path
          fill="#c5d4b0"
          d="M54 315l99-4-41 4zm83 15 76-3-30 4zm135-25 87-3-22 3zm-12 45 134-7-42 6zm122-37 82-3-28 4z"
        />
        <path
          fill="#193a32"
          d="M0 231l58-6 24 12 54-11 31 14 135-9 114-12 124 10v33l-63 3-48-11-84 4-64 10-130 2-53-14-98 10z"
        />
        {/* Timber deck and foundation */}
        <path fill="#80553a" d="M146 249l248-25 26 17-116 20-158-3z" />
        <path fill="#db9956" d="M146 249l160 3 114-14v4l-114 14-160-3z" />
        <path fill="#182c2a" d="M158 249L230 98l108-12 63 126v26l-98 13z" />
        <path fill="#9a5932" d="M170 248l60-128 63 130z" />
        <path fill="#ffbf69" d="M179 243l51-112 54 113z" />
        <path fill="#ffe3a2" d="M211 177l19-46 22 46zm-12 31 10-23h29v23zm50 7h17l12 28h-29z" />
        <path fill="#b65d2e" d="M188 229h32v-8h14v22h-52zm59 2 20-5 9 16h-29z" />
        <path fill="#553723" d="M190 235h28v-6h9v15h-40zm64-3h13v11h-13z" />
        <path stroke="#583923" strokeWidth="1.6" d="M216 185v14m38 16v11" />
        <path fill="#fff5c3" d="M209 204l5-6h4l5 6z" />
        <path
          stroke="#342e22"
          strokeWidth="4"
          d="M230 127v119m-24-64h49m-63 30h82m-69 0v31m49-31v32"
        />
        <path fill="#ab693e" d="M319 221l73-10v25l-73 9z" />
        <path fill="#ffb554" d="M325 224l22-3v17l-22 3zm30-4 26-4v17l-26 4z" />
        <path stroke="#442f21" strokeWidth="3" d="M337 219v22m32-28v23" />
        {/* Folded standing seam roof */}
        <path
          fill="#fbf0cf"
          opacity=".52"
          d="M288 74c-4-19 39-18 35-31-2-7-19-11-5-23-6 13 20 13 15 28-4 13-42 12-40 26z"
        />
        <path fill="#142b29" d="M283 122V73l17-2v48z" />
        <path fill="#5e7569" d="M283 73l5 2v34l-5-6z" />
        <path fill="#284440" d="M230 99l113-14 78 129-111 14z" />
        <path
          stroke="#47635a"
          strokeWidth="1.4"
          d="M242 98l80 128m-67-130 80 128m-67-130 80 128M281 92l80 129M294 91l79 128M307 90l79 127M320 89l79 127M333 87l78 128"
        />
        <path fill="#101f20" d="M310 224l111-14v7l-113 16z" />
        <path fill="#d4a366" d="M144 243l86-148 85 137-9 2-76-126-76 137z" />
        <path fill="#172e2a" d="M150 247l80-144 84 144-13 4-71-132-68 130z" />
        <path fill="#ffcd7a" d="M164 246l66-127 69 129-4 1-65-122-62 120z" />
        <path fill="#a86f42" d="M211 254h46v5h-46zm-5 7h56v4h-56zm-6 6h68v4h-68z" />
        <path stroke="#ebbe77" strokeWidth="1.5" d="M211 255h46m-51 6h56m-62 6h68" />
        <path
          fill="#203f34"
          d="M0 228l92 4 32 12 15 18-78 12L0 278zm540 9-61-10-73 12-37 19 121 7 50 18z"
        />
        <path fill="#4e6549" d="M18 253l38-22 30-2 31 17-15 6-29-8zm380-2 34-19 43 3 30 14-55-8z" />
        <g fill="#12382f">
          {spruce(59, 268, 258, 0)}
          {spruce(7, 287, 186, 1)}
          {spruce(112, 255, 84, 2)}
          {spruce(499, 281, 275, 3)}
          {spruce(453, 256, 119, 4)}
        </g>
        <path
          fill="#153e36"
          d="M0 272l68 13 54 39 70 17-82 9-11 30H0zm540 12-57 14-40 30-69 25-104 27h270z"
        />
        <path fill="#0e3029" d="M0 295q62 14 107 47l73 17 80 21H0zm540 7-78 36-65 11-74 31h217z" />
        <g fill="none" stroke="#77905d" strokeWidth="2" strokeLinecap="round">
          <path d="M104 345l-18-37m19 36-4-25m5 23 8-22m-19 20-25-21m372 33 9-35m-6 32 24-24m-33 28-5-27m37 17 15-25" />
        </g>
      </g>
    </svg>
  );
}
