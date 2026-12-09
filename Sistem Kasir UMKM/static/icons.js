(function(){
const I=[
[['beras'],'#f6ecd2','<path d="M18 24q14-10 28 0l5 28q-19 8-38 0z" fill="#efe0b4" stroke="#a8843c" stroke-width="2"/><path d="M25 25l3-9h8l3 9z" fill="#cdb072"/><circle cx="26" cy="40" r="1.8" fill="#a8843c"/><circle cx="34" cy="45" r="1.8" fill="#a8843c"/><circle cx="41" cy="38" r="1.8" fill="#a8843c"/>'],
[['minyak'],'#fdf0c8','<rect x="28" y="10" width="8" height="10" rx="2" fill="#d98a1a"/><path d="M28 20h8l5 8v22a4 4 0 0 1-4 4H27a4 4 0 0 1-4-4V28z" fill="#f2b52e"/><rect x="26" y="32" width="12" height="12" rx="2" fill="#fff" opacity=".85"/>'],
[['gula'],'#eaf0f8','<path d="M19 20h26l3 32H16z" fill="#fff" stroke="#9aa8b8" stroke-width="2"/><rect x="26" y="30" width="12" height="12" rx="2" fill="#e1e8f2"/><rect x="29" y="33" width="6" height="6" fill="#fff" stroke="#9aa8b8"/>'],
[['mie','indomie'],'#fde6dc','<path d="M10 32h44a22 22 0 0 1-44 0z" fill="#e8553a"/><path d="M16 30q4-12 8 0t8 0 8 0 8 0" stroke="#f6c453" stroke-width="3.5" fill="none" stroke-linecap="round"/><path d="M40 12l8 16M46 10l8 16" stroke="#8a5a2b" stroke-width="2.5" stroke-linecap="round"/>'],
[['teh'],'#f3e3d3','<rect x="27" y="10" width="10" height="9" rx="2" fill="#c0392b"/><path d="M27 19h10l5 10v22a4 4 0 0 1-4 4H26a4 4 0 0 1-4-4V29z" fill="#6b3a1e"/><rect x="25" y="32" width="14" height="13" rx="2" fill="#f4e3c1"/>'],
[['galon','air'],'#e0f2fd','<path d="M25 10h14v9l7 7v27a3 3 0 0 1-3 3H21a3 3 0 0 1-3-3V26l7-7z" fill="#5bb8ee"/><path d="M24 34q8-5 16 0v6q-8 5-16 0z" fill="#fff" opacity=".6"/><rect x="26" y="8" width="12" height="4" rx="2" fill="#2f86b8"/>'],
[['rokok'],'#e7ebf2','<rect x="16" y="18" width="32" height="38" rx="3" fill="#2b3a55"/><rect x="16" y="18" width="32" height="12" rx="3" fill="#b8924a"/><rect x="24" y="38" width="16" height="8" rx="2" fill="#e6cf98"/>'],
[['sabun'],'#fde4ee','<rect x="12" y="28" width="38" height="22" rx="9" fill="#f08fb0" transform="rotate(-8 32 39)"/><circle cx="44" cy="18" r="5" fill="#cfeaff"/><circle cx="53" cy="27" r="3" fill="#cfeaff"/><circle cx="20" cy="20" r="3.5" fill="#cfeaff"/>'],
[['kopi'],'#efe3d8','<path d="M14 30h32v9a16 16 0 0 1-32 0z" fill="#7a4a2b"/><path d="M46 33h4a5 5 0 0 1 0 11h-6" stroke="#7a4a2b" stroke-width="3" fill="none"/><path d="M23 24q-3-4 0-9M31 24q-3-4 0-9M39 24q-3-4 0-9" stroke="#b8924a" stroke-width="2" fill="none" stroke-linecap="round"/>'],
[['telur'],'#fbf1de','<ellipse cx="24" cy="38" rx="11" ry="14" fill="#f3dcb4" stroke="#b8924a" stroke-width="2"/><ellipse cx="42" cy="40" rx="11" ry="14" fill="#fff6e4" stroke="#b8924a" stroke-width="2"/>']
];
const D=['#eef0f4','<path d="M10 22l22-10 22 10v26L32 58 10 48z" fill="#d9c08a" stroke="#8a6a28" stroke-width="2"/><path d="M10 22l22 10 22-10M32 32v26" stroke="#8a6a28" stroke-width="2" fill="none"/>'];
const E={susu:'🥛',roti:'🍞',tepung:'🌾',garam:'🧂',kecap:'🍶',sarden:'🥫',biskuit:'🍪',wafer:'🍫',permen:'🍬',cokelat:'🍫',sampo:'🧴',gigi:'🪥',tisu:'🧻',gas:'🔥',sosis:'🌭',bawang:'🧅',cabai:'🌶️',saos:'🌶️',tomat:'🍅',kentang:'🥔',sirup:'🍹',deterjen:'🧼',baterai:'🔋',korek:'🔥',paracetamol:'💊',obat:'💊',kerupuk:'🥠',plastik:'🛍️',pewangi:'🌸'};
window.pic=function(name,cls,img){const n=(name||'').toLowerCase();const m=I.find(x=>x[0].some(k=>n.includes(k)));let inner,bg='#eef0f4';
if(m){bg=m[1];inner=`<svg viewBox="0 0 64 64">${m[2]}</svg>`}else{const k=Object.keys(E).find(k=>n.includes(k));if(k){bg='#f7f1e3';inner=`<span class="emo">${E[k]}</span>`}else inner=`<svg viewBox="0 0 64 64">${D[1]}</svg>`}
return `<span class="pic ${cls||''}" style="background:${bg}">${inner}${img?`<img src="${img}" loading="lazy" alt="" onerror="this.remove()">`:''}</span>`};
})();
