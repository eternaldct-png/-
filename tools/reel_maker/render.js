// 使い方: node render.js <作業フォルダ> frames <番号> <分割数> <全コマ数>  ／  node render.js <作業フォルダ> stills
const {chromium}=require('playwright'),{spawn}=require('child_process'),fs=require('fs');
(async()=>{const [,,d,mode,k,n,F]=process.argv,b=await chromium.launch(),p=await b.newPage({viewport:{width:1080,height:1920}});
p.on('pageerror',e=>{console.error('画面のエラー:',e.message);process.exitCode=1});await p.goto(`file://${d}/page.html`);
await p.evaluate(async()=>{for(const f of document.fonts)await f.load();draw(0)});
if(mode=='stills'){const S=await p.evaluate(()=>S.map(s=>Math.max(s.t0+.1,s.t1-.25)));let bad=0;
for(let i=0;i<S.length;i++){await p.evaluate(t=>draw(t),S[i]);const o=await p.evaluate(()=>overflow());if(o.length){bad++;console.log(`場面${i+1}: 枠からはみ出し`,o)}await p.screenshot({path:`${d}/still${String(i).padStart(2,'0')}.jpg`,type:'jpeg',quality:85})}
console.log(bad?`はみ出し ${bad}場面`:'はみ出しなし')}
else{const a=Math.floor(F*k/n),z=Math.floor(F*(+k+1)/n),f=spawn('ffmpeg',['-v','error','-y','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','-','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf','17','-threads','1',`${d}/p${k}.mp4`],{stdio:['pipe','inherit','inherit']});
for(let i=a;i<z;i++){await p.evaluate(t=>draw(t),i/30);if(!f.stdin.write(await p.screenshot({type:'jpeg',quality:94})))await new Promise(r=>f.stdin.once('drain',r))}
f.stdin.end();const c=await new Promise(r=>f.on('close',r));if(c)process.exitCode=1}
await b.close()})().catch(e=>{console.error(e.message);process.exit(1)})
