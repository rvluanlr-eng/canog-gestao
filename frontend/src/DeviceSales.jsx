import React,{useEffect,useRef,useState} from 'react';
import{X,Plus,Trash2,ShoppingCart,Eye}from'lucide-react';
import './DeviceSales.css';

const money=n=>(Number(n||0)/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
const cents=v=>v===''?0:Math.round(Number(v)*100);
const decimal=n=>(Number(n||0)/100).toFixed(2);
const sum=(rows,f)=>rows.reduce((a,x)=>a+Number(f(x)||0),0);
const dateBR=v=>v?String(v).slice(0,10).split('-').reverse().join('/'): '—';
const today=()=>{const p=Object.fromEntries(new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(x=>[x.type,x.value]));return p.year+'-'+p.month+'-'+p.day};
const methods={pix:'PIX',cash:'Dinheiro',debit_card:'Cartão de débito',credit_card:'Cartão de crédito',boleto:'Boleto',other:'Outro'};
const statusText={completed:'Vendida',refunded:'Estornada',paid:'Recebido',pending:'Pendente',overdue:'Em atraso',cancelled:'Cancelado'};
const normalize=v=>String(v||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
export const initialDeviceFilters={search:'',status:'all',model:'all',capacity:'all',color:'all'};
export function filterDevices(devices,filters){
 return devices.filter(d=>{
  const q=normalize(filters.search);
  return (!q||[d.model,d.capacity,d.color,d.imei,d.serial_number].some(v=>normalize(v).includes(q)))&&
  (filters.status==='all'||d.status===filters.status)&&(filters.model==='all'||d.model===filters.model)&&
  (filters.capacity==='all'||d.capacity===filters.capacity)&&(filters.color==='all'||d.color===filters.color);
 });
}

export function DeviceFilters({devices,filters,setFilters,statusPt}){
 const choices=key=>[...new Set(devices.map(d=>d[key]).filter(Boolean))].sort((a,b)=>String(a).localeCompare(String(b),'pt-BR'));
 const statuses=[...new Set(['available','rented','maintenance','sold','inactive',...choices('status')])];
 return <div className="canog-device-filters">
  <div className="canog-device-filter-grid">
   <label>Buscar aparelho<input value={filters.search} onChange={e=>setFilters(f=>({...f,search:e.target.value}))} placeholder="Modelo, IMEI ou cor"/></label>
   <label>Status<select value={filters.status} onChange={e=>setFilters(f=>({...f,status:e.target.value}))}><option value="all">Todos</option>{statuses.map(k=><option key={k} value={k}>{statusPt(k)}</option>)}</select></label>
   {[['model','Modelo'],['capacity','Capacidade'],['color','Cor']].map(([key,label])=><label key={key}>{label}<select value={filters[key]} onChange={e=>setFilters(f=>({...f,[key]:e.target.value}))}><option value="all">Todos</option>{choices(key).map(v=><option key={v} value={v}>{v}</option>)}</select></label>)}
   <button type="button" className="secondary" onClick={()=>setFilters({...initialDeviceFilters})}>Limpar filtros</button>
  </div>
  <p><strong>{filterDevices(devices,filters).length}</strong> de {devices.length} aparelhos</p>
 </div>;
}

let nextLine=1;
const makeLine=(amount='')=>({id:nextLine++,method:'pix',amount,installments:1,first_due:''});
export function DeviceSaleForm({device,req,onClose,onSaved}){
 const dialog=useRef(null);
 const [price,setPrice]=useState(device.sale_price_cents==null?'':decimal(device.sale_price_cents));
 const [payments,setPayments]=useState(()=>[makeLine(device.sale_price_cents==null?'':decimal(device.sale_price_cents))]);
 const [customers,setCustomers]=useState([]),[customerId,setCustomerId]=useState(''),[buyerName,setBuyerName]=useState(''),[phone,setPhone]=useState('');
 const [loadingCustomers,setLoadingCustomers]=useState(true),[customerError,setCustomerError]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const total=cents(price),allocated=sum(payments,p=>cents(p.amount)),remaining=total-allocated,boleto=payments.some(p=>p.method==='boleto');
 useEffect(()=>{const el=dialog.current;el.showModal();return()=>{if(el.open)el.close()}},[]);
 useEffect(()=>{let live=true;req('/device-sales/customers').then(rows=>{if(live)setCustomers(rows)}).catch(e=>{if(live)setCustomerError(e.message)}).finally(()=>{if(live)setLoadingCustomers(false)});return()=>{live=false}},[]);
 function changePrice(value){setPrice(value);if(payments.length===1)setPayments(p=>p.map(x=>({...x,amount:value})))}
 function change(id,patch){setPayments(rows=>rows.map(x=>x.id===id?{...x,...patch}:x))}
 function add(){setPayments(rows=>[...rows,makeLine(remaining>0?decimal(remaining):'')])}
 const invalid=!Number.isInteger(total)||total<=0||remaining!==0||payments.some(p=>!Number.isInteger(cents(p.amount))||cents(p.amount)<=0||!Number.isInteger(Number(p.installments))||p.installments<1||p.installments>60||(p.method==='boleto'&&(!p.first_due||p.first_due<today()||cents(p.amount)<Number(p.installments))))||(boleto&&!customerId&&!buyerName.trim());
 async function submit(e){
  e.preventDefault();if(busy||invalid)return;
  if(!window.confirm('Registrar a venda por '+money(total)+'? O aparelho ficará com status Vendido.'))return;
  setBusy(true);setError('');
  try{
   const sale=await req('/device-sales',{method:'POST',body:{device_id:device.id,customer_id:customerId||null,buyer_name:buyerName.trim(),buyer_phone:phone.trim(),price_cents:total,payments:payments.map(p=>({method:p.method,amount_cents:cents(p.amount),installments:['credit_card','boleto'].includes(p.method)?Number(p.installments):1,first_due:p.method==='boleto'?p.first_due:null}))}});
   onSaved(sale);
  }catch(e){setError(e.message||'Não foi possível registrar a venda.')}finally{setBusy(false)}
 }
 return <dialog ref={dialog} className="canog-device-sale-dialog" onCancel={e=>{e.preventDefault();if(!busy)onClose()}} aria-label="Registrar venda direta">
  <header><div><h2>Vender aparelho</h2><p>{device.model} {device.capacity} · {device.color||'Cor não informada'}</p></div><button type="button" className="secondary canog-sale-icon" aria-label="Fechar" disabled={busy} onClick={onClose}><X size={20}/></button></header>
  <form onSubmit={submit}>
   <div className="canog-sale-body">
    <div className="canog-sale-overview"><div><small>Custo do aparelho</small><strong>{money(device.cost_cents)}</strong></div><label>Valor final da venda (R$)<input type="number" required min="0.01" max="21474836.47" step=".01" value={price} onChange={e=>changePrice(e.target.value)}/></label><div><small>Margem bruta prevista</small><strong>{money(total-device.cost_cents)}</strong></div></div>
    <h3>Comprador</h3>
    <div className="form-grid"><label>Cliente cadastrado (opcional)<select value={customerId} onChange={e=>setCustomerId(e.target.value)}><option value="">{loadingCustomers?'Carregando clientes…':'Sem cadastro'}</option>{customers.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>{!customerId&&<><label>Nome {boleto?'(obrigatório para boleto)':'(opcional)'}<input maxLength={160} required={boleto} value={buyerName} onChange={e=>setBuyerName(e.target.value)}/></label><label>Telefone (opcional)<input maxLength={30} value={phone} onChange={e=>setPhone(e.target.value)} type="tel"/></label></>}</div>
    {customerError&&<p className="error">Clientes cadastrados indisponíveis: {customerError}. Você pode informar o nome.</p>}
    <div className="canog-sale-section-head"><h3>Formas de pagamento</h3><button className="secondary canog-sale-small" type="button" disabled={payments.length>=12} onClick={add}><Plus size={16}/> Adicionar forma</button></div>
    {payments.map((p,i)=><div className="canog-sale-payment" key={p.id}>
     <div className="canog-sale-payment-top"><label>Forma de pagamento<select value={p.method} onChange={e=>change(p.id,{method:e.target.value,installments:1,first_due:''})}>{Object.entries(methods).map(([k,l])=><option key={k} value={k}>{l}</option>)}</select></label><label>Valor total (R$)<input required type="number" min=".01" max="21474836.47" step=".01" value={p.amount} onChange={e=>change(p.id,{amount:e.target.value})}/></label><button type="button" className="secondary canog-sale-icon" aria-label={'Remover pagamento '+(i+1)} disabled={payments.length===1} onClick={()=>setPayments(rows=>rows.filter(x=>x.id!==p.id))}><Trash2 size={16}/></button></div>
     {['credit_card','boleto'].includes(p.method)&&<div className="canog-sale-payment-more"><label>Parcelas<input type="number" min={1} max={60} required value={p.installments} onChange={e=>change(p.id,{installments:e.target.value===''?'':Number(e.target.value)})}/></label>{p.method==='boleto'&&<label>Primeiro vencimento<input type="date" required min={today()} value={p.first_due} onChange={e=>change(p.id,{first_due:e.target.value})}/></label>}<div><small>Parcela aproximada</small><strong>{money(p.installments>0?Math.round(cents(p.amount)/p.installments):0)}</strong></div></div>}
     {p.method==='boleto'&&<small>Parcelas mensais controladas no Financeiro. O sistema não emite boletos.</small>}{p.method==='credit_card'&&<small>Recebimento integral registrado na venda, sem controle de repasses.</small>}
    </div>)}
    <div className="canog-sale-totals"><div>Venda <strong>{money(total)}</strong></div><div>Distribuído <strong>{money(allocated)}</strong></div><div className={remaining===0?'canog-sale-ok':'canog-sale-danger'}>{remaining<0?'Valor excedente':'Restante'} <strong>{money(Math.abs(remaining))}</strong></div></div>
    {error&&<p className="error" role="alert">{error}</p>}
   </div>
   <footer><button type="button" className="secondary" disabled={busy} onClick={onClose}>Cancelar</button><button type="submit" className="primary" disabled={busy||invalid}><ShoppingCart size={17}/>{busy?'Registrando…':'Confirmar venda'}</button></footer>
  </form>
 </dialog>;
}
function useSales(req,refreshKey){
 const [sales,setSales]=useState([]),[error,setError]=useState(''),[loading,setLoading]=useState(true);
 useEffect(()=>{let live=true;setLoading(true);setError('');req('/device-sales').then(rows=>{if(live)setSales(rows)}).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});return()=>{live=false}},[refreshKey]);
 return {sales,error,loading};
}
const paid=s=>sum(s.payments||[],p=>p.status==='paid'?p.amount_cents:0);
const outstanding=s=>sum(s.payments||[],p=>p.status==='pending'?p.amount_cents:0);
const stateOf=p=>p.status==='pending'&&p.due_at&&p.due_at<today()?'overdue':p.status;
function SalePaymentDetails({sale}){
 return <div className="canog-sale-detail"><strong>Pagamentos — {sale.device_name}</strong>{sale.cancel_reason&&<p>Motivo do estorno: {sale.cancel_reason}</p>}<div className="table-scroll"><table><thead><tr><th>Forma</th><th>Parcela</th><th>Vencimento</th><th>Valor</th><th>Situação</th></tr></thead><tbody>{(sale.payments||[]).map(p=><tr key={p.id}><td>{methods[p.method]||p.method}</td><td>{p.method==='boleto'?p.number+'/'+p.installments:p.method==='credit_card'?p.installments+'x':'À vista'}</td><td>{dateBR(p.due_at)}</td><td>{money(p.amount_cents)}</td><td>{statusText[stateOf(p)]||p.status}</td></tr>)}</tbody></table></div></div>
}
function SalesTable({sales,req,onChanged,canRefund=false}){
 const [view,setView]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState('');
 async function refund(sale){
  const reason=window.prompt('Informe o motivo do estorno (mínimo 8 caracteres):');if(!reason||reason.trim().length<8)return;
  if(!window.confirm('Confirma a devolução física do aparelho, a devolução dos valores já recebidos e o cancelamento dos boletos? O sistema apenas registra o estorno; não devolve dinheiro automaticamente.'))return;
  setBusy(sale.id);setError('');try{await req('/device-sales/'+sale.id+'/refund',{method:'POST',body:{reason:reason.trim(),confirmed:true}});await onChanged?.()}catch(e){setError(e.message)}finally{setBusy('')}
 }
 if(!sales.length)return <p>Nenhuma venda encontrada.</p>;
 const selected=sales.find(s=>s.id===view);
 return <>{error&&<p className="error">{error}</p>}<div className="table-scroll"><table><thead><tr><th>Data</th><th>Aparelho</th><th>Comprador</th><th>Valor da venda</th><th>Recebido</th><th>A receber</th><th>Situação</th><th>Ações</th></tr></thead><tbody>{sales.map(s=><tr key={s.id}><td>{dateBR(s.sale_date)}</td><td>{s.device_name}</td><td>{s.buyer_name}</td><td>{money(s.price_cents)}</td><td>{money(s.status==='completed'?paid(s):0)}</td><td>{money(s.status==='completed'?outstanding(s):0)}</td><td>{statusText[s.status]||s.status}</td><td><div className="canog-sale-table-actions"><button type="button" className="secondary canog-sale-small" onClick={()=>setView(v=>v===s.id?'':s.id)}><Eye size={15}/>{view===s.id?'Fechar':'Detalhes'}</button>{canRefund&&s.status==='completed'&&<button type="button" className="secondary canog-sale-small canog-sale-danger" disabled={!!busy} onClick={()=>refund(s)}>Estornar</button>}</div></td></tr>)}</tbody></table></div>{selected&&<SalePaymentDetails sale={selected}/>}</>
}
export function DeviceSaleHistory({req,refreshKey,onChanged}){
 const {sales,error,loading}=useSales(req,refreshKey),[search,setSearch]=useState(''),[status,setStatus]=useState('all');
 const rows=sales.filter(s=>(status==='all'||s.status===status)&&(!search||normalize(s.device_name+' '+s.buyer_name+' '+s.id).includes(normalize(search))));
 return <section className="panel" id="canog-device-sale-history"><h2>Vendas de aparelhos</h2><div className="canog-sale-filter"><label>Buscar venda<input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Aparelho ou comprador"/></label><label>Situação<select value={status} onChange={e=>setStatus(e.target.value)}><option value="all">Todas</option><option value="completed">Vendidas</option><option value="refunded">Estornadas</option></select></label></div>{loading?<p>Carregando vendas…</p>:error?<p className="error">{error}</p>:<SalesTable sales={rows} req={req} onChanged={onChanged} canRefund/>}</section>
}
export function DeviceSaleFinance({req,refreshKey,onChanged}){
 const {sales,error,loading}=useSales(req,refreshKey),[search,setSearch]=useState(''),[status,setStatus]=useState('all'),[month,setMonth]=useState(''),[busy,setBusy]=useState(''),[actionError,setActionError]=useState('');
 const all=sales.filter(s=>s.status==='completed').flatMap(s=>(s.payments||[]).filter(p=>p.method==='boleto').map(p=>({...p,sale:s})));
 const rows=all.filter(p=>(status==='all'||stateOf(p)===status)&&(!month||p.due_at?.slice(0,7)===month)&&(!search||normalize(p.sale.buyer_name+' '+p.sale.device_name+' '+p.sale.id).includes(normalize(search)))).sort((a,b)=>String(a.due_at).localeCompare(String(b.due_at)));
 async function action(p){
  let body,endpoint;
  if(p.status==='pending'){if(!window.confirm('Confirma que o boleto foi recebido?'))return;endpoint='confirm'}
  else{const reason=window.prompt('Motivo do estorno da baixa (mínimo 8 caracteres):');if(!reason||reason.trim().length<8)return;endpoint='reverse';body={reason:reason.trim()}}
  setBusy(p.id);setActionError('');try{await req('/device-sales/payments/'+p.id+'/'+endpoint,{method:'POST',...(body?{body}:{})});await onChanged?.()}catch(e){setActionError(e.message)}finally{setBusy('')}
 }
 return <section className="panel" id="canog-device-sales-finance"><h2>Boletos — vendas de aparelhos</h2><div className="stats canog-sale-stats"><div className="stat"><small>A receber</small><strong>{money(sum(all.filter(p=>p.status==='pending'),p=>p.amount_cents))}</strong></div><div className="stat"><small>Em atraso</small><strong className="canog-sale-danger">{money(sum(all.filter(p=>stateOf(p)==='overdue'),p=>p.amount_cents))}</strong></div><div className="stat"><small>Recebidos</small><strong>{money(sum(all.filter(p=>p.status==='paid'),p=>p.amount_cents))}</strong></div></div><div className="canog-sale-filter"><label>Buscar comprador ou aparelho<input value={search} onChange={e=>setSearch(e.target.value)}/></label><label>Situação<select value={status} onChange={e=>setStatus(e.target.value)}><option value="all">Todas</option><option value="pending">Pendente</option><option value="overdue">Em atraso</option><option value="paid">Recebido</option></select></label><label>Mês de vencimento<input type="month" value={month} onChange={e=>setMonth(e.target.value)}/></label><button className="secondary" type="button" onClick={()=>{setSearch('');setStatus('all');setMonth('')}}>Limpar filtros</button></div>{actionError&&<p className="error">{actionError}</p>}{loading?<p>Carregando parcelas…</p>:error?<p className="error">{error}</p>:rows.length?<><p>{rows.length} parcela(s) · total {money(sum(rows,p=>p.amount_cents))}</p><div className="table-scroll"><table><thead><tr><th>Comprador / aparelho</th><th>Parcela</th><th>Vencimento</th><th>Valor</th><th>Situação</th><th>Ação</th></tr></thead><tbody>{rows.map(p=><tr key={p.id}><td>{p.sale.buyer_name}<small style={{display:'block'}}>{p.sale.device_name}</small>{p.sale.buyer_phone&&<small>{p.sale.buyer_phone}</small>}</td><td>{p.number}/{p.installments}</td><td>{dateBR(p.due_at)}</td><td>{money(p.amount_cents)}</td><td className={stateOf(p)==='overdue'?'canog-sale-danger':''}>{statusText[stateOf(p)]}</td><td><button type="button" className={p.status==='paid'?'secondary':'primary'} disabled={!!busy} onClick={()=>action(p)}>{busy===p.id?'Aguarde…':p.status==='paid'?'Estornar baixa':'Confirmar recebimento'}</button></td></tr>)}</tbody></table></div></>:<p>Nenhum boleto encontrado.</p>}</section>
}
export function DeviceSalesReport({req,refreshKey}){
 const {sales,error,loading}=useSales(req,refreshKey),[month,setMonth]=useState('');
 const filtered=sales.filter(s=>!month||s.sale_date?.slice(0,7)===month);
 const active=filtered.filter(s=>s.status==='completed');
 return <section className="panel"><h2>Relatório de vendas de aparelhos</h2><div className="canog-sale-filter"><label>Mês da venda<input type="month" value={month} onChange={e=>setMonth(e.target.value)}/></label><button type="button" className="secondary" onClick={()=>setMonth('')}>Todo o histórico</button></div>{loading?<p>Carregando vendas…</p>:error?<p className="error">{error}</p>:<><div className="stats canog-sale-stats">{[['Aparelhos vendidos',active.length],['Valor vendido',money(sum(active,s=>s.price_cents))],['Recebido',money(sum(active,paid))],['A receber',money(sum(active,outstanding))],['Margem bruta prevista',money(sum(active,s=>s.price_cents-s.cost_cents))]].map(([label,value])=><div key={label} className="stat"><small>{label}</small><strong>{value}</strong></div>)}</div><p>Valores associados às vendas do período escolhido; estornos excluídos dos totais. Margem antes de taxas e despesas.</p><SalesTable sales={filtered}/></>}</section>
}
