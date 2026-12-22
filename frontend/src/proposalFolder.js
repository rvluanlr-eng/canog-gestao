// Folder comercial: somente condições apresentadas ao cliente.
// Os custos, margens, juros internos e indicadores de retorno nunca são usados.
const currency = cents => (cents / 100).toLocaleString('pt-BR', {style:'currency',currency:'BRL'});
const cents = value => {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 0 || !Number.isSafeInteger(Math.round(n))) throw new Error('Confira os valores da proposta.');
  return Math.round(n);
};
const clean = (value,max) => String(value ?? '').replace(/[\u0000-\u001f\u007f]/g,' ').replace(/\s+/g,' ').trim().slice(0,max);

export function normalizeProposal(input) {
  const product=clean(input.product,1000);
  if(product.length>120)throw new Error('Use um nome de produto com até 120 caracteres para o folder.');
  const price = cents(input.priceCents);
  const cash = cents(input.cashEntryCents);
  const trade = cents(input.tradeInCents);
  const installment = cents(input.installmentCents);
  const count = Number(input.count);
  const parts = Math.round(Number(input.entryParts) || 1);
  if (!Number.isInteger(count) || count < 1 || count > 18 || parts < 1 || parts > 3 || cash + trade > price)
    throw new Error('Confira a entrada, o parcelamento e os valores da proposta.');
  cents(cash + trade + installment * count); // valida limites numéricos, sem exibir total
  const base = Math.floor(cash / parts);
  const entrySchedule = Array.from({length:parts},(_,i)=> i===parts-1 ? cash-base*(parts-1) : base);
  const period = ['Mensal','Semanal','Diária'].includes(input.period) ? input.period : 'Mensal';
  return {product:product||'Aparelho',cash,trade,entry:cash+trade,installment,count,period,parts,entrySchedule};
}

export function proposalRows(p) {
  const rows=[{label:(p.trade>0||p.parts>1)?'Entrada total':'Entrada',amount:currency(p.entry),strong:true}];
  if(p.trade>0){
    rows.push({label:'Em dinheiro',amount:currency(p.cash),detail:true});
    rows.push({label:'Aparelho recebido na troca',amount:currency(p.trade),detail:true});
  }
  if(p.parts>1 && p.cash>0){
    p.entrySchedule.forEach((amount,i)=>rows.push({label:i===0?'Entrada em dinheiro no ato':`Entrada adicional no ${i}º vencimento`,amount:currency(amount),detail:true}));
  }
  return rows;
}

export function folderDimensions(p) {
  const details=proposalRows(p).length-1;
  return {width:1080,height:Math.max(980, 920+details*72+ (p.parts>1&&p.cash>0?48:0))};
}

function rounded(ctx,x,y,w,h,r){
  ctx.beginPath();ctx.roundRect(x,y,w,h,Math.min(r,w/2,h/2));
}
function fillRound(ctx,x,y,w,h,r,fill){
  rounded(ctx,x,y,w,h,r);ctx.fillStyle=fill;ctx.fill();
}
function font(ctx,weight,size){ctx.font=`${weight} ${size}px Arial, sans-serif`;}
function text(ctx,value,x,y,size,color,weight=400,align='left'){
  font(ctx,weight,size);ctx.textAlign=align;ctx.textBaseline='top';ctx.fillStyle=color;ctx.fillText(value,x,y);
}
function fitted(ctx,value,x,y,maxWidth,size,minSize,color,weight=400,align='left'){
  let n=size;font(ctx,weight,n);
  while(n>minSize&&ctx.measureText(value).width>maxWidth){n-=1;font(ctx,weight,n);}
  ctx.textBaseline='top';ctx.textAlign=align;ctx.fillStyle=color;
  // Canvas maxWidth handles unusual values without cropping financial digits.
  ctx.fillText(value,x,y,maxWidth);
}
function wrap(ctx,value,maxWidth,size,weight,maxLines){
  font(ctx,weight,size);
  let out=[],cur='';
  for(const word of value.split(' ')){
    let next=cur?cur+' '+word:word;
    if(cur&&ctx.measureText(next).width>maxWidth){out.push(cur);cur=word;}
    else cur=next;
  }
  if(cur)out.push(cur);
  if(out.length>maxLines){out=out.slice(0,maxLines);let tail=out[maxLines-1];while(tail.length&&ctx.measureText(tail+'…').width>maxWidth)tail=tail.slice(0,-1);out[maxLines-1]=tail+'…';}
  return out;
}

/** Desenha o mesmo PNG no navegador e na prévia local. Não consulta a API. */
export function drawProposalFolder(ctx,p,logo){
  const {width:W,height:H}=folderDimensions(p);
  const rows=proposalRows(p);
  const gradient=ctx.createLinearGradient(0,0,W,H);gradient.addColorStop(0,'#071323');gradient.addColorStop(.55,'#0c2140');gradient.addColorStop(1,'#07101f');
  ctx.fillStyle=gradient;ctx.fillRect(0,0,W,H);
  const glow=ctx.createRadialGradient(W-90,60,20,W-90,60,560);glow.addColorStop(0,'rgba(37,99,235,.40)');glow.addColorStop(1,'rgba(37,99,235,0)');
  ctx.fillStyle=glow;ctx.fillRect(0,0,W,600);
  ctx.fillStyle='#3488ff';ctx.fillRect(0,0,W,9);
  if(logo){
    const ratio=Math.min(310/logo.width,102/logo.height);
    ctx.save();ctx.globalCompositeOperation='screen';ctx.drawImage(logo,62,48,logo.width*ratio,logo.height*ratio);ctx.restore();
  }else{text(ctx,'CANOG',66,55,70,'#ffffff',700);}
  text(ctx,'PROPOSTA COMERCIAL',68,169,25,'#91b9ff',700);
  let nameSize=61;
  let nameLines=wrap(ctx,p.product,944,nameSize,700,100);
  while(nameLines.length>2&&nameSize>20){nameSize-=1;nameLines=wrap(ctx,p.product,944,nameSize,700,100);}
  nameLines.forEach((v,i)=>fitted(ctx,v,66,218+i*(nameSize+6),948,nameSize,20,'#ffffff',700));
  const card=ctx.createLinearGradient(64,390,1016,608);card.addColorStop(0,'#1555dd');card.addColorStop(1,'#2185ef');
  fillRound(ctx,64,398,952,225,32,card);
  text(ctx,p.period==='Mensal'?'PARCELAMENTO MENSAL':p.period==='Semanal'?'PARCELAMENTO SEMANAL':'PARCELAMENTO DIÁRIO',100,431,25,'#e1edff',700);
  fitted(ctx,`${p.count}x de ${currency(p.installment)}`,97,494,880,78,37,'#ffffff',700);
  const panelY=652;
  const hasSplit=p.parts>1&&p.cash>0;
  const details=rows.slice(1);
  const panelH=156+details.length*72+(hasSplit?48:0);
  fillRound(ctx,64,panelY,952,panelH,30,'#ffffff');
  text(ctx,rows[0].label.toUpperCase(),100,panelY+31,25,'#475569',700);
  fitted(ctx,rows[0].amount,97,panelY+67,880,58,31,'#1d4ed8',700);
  let y=panelY+143;
  details.forEach(row=>{
    ctx.fillStyle='#e5eaf2';ctx.fillRect(101,y-11,874,2);
    fitted(ctx,row.label,101,y+8,525,25,19,'#475569',400);
    fitted(ctx,row.amount,975,y+6,350,30,23,'#13223a',400,'right');
    y+=72;
  });
  if(hasSplit)fitted(ctx,'As entradas adicionais somam-se às parcelas normais.',101,y+4,874,24,17,'#475569',400);
  text(ctx,'Proposta válida por 24 horas.',W/2,H-69,30,'#e1edff',700,'center');
}

let logoPromise;
function loadLogo(){
  if(!logoPromise)logoPromise=new Promise(resolve=>{
    const img=new Image();
    img.onload=()=>resolve(img);
    img.onerror=()=>resolve(null);
    img.src='/canog-logo.png';
  });
  return logoPromise;
}

export async function createProposalImage(proposal){
  const logo=await loadLogo();
  const canvas=document.createElement('canvas');
  const {width,height}=folderDimensions(proposal);canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext('2d');if(!ctx)throw new Error('Não foi possível gerar a imagem neste navegador.');
  drawProposalFolder(ctx,proposal,logo);
  const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(new Error('Não foi possível salvar o folder.')),'image/png'));
  const slug=proposal.product.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,70)||'aparelho';
  return new File([blob],`CANOG-Proposta-${slug}.png`,{type:'image/png'});
}
