(function(){
const staff=document.currentScript.dataset.role!=='customer';
const box=document.createElement('div');box.id='toasts';document.body.appendChild(box);
const rp=n=>'Rp'+Math.round(n).toLocaleString('id-ID');
function beep(){try{const c=new(window.AudioContext||window.webkitAudioContext)(),o=c.createOscillator(),g=c.createGain();o.connect(g);g.connect(c.destination);o.frequency.value=880;g.gain.value=.15;o.start();setTimeout(()=>{o.frequency.value=1175},150);setTimeout(()=>{o.stop();c.close()},330)}catch(e){}}
function toast(html,href,cls){const t=document.createElement('div');t.className='toast '+(cls||'');t.innerHTML=html+'<button class="x" aria-label="Tutup">×</button>';
t.querySelector('.x').onclick=e=>{e.stopPropagation();t.remove()};t.onclick=()=>location=href;box.appendChild(t);setTimeout(()=>t.remove(),25000)}
const seen=new Set(JSON.parse(sessionStorage.getItem('ann')||'[]'));
async function poll(){try{const j=await(await fetch('/api/notif')).json();
if(staff){const b=document.getElementById('bdg');if(b){b.textContent=j.pending.length;b.hidden=!j.pending.length}
let ring=false;j.pending.forEach(o=>{const k=o.id+(o.claim?'p':'n');if(seen.has(k))return;seen.add(k);ring=true;
toast(`<b>${o.claim?'Sudah dibayar, segera konfirmasi!':'Pesanan baru masuk'}</b><br>${o.name} · ${o.invoice}<br>${rp(o.total)} (${o.method})`,'/riwayat',o.claim?'urgent':'')});
sessionStorage.setItem('ann',JSON.stringify([...seen]));if(ring)beep()}
else if(j.items.length){j.items.forEach(o=>toast(o.status=='ok'?`<b>Pesanan dikonfirmasi</b><br>${o.invoice} sudah diterima kasir. Terima kasih!`:`<b>Pesanan dibatalkan</b><br>${o.invoice} dibatalkan oleh kasir.`,'/struk/'+o.id,o.status=='ok'?'good':'bad'));
beep();fetch('/api/notif/seen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:j.items.map(o=>o.id)})})}
}catch(e){}}
poll();setInterval(poll,8000);
})();
