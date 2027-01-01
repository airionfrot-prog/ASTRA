import React from 'react'

const lines:Record<string,string>={
 search:'M17 17l5 5 M19 11a8 8 0 1 1-16 0 8 8 0 1 1 16 0',
 send:'M12 21V3m-7 7 7-7 7 7', arrow:'M5 19 19 5M6 5h13v13',
 clip:'M20 11 11 20a6 6 0 0 1-8-9l9-9a4 4 0 0 1 6 6l-9 9a2 2 0 0 1-3-3l9-9',
 mark:'M6 3h12v18l-6-4-6 4z',plus:'M4 12h16M12 4v16',
 phone:'M6 2h12v20H6zM11 19h2', gear:'M3 7h3m4 0h11M3 17h11m4 0h3M10 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 star:'m10 4 2.5 6.5L19 13l-6.5 2.5L10 22l-2.5-6.5L1 13l6.5-2.5ZM19 1v6m-3-3h6',
 folder:'M2 19V5h7l3 3h10v11z', file:'M5 2h10l4 4v16H5ZM9 11h6m-6 4h6',
 audio:'M3 10v4m4-8v12m5-16v20m5-15v10m4-7v4',close:'M5 5l14 14m0-14L5 19',
 back:'M20 12H4m7-7-7 7 7 7',check:'M3 12l6 6L21 6'
}
export function Glyph({name,solid=false}:{name:string,solid?:boolean}){
 return <svg width="18" height="18" aria-hidden="true" viewBox="0 0 24 24" fill={solid?'currentColor':'none'} stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={lines[name]}/></svg>
}

// У краёв амплитуда убывает до нуля, поэтому волны не выходят за окружность.
const waves=Array.from({length:54},(_,i)=>{
 const f=(i+.5)/54*Math.PI
 return Array.from({length:161},(_,j)=>{
   const t=j*Math.PI/160, x=-Math.cos(t), y=Math.cos(f)
   const bend=Math.sin(4.6*x+1.8*y)*.31*(1-y*y)
   return (j?'L':'M')+(100*x).toFixed(2)+' '+(100*Math.sin(t)*(y+bend)).toFixed(2)
 }).join('')
})
export const Orb=React.memo(function Orb(){
 return <svg viewBox="-128 -128 256 256" className="orb" aria-hidden="true" fill="none" stroke="currentColor">
 {Array.from({length:144},(_,i)=><path key={i} d={'M0 -111V-'+(i%36===0?125:i%6===0?120:115)} transform={'rotate('+i*2.5+')'} opacity={i%6===0?.45:.22} strokeWidth=".75"/>)}
 <g className="wave"><circle r="100" opacity=".25"/>{waves.map((d,i)=><path key={i} d={d} strokeWidth=".68" opacity=".88"/>)}<g transform="rotate(18)" opacity=".34">{waves.map((d,i)=><path key={i} d={d} strokeWidth=".45"/>)}</g></g>
 </svg>
})

const pictures=[
 <g transform="rotate(-13 30 30)"><path d="M12 7h34l4 5v42H12z" fill="#141414"/><path d="M9 5h35v46H9z"/><path d="M15 5v46M21 15h17M21 21h17M21 27h13"/><path fill="#ffb5b4" d="M27 33h11v22l-5-5-6 5z"/></g>,
 <g transform="rotate(-16 30 30)"><rect x="20" y="4" width="21" height="33" rx="10"/><path d="M21 14h10m-10 5h10m-10 5h10M15 24v3a16 16 0 0 0 32 0v-3h-4v3a12 12 0 0 1-24 0v-3zM28 43v11h5V43zM23 54h15"/></g>,
 <g><path d="M35 17c24 6 20 34-1 35l-1-6c17-3 15-21 0-22z"/><path d="M9 39h26v5H9zm5 12h32l5 5H8z"/><g transform="rotate(32 26 18)"><path d="M20 7h13v21H20zm3 21h7v7h-7zm-1-26h9v5h-9zM18 8h17v4H18z"/><path d="M24 15v9"/></g><circle cx="36" cy="21" r="5"/></g>,
 <g><path d="M5 18 37 7l13 36-32 11z"/><g transform="rotate(12 30 30)"><rect x="15" y="6" width="34" height="45" rx="3"/><path d="m23 36 8-20 8 20m-13-6h10M20 11h4m16 35h4" fill="none" strokeWidth="3"/></g></g>,
 <g transform="rotate(-9 30 30)"><path d="M7 12h46v41H7z"/><path d="M7 12h46v11H7z" fill="#ffb46d"/><path d="M16 5v12m13-12v12M42 5v12" strokeWidth="4"/><path d="m16 32 5-3v16m9-16h10l-7 7q13 2 6 8-5 3-10-1" strokeWidth="3.5" fill="none"/></g>,
 <g><path d="M6 54 14 29l19-12 11 11-13 18z"/><path d="M7 53 24 36"/><circle cx="24" cy="36" r="3" fill="#161616"/><path d="m29 15 7-7 16 16-7 7zM36 8l9-9 16 16-9 9z"/><path d="m34 13 13 13"/></g>,
 <g transform="rotate(-8 30 30)"><path d="M4 10Q19 6 30 15Q43 7 56 10v40q-15-2-26 5Q17 48 4 50zM30 15v40"/><path d="M10 19l13 3m-13 5 13 3m-13 5 13 3M37 22l13-3m-13 11 13-3m-13 11 13-3"/></g>,
 <g transform="rotate(8 30 30)"><rect x="10" y="7" width="40" height="48" rx="3"/><rect x="20" y="3" width="20" height="10" rx="2" fill="#bbd9ff"/><path d="m16 23 3 3 6-7m-9 15 3 3 6-7m-9 15 3 3 6-7m5-18h12M30 34h12M30 45h12" fill="none"/></g>,
 <g><path d="M28 14V5m-6 0h14m6 11 6-6 4 4-6 6" strokeWidth="4"/><circle cx="29" cy="34" r="21"/><path d="M29 19v15l12 6" fill="none" strokeWidth="3"/><circle cx="29" cy="34" r="3" fill="#151515"/></g>,
 <g transform="rotate(12 30 30)"><path d="M11 8h38v44L30 40 11 52z"/><path fill="#ffe189" d="m30 12 4 8 9 2-7 6 2 9-8-4-8 4 2-9-7-6 9-2z"/></g>,
 <g transform="rotate(-9 30 30)"><path d="M9 5h35v50H9zM15 15h22M15 23h18M15 31h12"/><circle cx="42" cy="40" r="14" fill="#b0f6d5"/><path d="m34 40 6 6 10-13" fill="none" strokeWidth="4"/></g>,
 <g><path d="m11 16 32-6 7 31-31 10zM11 16l39 25M43 10 19 51" fill="none" strokeWidth="3"/>{[[11,16],[43,10],[50,41],[19,51],[30,29]].map(([x,y])=><circle key={x} cx={x} cy={y} r={x===30?9:6}/>)}</g>
]
export function TileArt({i}:{i:number}){
 return <svg className="tileArt" viewBox="0 0 60 60" aria-hidden="true" fill="#fffdf3" stroke="#18181a" strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round">{pictures[i]}</svg>
}
