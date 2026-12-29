import { useId } from 'react';
import { project } from '../lib/content';

// Original illustrations. Replace the contents of Art with your own CMS media component.
function Architecture({ slug, id }) {
  const coast = slug === 'coast' || slug === 'contact';
  const studio = slug === 'studio' || slug === 'about';
  return (
    <>
      <defs>
        <linearGradient id={id + 'sky'} x2="0" y2="1">
          <stop stopColor={studio ? '#a1bec1' : '#92b2b4'} />
          <stop offset="1" stopColor="#fff1cf" />
        </linearGradient>
        <linearGradient id={id + 'glass'} x2="0.8" y2="1">
          <stop stopColor="#193434" />
          <stop offset="1" stopColor="#6b8073" />
        </linearGradient>
        <g id={id + 'tree'}>
          <path d="M0 0v-150" stroke="#3d3726" strokeWidth="5" />
          <path d="M0-240C5-209 15-166 16-110Q21-22 0-22T-16-105Q-14-184 0-240" fill="#274838" />
          <path d="M0-240C-3-152-8-110 4-46L0-22Q-23-22-16-105Q-12-178 0-240" fill="#405e3a" />
        </g>
        <g id={id + 'shrub'}>
          <circle cx="0" cy="0" r="39" fill="#596837" />
          <circle cx="34" cy="13" r="31" fill="#70804a" />
          <circle cx="71" cy="17" r="22" fill="#495e3e" />
        </g>
      </defs>
      <path fill={'url(#' + id + 'sky)'} d="M0 0h640v500H0z" />
      <circle cx={coast ? 485 : 128} cy="111" r="60" fill="#ffe2a2" />
      <path d="M0 290 130 226l78 46 107-43 92 29 138-74 95 30v155H0z" fill="#6a8780" />
      <path d="M0 252q90-38 175 27l234-18 116 21 115-53v158H0z" fill="#4f6c5d" />
      <path d="M0 287h640v105H0z" fill={coast ? '#477e85' : '#3d5a42'} />
      <path d="M0 374h640v126H0z" fill="#cbbda0" />

      {slug === 'courtyard' ? (
        <>
          <path d="M0 159h640v224H0z" fill="#da9066" />
          <path d="M0 364h640v136H0z" fill="#e7d3ad" />
          <path d="M0 5 198 128v225L0 421z" fill="#ffeace" />
          <path d="M38 136 167 177v159L38 374z" fill={'url(#' + id + 'glass)'} />
          <path d="M0 5 214 121v28L0 50z" fill="#bc7555" />
          <path d="M447 129 640 13v407l-193-67z" fill="#a05438" />
          <path d="M640 53 422 149v24l218-82z" fill="#9b593f" />
          <path d="M504 187 640 144v234l-136-36z" fill={'url(#' + id + 'glass)'} />
          <path d="M0 430 155 369h283L237 431Z" fill="#a8a980" />
          <ellipse cx="310" cy="376" rx="116" ry="23" fill="#81894d" />
          <path d="M301 373q6-84-19-144l-73-59 69 38-6-65 39 123 70-71-59 95v83Z" fill="#4f3b2d" />
          <circle cx="219" cy="145" r="62" fill="#cb562f" />
          <circle cx="322" cy="118" r="86" fill="#b94a21" />
          <circle cx="388" cy="173" r="56" fill="#c24022" />
          <circle cx="295" cy="170" r="67" fill="#d75529" />
          <circle cx="269" cy="115" r="58" fill="#e87132" />
          <circle cx="350" cy="99" r="58" fill="#d75529" />
        </>
      ) : studio ? (
        <>
          <path d="M0 0h640v405H0z" fill="#efcfaa" />
          <path d="M0 0h640L405 89H130z" fill="#ffeacd" />
          <path d="M0 0l130 89v281L0 456z" fill="#b87043" />
          <path d="M130 370h275l235 57v73H0v-44Z" fill="#c7a276" />
          <path d="M405 89 640 0v427l-235-57Z" fill="#dba672" />
          <path d="M172 350V193a94 86 0 0 1 188 0v157Z" fill={'url(#' + id + 'sky)'} />
          <path d="M172 268q88-80 188 12v70H172z" fill="#446449" />
          <path
            d="M227 128v222m78-222v222m-133-145h188m-188 72h188"
            stroke="#fff0d9"
            strokeWidth="8"
          />
          <path d="M172 350h188l258 150H398z" fill="#ffdfac" />
          <path d="M28 107 97 137v130l-69-5Z" fill="#e8d199" />
          <path d="M41 198q21-125 48-21v55z" fill="#a14c34" />
          <path d="M505 15v86" stroke="#233529" strokeWidth="3" />
          <path d="M448 130q11-47 57-47t57 47z" fill="#233529" />
          <path d="m172 308 56-27h258l42 32-6 17-357-8Z" fill="#754c31" />
          <path d="M165 308 228 284h247l53 29Z" fill="#a46c3d" />
          <path
            d="m196 320-28 104m54-102 16 67m248-59 26 99m-56-101-23 66"
            stroke="#563d28"
            strokeWidth="11"
          />
          <path d="M310 298h82l-22-17h-53Z" fill="#fff1d3" />
          <path d="M429 298q-22-5-19-58h47q4 54-28 58" fill="#be522e" />
          <path
            d="M429 243q-38-32-41-58 38 15 41 58-12-50 12-74 10 46-12 74 22-48 67-40-23 39-67 40"
            fill="#274838"
          />
        </>
      ) : coast ? (
        <>
          <path d="M0 233h640v228H0z" fill="#59898d" />
          <path d="M442 240h118l-14 5h-72zm-24 20h221l-88 5H418zm127 31h86l-48 7z" fill="#d8d9ba" />
          <path d="M0 392q98-72 360-56 224-25 280 28v136H0Z" fill="#cfad76" />
          <path d="M0 122 274 221v174L0 440z" fill="#fcdfb3" />
          <path d="M60 190 249 250v125L60 397z" fill={'url(#' + id + 'glass)'} />
          <path d="M274 221 521 168v192l-247 35Z" fill="#ab7b52" />
          <path d="M320 249 484 212v140l-164 25Z" fill="#4e6055" />
          <path d="M320 249 484 212v23l-139 33v104l-25 5Z" fill="#3c392b" />
          <path
            d="M391 253v111m42-119v112M123 200v191m61-155v147"
            stroke="#ebe4cf"
            strokeWidth="6"
          />
          <path d="M0 110 287 212 539 150v32l-252 61L0 141Z" fill="#f7ebc9" />
          <path d="M0 141 287 243 539 182 290 275Z" fill="#67452c" />
          <path d="M0 416 526 356l79 11-452 91H0Z" fill="#efdbb9" />
          <path d="m0 484 624-99 16 115H0Z" fill="#e8c89e" />
          <use href={'#' + id + 'shrub'} x="542" y="375" />
          <use href={'#' + id + 'shrub'} x="21" y="435" />
          <path d="M640 431Q523 446 432 500h208Z" fill="#688052" />
        </>
      ) : (
        <>
          <use href={'#' + id + 'tree'} x="63" y="393" />
          <path d="M-20 275 176 226l185 28v126L-20 420Z" fill="#fff0ce" />
          <path d="M15 304 156 281v104L15 402z" fill={'url(#' + id + 'glass)'} />
          <path d="M223 146 453 65 635 120v269L453 428l-230-31z" fill="#e9d1ae" />
          <path d="M453 65 635 120v269L453 428z" fill="#b39779" />
          <path d="M256 176 423 126v257l-167-14z" fill="#9a7a5b" />
          <path d="M296 207 423 181v188l-127-6z" fill={'url(#' + id + 'glass)'} />
          <path d="M257 176 423 126v55l-127 26z" fill="#75563f" />
          {[320, 355, 390].map((x) => (
            <path key={x} d={'M' + x + ' 166v207'} stroke="#e8d5b0" strokeWidth="4" />
          ))}
          <path d="M237 271 429 241v23l-192 23z" fill="#ffedc9" />
          <path d="M483 132 575 154v85l-92-9z" fill="#233b38" />
          <path d="M489 137 575 157v9l-73-14v79l-13-1z" fill="#171c1b" />
          <path d="M483 274h121v122l-121 23Z" fill="#263b38" />
          {Array.from({ length: 13 }, (_, i) => (
            <path
              key={i}
              d={'M' + (487 + i * 9) + ' 274v' + (142 - i * 1.6)}
              stroke="#996f4e"
              strokeWidth="4"
            />
          ))}
          <path d="M173 66 261 95v286l-88 18z" fill="#b86c46" />
          <path d="M173 66 100 102v287l73 10z" fill="#df9362" />
          <path d="M115 180v-34a22 28 0 0 1 44-14v34z" fill="#75412e" />
          <path d="M70 258 260 225v21L70 276z" fill="#ffdcae" />
          <path d="M173 261 261 246v114z" fill="#844936" />
          <path d="M453 428 635 389l30 4-176 48z" fill="#8c816d" />
          <use href={'#' + id + 'tree'} transform="translate(585 406) scale(1.45)" />
          <use href={'#' + id + 'tree'} transform="translate(627 405) scale(1.15)" />
          <use href={'#' + id + 'shrub'} x="48" y="381" />
          <use href={'#' + id + 'shrub'} x="174" y="395" />
          <use href={'#' + id + 'shrub'} x="555" y="430" />
          <path d="M0 422 318 401 640 457v43H0z" fill="#e9dbbc" />
          <path d="M0 462 236 439 566 500H0z" fill="#63938b" />
          <path d="M0 466 236 443 546 500H0z" fill="#90b6ab" />
          <path d="m80 479 162-15 136 23-121-11-184 13z" fill="#dbe3cc" />
        </>
      )}
      <use href={'#' + id + 'shrub'} x="615" y="484" />
      <path
        d="M4 500q23-82-31-152 56 57 46 106 3-77 83-102-55 34-68 93 54-48 114-32-70 7-92 55 52-23 111-4-53 0-72 36z"
        fill="#1d4534"
      />
    </>
  );
}

function Print({ slug }) {
  const reading = slug === 'reading-room' || slug === 'about';
  const poster = slug === 'poster' || slug === 'contact';
  return (
    <>
      <path fill={reading ? '#edb43e' : '#efe1bd'} d="M0 0h640v500H0z" />
      {slug === 'first-light' ? (
        <>
          <path d="M0 0h640v500H0z" fill="#f29d6e" />
          <circle cx="169" cy="203" r="107" fill="#f7e0a5" />
          <path d="M0 116h133v196h61v-64h84v62h76V123h141V46h145v454H0Z" fill="#2f5373" />
          <path d="M0 321h640v179H0Z" fill="#122441" />
          <path d="M0 39 640 136M640 6 41 165" stroke="#122441" strokeWidth="6" />
          <path
            d="M318 197 276 91l74 94M99 500l161-119m100 0 48 119"
            stroke="#f7dba6"
            strokeWidth="12"
          />
          <path d="M190 224q0-48 49-48h151q39 0 39 48v189H190Z" fill="#d94827" />
          <path d="M210 214h87v91h-87zm104 0h94v91h-94Z" fill="#16385c" />
          <path d="M190 325h239v26H190Z" fill="#f7dba6" />
          <circle cx="250" cy="381" r="15" fill="#f7dba6" />
          <circle cx="370" cy="381" r="15" fill="#f7dba6" />
          <path d="M574 349 628 500H475l-31-140Z" fill="#26405a" />
        </>
      ) : poster ? (
        <>
          {['#18315b', '#557ba8', '#ef4629'].map((color, index) => (
            <g
              key={color}
              transform={
                'translate(' + (18 + index * 115) + ' 70) rotate(' + (index * 17 - 19) + ' 180 180)'
              }
            >
              <path d="M39-10h274v380H39z" fill={color} />
              <circle cx="176" cy="128" r="98" fill="#f5eecf" />
              <path d="M77 129q96-156 198 0-96 156-198 0" fill={color} />
              <circle cx="176" cy="128" r="41" fill="#f5eecf" />
              <path stroke="#f5eecf" strokeWidth="19" d="M77 266h198M77 302h145" />
            </g>
          ))}
        </>
      ) : reading ? (
        <>
          <path
            fill="#152c53"
            d="M0 0h640v46H0zM0 418h640v82H0zM80 0h42v500H80zM531 0h40v500h-40z"
          />
          <path
            fill="#f5ebcd"
            d="M319 260q-65-65-239-72l97 207q95-20 142 16 64-32 148-11l91-222q-170 18-239 82"
          />
          <path fill="#c6a377" d="m319 260 238-82-90 222q-84-21-148 11z" />
          <path
            d="M154 249q107 10 129 42m-106 0 110 29m-86 10 88 16"
            stroke="#152c53"
            strokeWidth="9"
          />
          <path fill="#d64526" d="M368 13v126l-72 50 189-4-84-56V13z" />
          <path fill="#f9e8b1" d="M367 186a20 20 0 1 0 40 0" />
        </>
      ) : (
        <>
          <circle cx="396" cy="189" r="136" fill="#ec5132" />
          <path
            fill="#6184a8"
            d="M0 136h78v175h43V190h125v37h74v64h82V185h38v127h31V192h52v72h61V128h56v372H0z"
          />
          <path
            fill="#1c3d65"
            d="M0 255h190v70h50V168h59l12-83 11 83h26v176h47v-87h67v83h65V155h85v215h28v130H0z"
          />
          {[0, 1, 2, 3, 4, 5, 6].map((i) => (
            <path
              key={i}
              d={
                'M259 ' +
                (194 + i * 18) +
                'h70M547 ' +
                (176 + i * 21) +
                'h45M24 ' +
                (276 + i * 27) +
                'h143'
              }
              stroke="#f3d993"
              strokeWidth="6"
              strokeDasharray="12 10"
            />
          ))}
          <path fill="#122039" d="M0 406q220-201 640-49v143H0z" />
          <path d="M588 374Q226 319 80 500l124 0q21-129 384-126" fill="#ed4c2c" />
          <path
            d="M76 112q36-2 52 25 0-27 39-34-29 14-33 50Q108 118 76 112m113-40q27-1 40 17 0-20 31-25-26 13-28 39Q213 79 189 72"
            fill="#152b50"
          />
        </>
      )}
    </>
  );
}

function Furniture({ slug, id }) {
  const light = slug === 'cove' || slug === 'contact';
  const table = slug === 'line' || slug === 'about';
  return (
    <>
      <defs>
        <linearGradient id={id + 'wood'} x2="1" y2=".35">
          <stop stopColor="#74452d" />
          <stop offset=".25" stopColor="#ce9163" />
          <stop offset=".7" stopColor="#a66339" />
          <stop offset="1" stopColor="#643519" />
        </linearGradient>
        <linearGradient id={id + 'fabric'} x1=".2" x2=".4" y2="1">
          <stop stopColor="#f4edce" />
          <stop offset=".6" stopColor="#d6c3a1" />
          <stop offset="1" stopColor="#9d815d" />
        </linearGradient>
        <radialGradient id={id + 'shade'}>
          <stop stopColor="#412e1b" stopOpacity=".48" />
          <stop offset="1" stopColor="#412e1b" stopOpacity="0" />
        </radialGradient>
      </defs>
      <path fill={light ? '#b3b5a0' : table ? '#e3c3ab' : '#d7d5c6'} d="M0 0h640v500H0z" />
      <path fill="#fff9dc" fillOpacity=".28" d="M0 370h640v130H0z" />
      <path fill="#fff9dc" fillOpacity=".34" d="M0 0h395L0 310zM640 0v95L285 370H36L516 0z" />
      <ellipse cx="337" cy="411" rx="260" ry="52" fill={'url(#' + id + 'shade)'} />
      {slug === 'home' && (
        <>
          <path d="M549 0v64" stroke="#2b291e" strokeWidth="4" />
          <circle cx="549" cy="105" r="20" fill="#fff5c4" />
          <path d="M469 104q12-58 80-58t80 58z" fill="#966a44" />
          <ellipse cx="537" cy="390" rx="111" ry="40" fill={'url(#' + id + 'shade)'} />
          <path d="M517 268h64l19 120h-98z" fill={'url(#' + id + 'wood)'} />
          <ellipse cx="549" cy="268" rx="86" ry="16" fill="#a97553" />
          <ellipse cx="549" cy="260" rx="86" ry="16" fill="#daa779" />
          <path d="M546 261q-44-4-19-45l-5-23h49l-6 23q24 41-19 45" fill="#e5d5ac" />
        </>
      )}
      {light ? (
        <>
          <path stroke="#29271d" strokeWidth="6" d="M320 0v133" />
          <rect x="299" y="102" width="42" height="87" rx="6" fill="#28211a" />
          <path d="M118 278Q168 126 320 126t202 152Z" fill={'url(#' + id + 'fabric)'} />
          <ellipse cx="320" cy="278" rx="202" ry="28" fill="#775036" />
          <circle cx="320" cy="283" r="47" fill="#fff5c4" />
        </>
      ) : table ? (
        <>
          <path d="M66 189h497v25H66z" fill="#6b3a1f" />
          <path
            d="M84 195v218h18l14-218Zm376 0 12 234h19V195Zm-286-6v185h15l17-185Zm351 0v188h19l8-188Z"
            fill={'url(#' + id + 'wood)'}
          />
          <path d="M51 176 157 122l445 16-104 67z" fill="#dfab78" />
          <path d="M50 176v29l448 27 104-67v-27l-104 67z" fill={'url(#' + id + 'wood)'} />
          <path d="M331 167q-60-3-70-45h140q-13 45-70 45" fill="#4f5834" />
          <ellipse cx="331" cy="122" rx="70" ry="8" fill="#34381f" />
        </>
      ) : (
        <g transform={slug === 'home' ? 'translate(-45 51) scale(.88)' : undefined}>
          <path d="M365 389 314 133l14-5 56 257Zm88-264 38 271h-17l-48-271Z" fill="#5c3522" />
          <path
            d="M137 149q-21-69 56-81l182-9q48-3 64 54l35 163-291 34z"
            fill={'url(#' + id + 'wood)'}
          />
          <path
            d="M162 158q-10-59 38-68l160-9q52-3 62 55l25 113-252 39z"
            fill={'url(#' + id + 'fabric)'}
          />
          <path d="m144 185 63 242h18l-37-217 91-18v-23Zm245-7 22 37 105 21-2-27z" fill="#5c3522" />
          <path
            d="M192 284q-6-24 24-30l183-17 104 22q38 10 26 50-6 21-27 25l-194 15-93-21q-19-6-23-44"
            fill="#a58d67"
          />
          <path
            d="M192 277q3-21 26-25l178-20q18-2 46 4l66 18q28 8 22 30t-42 27l-185 14-90-20q-22-7-21-28"
            fill={'url(#' + id + 'fabric)'}
          />
          <path d="M180 315 302 343l217-18v14l-217 22-122-27z" fill="#754021" />
          <path
            d="M123 393 150 204l-20-10q-9-19 9-28l140 41q15 4 17 23l29 203h-21l-37-198-88-23-38 181zm344-184 8 13 19 194h18l-4-201z"
            fill={'url(#' + id + 'wood)'}
          />
          <path d="m134 171 139 40 16 12-145-38zm265 5 106 31-25 2-74-23z" fill="#e3af77" />
        </g>
      )}
    </>
  );
}

export default function Art({ slug }) {
  const id = useId();
  return (
    <div className="art">
      <svg viewBox="0 0 640 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        {project === 'agency' ? (
          <Architecture slug={slug} id={id} />
        ) : project === 'journal' ? (
          <Print slug={slug} />
        ) : (
          <Furniture slug={slug} id={id} />
        )}
      </svg>
    </div>
  );
}
