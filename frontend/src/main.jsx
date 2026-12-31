import {DeviceFilters,filterDevices,initialDeviceFilters,DeviceSaleForm,DeviceSaleHistory,DeviceSaleFinance,DeviceSalesReport} from './DeviceSales.jsx';
import ContractDocumentButton from './ContractDocumentButton.jsx';
import DocumentWorkspace from './DocumentWorkspace.jsx';
import LoginScreen from './LoginScreen.jsx';
import ProposalFolder from './ProposalFolder.jsx';
import PDV from './PDV.jsx';
import Overview from './Overview.jsx';
import Operations from './Operations.jsx';
import React,{useEffect,useState,useRef} from 'react';import{createRoot}from'react-dom/client';import{LayoutDashboard,Smartphone,Users,Calculator,FileText,Wallet,Settings,ShieldCheck,LogOut,Menu,Upload,CheckCircle,Plus,ExternalLink,Eye,Pencil,Trash2}from'lucide-react';import './style.css';
const BASE=(import.meta.env.VITE_API_URL||'http://127.0.0.1:8000').replace(/\/$/,'');
const money=c=>(Number(c||0)/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'});

// Tradução somente para exibição: os códigos originais permanecem intactos para a API.
const statusLabels={
 available:'Disponível',reserved:'Reservado',sold:'Vendido',rented:'Alugado',
 pending:'Pendente',paid:'Pago',overdue:'Em atraso',review:'Em análise',
 active:'Ativo',draft:'Rascunho',closed:'Encerrado',cancelled:'Cancelado',
 canceled:'Cancelado',returned:'Devolvido',completed:'Concluído',
 approved:'Aprovado',rejected:'Rejeitado',partial:'Parcialmente pago',
 partially_paid:'Parcialmente pago',late:'Em atraso',open:'Em aberto',
 unavailable:'Indisponível',maintenance:'Manutenção',
 delivered:'Entregue',archived:'Arquivado',inactive:'Inativo',
 historical:'Histórico',defaulted:'Inadimplente',acquired:'Adquirido',
 signed:'Assinado',awaiting:'Aguardando',processing:'Processando'
};
const statusPt=value=>value==null||value===''?'—':statusLabels[String(value).toLowerCase()]||String(value);
const deviceStatusOptions=['available','maintenance','inactive'];
const optionalMoney=value=>value==null?'—':money(value);
const normalizeDocumentSearch=value=>String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('pt-BR').trim();
const matchesDocumentCustomer=(name,query)=>normalizeDocumentSearch(query).split(/\s+/).every(term=>normalizeDocumentSearch(name).includes(term));
const priceToCents=value=>value==null||value===''?null:Math.round(Number(value)*100);

const dateOnly=value=>String(value||'').slice(0,10);
const currentStatus=p=>p.status==='pending'&&dateOnly(p.due_at)&&dateOnly(p.due_at)<new Date().toISOString().slice(0,10)?'overdue':p.status;
const monthKey=value=>dateOnly(value).slice(0,7);
const monthLabel=value=>{if(!value)return '—';const [y,m]=value.split('-');return `${m}/${y}`};
const chartBarStyle={background:'linear-gradient(180deg,#29d3b1,#168eaa)',borderRadius:'5px 5px 0 0',minWidth:14};
function MiniBars({items,empty='Sem dados registrados'}){const max=Math.max(1,...items.map(x=>x.value));return items.length?<div style={{display:'flex',alignItems:'flex-end',gap:12,height:190,padding:'12px 4px 0',overflowX:'auto'}}>{items.map(x=><div key={x.key} title={`${x.label}: ${money(x.value)}`} style={{flex:'1 0 46px',minWidth:46,display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'flex-end',height:'100%',gap:5}}><small style={{fontSize:11,whiteSpace:'nowrap'}}>{money(x.value)}</small><div style={{...chartBarStyle,width:'65%',height:`${Math.max(x.value>0?3:0,Math.round(x.value/max*118))}px`}}/><small style={{fontSize:11,whiteSpace:'nowrap'}}>{x.label}</small></div>)}</div>:<p>{empty}</p>}
const nav=[['Dashboard',LayoutDashboard],['Simulador',Calculator],['Clientes e fiadores',Users],['Aparelhos',Smartphone],['Contratos',FileText],['Peças e Acessórios',Smartphone],['Manutenção',Settings],['Financeiro',Wallet],['Cobranças',Wallet],['Documentos',ShieldCheck],['Relatórios',Wallet],['Configurações',Settings]];
const inspectionFields=[['screen','Tela'],['touch','Touch'],['cameras','Câmeras'],['speakers','Alto-falantes'],['microphone','Microfone'],['buttons','Botões'],['charging','Carregamento'],['wifi','Wi-Fi'],['bluetooth','Bluetooth'],['face_id','Face ID'],['battery','Bateria'],['body','Carcaça'],['imei_verified','IMEI conferido']];
const kinds=[['client_video','Vídeo do aluguel'],['client_identity','RG e CPF — cliente'],['client_residence','Residência — cliente'],['client_income','Renda — cliente'],['guarantor_identity','RG e CPF — fiador'],['guarantor_residence','Residência — fiador'],['guarantor_income','Renda — fiador'],['signed_contract','Contrato Assinado']];

function calcularNegociacao({
  custo = 0,
  venda = 0,
  entrada = 0,
  parcelas = 12,
  juros = 8,
  modalidade = 'negociada',
  parcelaFixa = 0
}) {
  const n = Math.max(1, Math.round(Number(parcelas) || 1));
  const custoValor = Math.max(0, Number(custo) || 0);
  const vendaValor = Math.max(0, Number(venda) || 0);
  const entradaValor = Math.max(0, Math.min(vendaValor, Number(entrada) || 0));
  const saldo = vendaValor - entradaValor;
  const capital = Math.max(0, custoValor - entradaValor);

  const valorParcela = modalidade === 'tabelada'
    ? Math.max(0, Number(parcelaFixa) || 0)
    : saldo * (1 + Math.max(0, Number(juros) || 0) * n / 100) / n;

  const totalParcelas = valorParcela * n;
  const totalJuros = totalParcelas - saldo;
  const totalRecebido = entradaValor + totalParcelas;
  const lucroBruto = totalRecebido - custoValor;

  return {
    saldo,
    capital,
    valorParcela,
    totalParcelas,
    totalJuros,
    totalRecebido,
    lucroBruto,
    roi: capital > 0 ? lucroBruto / capital * 100 : 0,
    margem: totalRecebido > 0 ? lucroBruto / totalRecebido * 100 : 0,
    payback: valorParcela > 0 ? capital / valorParcela : 0,
    jurosImplicitos: saldo > 0
      ? (totalParcelas / saldo - 1) * 100 / n
      : 0
  };
}

// Fluxo econômico da entrada: dinheiro parcelado; aparelho de troca considerado no ato.
// Valores em centavos para evitar diferenças de arredondamento na divisão da entrada.
function calcularFluxoEntrada({custo, entradaDinheiro, troca, diluicao, parcelas, valorParcela}) {
  const centavos = v => Math.round(Math.max(0, Number(v) || 0) * 100);
  const custoCent = centavos(custo);
  const entradaCent = centavos(entradaDinheiro);
  const trocaCent = centavos(troca);
  const partes = Math.max(1, Math.min(3, Math.round(Number(diluicao) || 1)));
  const n = Math.max(1, Math.round(Number(parcelas) || 1));
  const parcelaCent = centavos(valorParcela);
  const base = Math.floor(entradaCent / partes);
  const entradas = Array.from({length: partes}, (_, i) => base + (i === partes - 1 ? entradaCent - base * partes : 0));
  const recebimentoInicial = entradas[0] + trocaCent;
  const capitalInicial = Math.max(0, custoCent - recebimentoInicial);
  let acumulado = recebimentoInicial;
  let payback = acumulado >= custoCent ? 0 : null;
  const fluxo = Array.from({length: Math.max(n, partes - 1)}, (_, i) => {
    const periodo = i + 1;
    const anterior = acumulado;
    const entradaNoPeriodo = periodo < partes ? entradas[periodo] : 0;
    const parcelaNoPeriodo = periodo <= n ? parcelaCent : 0;
    const recebido = entradaNoPeriodo + parcelaNoPeriodo;
    acumulado += recebido;
    if (payback === null && acumulado >= custoCent && recebido > 0) {
      payback = (periodo - 1) + (custoCent - anterior) / recebido;
    }
    return {periodo, entrada: entradaNoPeriodo / 100, parcela: parcelaNoPeriodo / 100,
      recebido: recebido / 100, acumulado: acumulado / 100,
      recuperado: Math.min(custoCent, acumulado) / 100};
  });
  return {entradas: entradas.map(v => v / 100), recebimentoInicial: recebimentoInicial / 100,
    capitalInicial: capitalInicial / 100, payback, fluxo};
}

function TechnicalReset({req}){
 const [enabled,setEnabled]=useState(false),[password,setPassword]=useState(''),[confirmation,setConfirmation]=useState(''),[busy,setBusy]=useState(false),[result,setResult]=useState('');
 useEffect(()=>{let live=true;req('/technical/reset-status').then(r=>{if(live)setEnabled(r.enabled)}).catch(()=>{});return()=>{live=false}},[]);
 if(!enabled)return null;
 return <section className="panel" style={{border:'1px solid #b45353',marginTop:16}}><h2>Limpeza técnica de registros</h2><p>Exclui os registros operacionais desta empresa. Preserva usuários, configurações e auditoria. Arquivos físicos no armazenamento não são excluídos. Operação irreversível.</p><form className="form-grid" onSubmit={async e=>{e.preventDefault();if(busy||confirmation!=='APAGAR REGISTROS'||!window.confirm('Excluir definitivamente os registros operacionais desta empresa?'))return;setBusy(true);setResult('');try{const r=await req('/technical/reset-operational',{method:'POST',body:{password,confirmation}});setResult('Limpeza concluída: '+r.total+' registros. Recarregue a página.');setConfirmation('')}catch(e){setResult(e.message)}finally{setPassword('');setBusy(false)}}}><label>Senha do administrador técnico<input type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required/></label><label>Digite APAGAR REGISTROS<input value={confirmation} onChange={e=>setConfirmation(e.target.value)} required/></label><button type="submit" className="secondary" style={{color:'var(--danger-text)'}} disabled={busy||!password||confirmation!=='APAGAR REGISTROS'}>{busy?'Limpando...':'Limpar registros operacionais'}</button></form>{result&&<p role="status">{result}</p>}</section>
}
const staffModules=[['Caixa PDV','pdv'],['Dashboard','dashboard'],['Simulador','simulator'],['Clientes e fiadores','customers'],['Aparelhos','inventory'],['Contratos','contracts'],['Peças e Acessórios','retail'],['Manutenção','maintenance'],['Financeiro','finance'],['Cobranças','collections'],['Documentos','documents'],['Relatórios','reports']];
function StaffManager({req}){
 const blank={name:'',email:'',password:'',enabled:true,permissions:[]};
 const [rows,setRows]=useState([]),[form,setForm]=useState(blank),[id,setId]=useState(''),[error,setError]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
 async function load(){try{setRows(await req('/users'))}catch(e){setError(e.message)}}
 useEffect(()=>{load()},[]);
 async function save(e){e.preventDefault();setBusy(true);setError('');setMessage('');try{await req(id?'/users/'+id:'/users',{method:id?'PUT':'POST',body:form});setForm(blank);setId('');setMessage('Usuário salvo. Sessões anteriores do funcionário serão encerradas.');await load()}catch(e){setError(e.message)}finally{setBusy(false)}}
 return <section className="panel"><h2>Usuários e permissões</h2><p>Gerencie os funcionários da loja. Configurações e gestão de usuários são exclusivas dos administradores.</p>{error&&<p className="error">{error}</p>}{message&&<p className="success">{message}</p>}<form onSubmit={save} className="form-grid"><label>Nome<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>E-mail<input type="email" required value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></label><label>{id?'Nova senha (opcional)':'Senha inicial (mínimo 12 caracteres)'}<input type="password" autoComplete="new-password" minLength={12} required={!id} value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/></label><label> Situação<select value={form.enabled?'active':'inactive'} onChange={e=>setForm({...form,enabled:e.target.value==='active'})}><option value="active">Ativo</option><option value="inactive">Desativado</option></select></label><div style={{gridColumn:'1 / -1'}}><h3>Permissões</h3><p>Marque apenas os módulos que este funcionário poderá acessar. Financeiro, Dashboard e Relatórios exibem dados consolidados; módulos operacionais consultam os dados necessários para seu trabalho.</p><div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(190px,1fr))',gap:12}}>{staffModules.map(([n,k])=><label key={k} style={{display:'flex',alignItems:'center',gap:8}}><input style={{width:'auto'}} type="checkbox" checked={form.permissions.includes(k)} onChange={e=>setForm({...form,permissions:e.target.checked?[...form.permissions,k]:form.permissions.filter(x=>x!==k)})}/>{n}</label>)}</div></div><button className="primary" disabled={busy}>{id?'Salvar alterações':'Cadastrar funcionário'}</button><button type="button" className="secondary" onClick={()=>{setId('');setForm(blank)}}>Novo / cancelar</button></form><h3>Funcionários cadastrados</h3>{rows.length===0&&<p>Nenhum funcionário cadastrado.</p>}{rows.map(x=><div className="record" key={x.id}><b>{x.name} — {x.enabled?'Ativo':'Desativado'}</b><span>{x.email}</span><small>{staffModules.filter(([,key])=>x.permissions.includes(key)).map(([name])=>name).join(' · ')||'Nenhum módulo autorizado'}</small><button className="secondary" onClick={()=>{setId(x.id);setForm({name:x.name,email:x.email,password:'',enabled:x.enabled,permissions:x.permissions})}}>Editar acesso</button></div>)}</section>
}
function PersonDocuments({person,req,download,onClose}){
 const [docs,setDocs]=useState([]),[kind,setKind]=useState('identity'),[file,setFile]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[revision,setRevision]=useState(0),[loading,setLoading]=useState(true);
 const path='/customers/'+person.id+'/documents';
 const labels={identity:'RG e CPF',residence:'Comprovante de residência',income:'Comprovante de renda',video:'Vídeo'};
 useEffect(()=>{let live=true;setLoading(true);req(path).then(x=>{if(live)setDocs(x)}).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});return()=>{live=false}},[path]);
 async function save(e){e.preventDefault();if(!file||busy)return;if(docs.some(d=>d.kind===kind)&&!window.confirm('Substituir documento desta categoria?'))return;const formElement=e.currentTarget;setBusy(true);setError('');try{const fd=new FormData();fd.append('kind',kind);fd.append('file',file);await req(path,{method:'POST',body:fd,formData:true});setDocs(await req(path));setRevision(x=>x+1);setFile(null);formElement.reset()}catch(err){setError(err.message)}finally{setBusy(false)}}
 return <section className="panel" id="person-documents"><h2>Documentos — {person.name}</h2><button type="button" className="secondary" onClick={onClose}>Fechar</button>{error&&<p className="error">{error}</p>}<form className="form-grid" onSubmit={save}><label>Categoria<select value={kind} onChange={e=>setKind(e.target.value)}>{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><label>Arquivo<input type="file" required accept={kind==='video'?'video/mp4,video/quicktime':'application/pdf,image/jpeg,image/png,image/webp'} onChange={e=>setFile(e.target.files?.[0]||null)}/></label><button className="primary" disabled={busy||loading||!file}>{busy?'Enviando...':docs.some(d=>d.kind===kind)?'Substituir documento':'Enviar documento'}</button></form><DocumentWorkspace documents={docs} categories={Object.entries(labels)} req={req} pathFor={d=>path+'/'+d.id} download={download} revision={revision} loading={loading}/></section>
}
function ThemeToggle(){const [theme,setTheme]=useState(()=>document.documentElement.dataset.theme||'light');useEffect(()=>{const sync=()=>setTheme(document.documentElement.dataset.theme||'light');window.addEventListener('canog-theme',sync);return()=>window.removeEventListener('canog-theme',sync)},[]);return <button type="button" className="secondary theme-toggle" onClick={()=>{const next=theme==='light'?'dark':'light';document.documentElement.dataset.theme=next;try{localStorage.setItem('canog-theme',next)}catch{}window.dispatchEvent(new Event('canog-theme'))}} aria-label={theme==='light'?'Ativar tema escuro':'Ativar tema claro'}>{theme==='light'?'☾ Escuro':'☀ Claro'}</button>}
try{document.documentElement.dataset.theme=localStorage.getItem('canog-theme')==='dark'?'dark':'light'}catch{document.documentElement.dataset.theme='light'}
function DeviceAction({label,icon:Icon,color,onClick,disabled=false}){return <button type="button" className="secondary" title={label} aria-label={label} disabled={disabled} onClick={onClick} style={{display:"inline-flex",alignItems:"center",justifyContent:"center",padding:6,minWidth:32,minHeight:32,color:disabled?"#94a3b8":color,opacity:disabled ? 0.55 : 1}}><Icon size={18} aria-hidden="true"/></button>}
function App(){const [deviceFilters,setDeviceFilters]=useState({...initialDeviceFilters}),[deviceSale,setDeviceSale]=useState(null);const [documentSearch,setDocumentSearch]=useState('');const docRequest=useRef({id:'',seq:0});const [docListLoading,setDocListLoading]=useState(false),[docRevision,setDocRevision]=useState(0);const [deviceView,setDeviceView]=useState(null);const [documentPerson,setDocumentPerson]=useState(null);const [deviceEdit,setDeviceEdit]=useState(null);const [profile,setProfile]=useState(null);const [opFilter,setOpFilter]=useState('all'),[overviewRefresh,setOverviewRefresh]=useState(0);const [personFilter,setPersonFilter]=useState("all"),[personSearch,setPersonSearch]=useState("");const [historyFile,setHistoryFile]=useState(null),[historyPreview,setHistoryPreview]=useState(null),[historyBusy,setHistoryBusy]=useState(false);const [inventoryFile,setInventoryFile]=useState(null),[inventoryPreview,setInventoryPreview]=useState(null),[inventoryBusy,setInventoryBusy]=useState(false);const[token,setToken]=useState(sessionStorage.getItem('canog_token')||''),[portalToken,setPortalToken]=useState(sessionStorage.getItem('canog_portal')||''),[portal,setPortal]=useState(false),[page,setPage]=useState('Dashboard'),[menu,setMenu]=useState(false),[login,setLogin]=useState({email:'',password:''}),[portalLogin,setPortalLogin]=useState({cpf:'',password:'',tenant_id:''}),[customers,setCustomers]=useState([]),[devices,setDevices]=useState([]),[contracts,setContracts]=useState([]),[installments,setInstallments]=useState([]),[dash,setDash]=useState({}),[settings,setSettings]=useState({}),[me,setMe]=useState(null),[message,setMessage]=useState(''),[error,setError]=useState(''),[form,setForm]=useState({}),[editingCustomerId,setEditingCustomerId]=useState(''),[legalLoading,setLegalLoading]=useState(false),[simContractDraft,setSimContractDraft]=useState(null),[selected,setSelected]=useState(''),[docs,setDocs]=useState([]),[sim,setSim]=useState({price_cents:250000,cost_cents:180000,entry_cents:50000,trade_in_cents:0,count:12,rate_pct:8,mode:'price',negotiated_installment_cents:26500}),[result,setResult]=useState(null),[dueAlerts,setDueAlerts]=useState(null),[legalStatus,setLegalStatus]=useState(null),[legalContract,setLegalContract]=useState(''),[legalForm,setLegalForm]=useState({}),[inspectionContract,setInspectionContract]=useState(''),[inspection,setInspection]=useState({checks:{},observations:'',accessories:''}),[financeSearch,setFinanceSearch]=useState(''),[financeStatus,setFinanceStatus]=useState('todos'),[financeMonth,setFinanceMonth]=useState(''),[detailContractId,setDetailContractId]=useState(''),[contractStatusFilter,setContractStatusFilter]=useState('todos'),[financeProofOnly,setFinanceProofOnly]=useState(false),[collectionSearch,setCollectionSearch]=useState(''),[collectionOrder,setCollectionOrder]=useState('dias'),[detailReturnPage,setDetailReturnPage]=useState('Financeiro'),[collectionHistory,setCollectionHistory]=useState([]),[historyCustomer,setHistoryCustomer]=useState(''),[historyForm,setHistoryForm]=useState({channel:'whatsapp',outcome:'no_reply',contract_id:'',notes:'',follow_up_date:''}),[historySaving,setHistorySaving]=useState(false);
async function req(path,{method='GET',body,auth=token,formData=false}={}){
 let r;
 try{r=await fetch(BASE+path,{method,headers:{...(auth?{Authorization:'Bearer '+auth}:{}),...(body&&!formData?{'Content-Type':'application/json'}:{})},body:body?(formData?body:JSON.stringify(body)):undefined})}catch{throw Error('Não foi possível conectar ao servidor. Tente novamente.')}
 if(!r.ok){let e;try{e=await r.json()}catch{};const d=e?.detail;
 const fallback='Não foi possível concluir a operação. Confira os dados e tente novamente.';
 let msg;
 if(r.status>=500)msg='Serviço temporariamente indisponível. Tente novamente.';
 else if(r.status===401)msg=path.endsWith('/login')?'E-mail ou senha incorretos.':'Sua sessão expirou. Entre novamente.';
 else if(r.status===403)msg=d==='Senha incorreta'?'Senha incorreta.':'Você não tem permissão para realizar esta operação.';
 else if(d==='IMEI já cadastrado')msg='Este aparelho já está cadastrado no estoque.';
 else if(Array.isArray(d))msg=d.some(x=>x?.loc?.includes('imei'))?'Informe um IMEI com 15 números.':d.some(x=>x?.loc?.includes('cpf'))?'Confira o CPF informado.':d.some(x=>x?.type==='missing')?'Preencha os campos obrigatórios.':fallback;
 else if(typeof d==='string'&&d.length<350&&!/traceback|exception|sqlalchemy|stack trace|\bSQL\b|\bJWT_SECRET\b|\[|\{/i.test(d))msg=d;
 else if(typeof d?.message==='string')msg=d.message;
 else msg=r.status===404?'Registro não encontrado.':fallback;
 throw Error(msg)}
 try{return await (r.headers.get('content-type')?.includes('application/json')?r.json():r.blob())}catch{throw Error('Não foi possível ler a resposta do servidor. Tente novamente.')}
}
function allowed(n,p=profile){return !!p&&(p.role==='admin'||(n==='Detalhes do contrato'?p.permissions.includes('contracts'):staffModules.some(([name,key])=>name===n&&p.permissions.includes(key))))}
async function refresh(){if(!token)return;setOverviewRefresh(x=>x+1);try{const p=await req('/auth/me');setProfile(p);const keys=new Set(p.permissions);const admin=p.role==='admin';const tasks=[['/customers',setCustomers, ['customers','contracts','finance','collections','documents','maintenance'],[]],['/devices',setDevices,['inventory','contracts'],[]],['/contracts',setContracts,['contracts','finance','collections','documents','dashboard'],[]],['/installments',setInstallments,['finance','collections','contracts','dashboard'],[]],[admin||keys.has('dashboard')?'/dashboard':'/reports/overview',setDash,['dashboard','reports'],{}],['/settings',setSettings,[],{}],['/collections/history',setCollectionHistory,['collections'],[]]];await Promise.all(tasks.map(async ([path,set,needed,empty])=>{if(admin||needed.some(k=>keys.has(k)))set(await req(path));else set(empty)}));}catch(e){setError(e.message);setProfile(null);}}
useEffect(()=>{if(token)refresh();else setProfile(null)},[token]);
useEffect(()=>{if(page==='Financeiro'&&opFilter==='device-sales'){const t=setTimeout(()=>document.getElementById('canog-device-sales-finance')?.scrollIntoView({behavior:'smooth',block:'start'}),80);return()=>clearTimeout(t)}},[page,opFilter]);
useEffect(()=>{if(profile&&!allowed(page)){setPage(nav.find(([n])=>allowed(n))?.[0]||'Sem acesso')}},[profile,page]);
useEffect(()=>{let live=true;if(profile&&['Aparelhos','Contratos'].includes(page)&&allowed(page))req('/devices').then(x=>{if(live)setDevices(x)}).catch(e=>{if(live)setError(e.message)});return()=>{live=false}},[page]);
useEffect(()=>{let live=true;if(profile&&page==='Contratos'&&allowed(page))req('/contracts').then(x=>{if(live)setContracts(x)}).catch(e=>{if(live)setError(e.message)});return()=>{live=false}},[page]);
useEffect(()=>{if(portal&&portalToken)req('/portal/me',{auth:portalToken}).then(setMe).catch(e=>setError(e.message))},[portal,portalToken]);
// Ao trocar de tela, iniciar a nova página no topo, inclusive ao abrir um contrato.
useEffect(()=>{
  const frame=window.requestAnimationFrame(()=>{
    window.scrollTo({top:0,left:0,behavior:'instant'});
    document.querySelectorAll('.main, .content').forEach(el=>{
      if(el.scrollTop>0)el.scrollTop=0;
    });
  });
  return ()=>window.cancelAnimationFrame(frame);
},[page,detailContractId]);

async function act(fn){setError('');setMessage('');try{const t=await fn();setMessage('Operação concluída.');await refresh();return t}catch(e){setError(e.message)}}
async function signIn(e){e.preventDefault();setError('');setMessage('');try{const a=await req('/auth/login',{method:'POST',body:login,auth:''});sessionStorage.setItem('canog_token',a.access_token);setToken(a.access_token)}catch(e){setError(e.message)}}
async function signPortal(e){e.preventDefault();setError('');setMessage('');try{const a=await req('/portal/login',{method:'POST',body:portalLogin,auth:''});sessionStorage.setItem('canog_portal',a.access_token);setPortalToken(a.access_token)}catch(e){setError(e.message)}}
async function sendPortalProof(installmentId,file){if(!file)return;setError('');setMessage('');try{const fd=new FormData();fd.append('file',file);await req('/portal/installments/'+installmentId+'/proof',{method:'POST',body:fd,auth:portalToken,formData:true});const updated=await req('/portal/me',{auth:portalToken});setMe(updated);setMessage('Comprovante enviado para análise.')}catch(e){setError(e.message)}}
const field=(label,key,type='text',placeholder='')=><label>{label}<input type={type} placeholder={placeholder} value={form[key]??''} onChange={e=>setForm({...form,[key]:e.target.value})}/></label>;
const sel=(label,key,options)=><label>{label}<select value={form[key]||''} onChange={e=>setForm({...form,[key]:e.target.value})}><option value=''>Selecione</option>{options.map(o=><option value={o.id} key={o.id}>{o.name||o.model}</option>)}</select></label>;
async function submitCustomer(e){e.preventDefault();const id=editingCustomerId;const saved=await act(()=>req(id?'/customers/'+id:'/customers',{method:id?'PATCH':'POST',body:{name:form.name,cpf:String(form.cpf||'').replace(/\D/g,''),phone:form.phone||'',email:form.email||'',address:form.address||'',classification:form.classification||null}}));if(saved){setForm({});setEditingCustomerId('')}}
function editCustomer(c){setEditingCustomerId(c.id);setForm({name:c.name||'',cpf:c.cpf||'',phone:c.phone||'',email:c.email||'',address:c.address||'',classification:c.roles?.length===2?'both':c.roles?.[0]||''});setError('');setMessage('Edite os dados abaixo e clique em Salvar alterações.');window.requestAnimationFrame(()=>document.getElementById('canog-customer-editor')?.scrollIntoView({behavior:'smooth',block:'start'}));}
const [editContractForm,setEditContractForm]=useState(null);
const [editLegalForm,setEditLegalForm]=useState(null);
async function openEditableContract(id){
 const c=contracts.find(x=>x.id===id);if(!c)return;
 setEditContractForm({customer_id:c.customer_id||'',guarantor_id:c.guarantor_id||'',device_id:c.device_id||'',installments_count:String(c.installments_count||''),installment:String((c.installment_cents||0)/100),entry:String((c.entry_cents||0)/100),trade:String((c.trade_in_cents||0)/100),residual:String((c.residual_cents||0)/100),first_due:dateOnly(c.first_due)});
 setEditLegalForm(null);
 try{const d=await req('/contracts/'+id+'/legal-details');setEditLegalForm({...d,activation_fee:String((d.activation_fee_cents||0)/100),contract_date:dateOnly(d.contract_date),contract_end_date:dateOnly(d.contract_end_date),inspection_date:dateOnly(d.inspection_date)});}catch(e){setError('Dados complementares: '+e.message)}
 openContract(id);
}
async function saveEditableContract(e){
 e.preventDefault();if(!selectedContract||!['draft','active'].includes(selectedContract.status))return;
 setError('');setMessage('');
 try{
  const d=editContractForm;
  await req('/contracts/'+selectedContract.id,{method:'PATCH',body:{customer_id:d.customer_id,guarantor_id:d.guarantor_id||null,device_id:d.device_id,installments_count:Number(d.installments_count),installment_cents:Math.round(Number(d.installment)*100),entry_cents:Math.round(Number(d.entry)*100),trade_in_cents:Math.round(Number(d.trade)*100),residual_cents:Math.round(Number(d.residual)*100),first_due:d.first_due?new Date(d.first_due+'T12:00:00').toISOString():null}});
  if(editLegalForm){const l=editLegalForm;await req('/contracts/'+selectedContract.id+'/legal-details',{method:'PUT',body:{customer_postal_code:l.customer_postal_code||'',customer_marital_status:l.customer_marital_status||'',customer_occupation:l.customer_occupation||'',guarantor_postal_code:l.guarantor_postal_code||'',customer_instagram:l.customer_instagram||'',guarantor_instagram:l.guarantor_instagram||'',guarantor_marital_status:l.guarantor_marital_status||'',device_condition:l.device_condition||'',entry_payment_method:l.entry_payment_method||'',activation_fee_cents:Math.round(Number(l.activation_fee||0)*100),contract_date:l.contract_date||null,contract_end_date:l.contract_end_date||null,inspection_date:l.inspection_date||null}})}
  setMessage('Alterações salvas. Confira o contrato antes de gerar o PDF.');await refresh();
 }catch(e){setError('Não foi possível salvar todas as alterações: '+e.message);await refresh()}
}
async function openLegalDetails(id){setError('');setMessage('');setLegalLoading(true);try{const data=await req('/contracts/'+id+'/legal-details');setLegalForm({...data,activation_fee:((Number(data?.activation_fee_cents)||0)/100).toFixed(2),contract_date:dateOnly(data?.contract_date),contract_end_date:dateOnly(data?.contract_end_date),inspection_date:dateOnly(data?.inspection_date)});setLegalContract(id)}catch(e){setError('Não foi possível carregar os dados jurídicos: '+e.message)}finally{setLegalLoading(false)}}
async function inventoryImport(action){
 if(!inventoryFile)return;
 setInventoryBusy(true);setError('');setMessage('');
 try{
  const fd=new FormData();fd.append('file',inventoryFile);
  const data=await req('/imports/inventory/'+action,{method:'POST',body:fd,formData:true});
  if(action==='preview')setInventoryPreview(data);
  else{setMessage(`Importados ${data.created} aparelhos; ignorados ${data.skipped}.`);setInventoryPreview(null);setInventoryFile(null);await refresh()}
 }catch(e){setError(e.message)}finally{setInventoryBusy(false)}
}
 async function previewHistory(){if(!historyFile)return;setHistoryBusy(true);setError('');setMessage('');try{const fd=new FormData();fd.append('file',historyFile);setHistoryPreview(await req('/imports/history/preview',{method:'POST',body:fd,formData:true}))}catch(e){setError(e.message)}finally{setHistoryBusy(false)}}
async function confirmHistory(){if(!historyFile||!historyPreview)return; if(!window.confirm('Importar vendas e parcelas históricas? Os saldos sem histórico serão considerados em aberto.'))return;setHistoryBusy(true);setError('');setMessage('');try{const fd=new FormData();fd.append('file',historyFile);const data=await req('/imports/history/confirm',{method:'POST',body:fd,formData:true});setMessage(`Importação concluída: ${data.created_sales} vendas e ${data.created_installments} parcelas. ${data.skipped_sales} vendas já existentes.`);setHistoryPreview(null);await refresh()}catch(e){setError(e.message)}finally{setHistoryBusy(false)}}
 async function submitDevice(e){e.preventDefault();await act(async()=>{await req('/devices',{method:'POST',body:{model:form.model,imei:String(form.imei||'').replace(/\s+/g,''),cost_cents:Math.round(Number(form.cost)*100),sale_price_cents:priceToCents(form.sale_price),status:form.device_status||'available',color:form.color||'',capacity:form.capacity||'',serial_number:form.serial_number?.trim()||null,battery_health:form.battery_health==null||form.battery_health===''?null:Number(form.battery_health)}});setForm({})})}
async function submitContract(e){e.preventDefault();if(simContractDraft?.periodo!=='Mensal' && simContractDraft){setError('O backend ainda não recebe periodicidade semanal ou diária. Ajuste a simulação para Mensal antes de salvar.');return;}if(simContractDraft?.diluicao>1){setError('Entrada diluída em 2x ou 3x ainda não pode ser salva: o backend precisa registrar os vencimentos adicionais. Para evitar cobranças incorretas, aguarde a próxima integração.');return;} await act(async()=>{await req('/contracts',{method:'POST',body:{customer_id:form.customer_id,guarantor_id:form.guarantor_id,device_id:form.device_id,installments_count:Number(form.count),installment_cents:Math.round(Number(form.installment)*100),entry_cents:Math.round(Number(form.entry||0)*100),trade_in_cents:Math.round(Number(form.trade||0)*100),residual_cents:Math.round(Number(form.residual||0)*100),first_due:new Date(form.due+'T12:00:00').toISOString()}});setForm({});setSimContractDraft(null)})}
async function getDocs(id){const changed=docRequest.current.id!==id;const seq=docRequest.current.seq+1;docRequest.current={id,seq};setSelected(id);if(changed||!id)setDocs([]);setDocListLoading(!!id);if(!id)return;try{const data=await req('/contracts/'+id+'/documents');if(docRequest.current.seq===seq)setDocs(data)}catch(e){if(docRequest.current.seq===seq)setError(e.message)}finally{if(docRequest.current.seq===seq)setDocListLoading(false)}}
async function upload(e){e.preventDefault();const formElement=e.currentTarget;const fd=new FormData(formElement);const id=selected;if(!id){setError('Selecione um contrato.');return}setError('');setMessage('');try{await req('/contracts/'+id+'/documents',{method:'POST',body:fd,formData:true});formElement.reset();if(docRequest.current.id===id){await getDocs(id);setDocRevision(x=>x+1)}setMessage('Documento enviado com sucesso.');await refresh()}catch(e){setError(e.message)}}
async function openInspection(id){try{const data=await req('/contracts/'+id+'/inspection');setInspection(data);setInspectionContract(id)}catch(e){setError(e.message)}}
async function download(path,filename){try{const blob=await req(path);const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)}catch(e){setError(e.message)}}
async function downloadPortalQr(){try{const blob=await req('/portal/pix-qr',{auth:portalToken});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='pix-canog.png';a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)}catch(e){setError(e.message)}}
function logout(){setProfile(null);setCustomers([]);setDevices([]);setContracts([]);setInstallments([]);setDash({});setSettings({});setCollectionHistory([]);sessionStorage.removeItem('canog_token');setToken('');setPage('Dashboard');window.location.reload()}
const contractsById=new Map(contracts.map(c=>[c.id,c]));
const clientOptions=customers.filter(c=>c.roles?.includes('client'));
const guarantorOptions=customers.filter(c=>c.roles?.includes('guarantor'));
const activeContractsByCustomer=new Map();
for(const contract of contracts){if(contract.status!=='active'||!contract.customer_id)continue;const list=activeContractsByCustomer.get(contract.customer_id)||[];list.push(contract);activeContractsByCustomer.set(contract.customer_id,list);}
const visiblePeople=customers.filter(c=>(personFilter==='all'||(personFilter==='none'?!c.roles?.length:c.roles?.includes(personFilter)))&&`${c.name||''} ${c.cpf||''}`.toLowerCase().includes(personSearch.toLowerCase()));
const customersById=new Map(customers.map(c=>[c.id,c]));
const customerNameForContract=c=>customersById.get(c?.customer_id)?.name||'Cliente não identificado';
const documentContracts=contracts.filter(c=>matchesDocumentCustomer(customerNameForContract(c),documentSearch));
function changeDocumentSearch(value){
 setDocumentSearch(value);
 if(selected&&!contracts.some(c=>c.id===selected&&matchesDocumentCustomer(customerNameForContract(c),value)))getDocs('');
}
const devicesById=new Map(devices.map(d=>[d.id,d]));
const contractCustomer=p=>customersById.get(contractsById.get(p.contract_id)?.customer_id)?.name||'Cliente não identificado';
const financeRows=installments.filter(p=>{const search=financeSearch.trim().toLocaleLowerCase('pt-BR');return (!search||[contractCustomer(p),p.contract_id,String(p.number)].some(v=>String(v||'').toLocaleLowerCase('pt-BR').includes(search)))&&(financeStatus==='todos'||currentStatus(p)===financeStatus)&&(!financeProofOnly||(p.status==='review'&&Boolean(p.proof_id)))&&(!financeMonth||monthKey(p.due_at)===financeMonth)}).sort((a,b)=>String(a.due_at).localeCompare(String(b.due_at)));
const financeTotal=financeRows.reduce((sum,p)=>sum+Number(p.amount_cents||0),0);
const months=[...new Set(installments.map(p=>monthKey(p.due_at)).filter(Boolean))].sort();
const dueByMonth=months.map(key=>({key,label:monthLabel(key),value:installments.filter(p=>monthKey(p.due_at)===key&&p.status!=='paid').reduce((sum,p)=>sum+Number(p.amount_cents||0),0)}));
const receivedMonths=[...new Set(installments.filter(p=>p.status==='paid'&&p.paid_at).map(p=>monthKey(p.paid_at)).filter(Boolean))].sort();
const paidByMonth=receivedMonths.map(key=>({key,label:monthLabel(key),value:installments.filter(p=>p.status==='paid'&&monthKey(p.paid_at)===key).reduce((sum,p)=>sum+Number(p.amount_cents||0),0)}));
const receivedAmount=Math.max(0,Number(dash.received_cents||0));
const outstandingAmount=Math.max(0,Number(dash.outstanding_cents||0));
const financialTotal=receivedAmount+outstandingAmount;
const receivedPercent=financialTotal?receivedAmount/financialTotal*100:0;
const paidCount=installments.filter(p=>p.status==='paid').length;
const overdueCount=installments.filter(p=>currentStatus(p)==='overdue').length;
const partialCount=installments.filter(p=>['partial','partially_paid'].includes(p.status)).length;
const pendingCount=installments.filter(p=>!['paid','overdue','partial','partially_paid'].includes(currentStatus(p))).length;
const installmentGroups=[{label:'Pagas',count:paidCount,color:'#29d3b1'},{label:'Em atraso',count:overdueCount,color:'#f97373'},{label:'Parciais',count:partialCount,color:'#f5b95e'},{label:'Outras em aberto',count:pendingCount,color:'#64a8f4'}];
const chartGridStyle={display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,360px),1fr))',gap:16,alignItems:'stretch'};
const selectedContract=contractsById.get(detailContractId);
const selectedCustomer=selectedContract&&customersById.get(selectedContract.customer_id);
const selectedDevice=selectedContract&&devicesById.get(selectedContract.device_id);
function openContract(id){if(!allowed('Contratos'))return;setDetailReturnPage(page);setDetailContractId(id);setPage('Detalhes do contrato');setError('');setMessage('')}
 const todayLocal=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
 const daysLate=due=>{const date=dateOnly(due);if(!/^\d{4}-\d{2}-\d{2}$/.test(date))return 0;const [y,m,d]=date.split('-').map(Number),[ty,tm,td]=todayLocal().split('-').map(Number);return Math.max(0,Math.floor((Date.UTC(ty,tm-1,td)-Date.UTC(y,m-1,d))/86400000))};
 const collectionGroups=new Map();
 installments.forEach(p=>{if(!['pending','overdue','partial','partially_paid','late'].includes(p.status)||daysLate(p.due_at)<=0||p.proof_id||p.status==='review')return;const contract=contractsById.get(p.contract_id);if(!contract||contract.status!=='active')return;const customer=customersById.get(contract.customer_id);const key=contract.customer_id||p.contract_id;if(!collectionGroups.has(key))collectionGroups.set(key,{key,customer,items:[],amount:0,days:0,contracts:new Set()});const g=collectionGroups.get(key);g.items.push(p);g.amount+=Number(p.open_cents??p.remaining_cents??p.balance_cents??p.amount_cents??0);g.days=Math.max(g.days,daysLate(p.due_at));g.contracts.add(p.contract_id)});
 const collectionRows=[...collectionGroups.values()].filter(g=>!collectionSearch.trim()||[g.customer?.name,g.customer?.phone,...g.contracts].some(v=>String(v||'').toLocaleLowerCase('pt-BR').includes(collectionSearch.trim().toLocaleLowerCase('pt-BR')))).sort((a,b)=>collectionOrder==='valor'?b.amount-a.amount:collectionOrder==='nome'?String(a.customer?.name||'').localeCompare(String(b.customer?.name||''),'pt-BR'):b.days-a.days);
 const collectionAmount=collectionRows.reduce((a,g)=>a+g.amount,0);
 function collectionWhatsapp(g){const phone=String(g.customer?.phone||'').replace(/\D/g,'');const normalized=phone.length===11||phone.length===10?'55'+phone:phone;if(!/^55\d{10,11}$/.test(normalized)){setError('Telefone ausente ou inválido. Atualize o cadastro do cliente antes de abrir o WhatsApp.');return}const name=String(g.customer?.name||'cliente').trim().split(' ')[0];const lines=g.items.slice().sort((a,b)=>String(a.due_at).localeCompare(String(b.due_at))).map(p=>`Parcela ${p.number}, vencimento ${dateOnly(p.due_at).split('-').reverse().join('/')}: ${money(p.open_cents??p.remaining_cents??p.balance_cents??p.amount_cents)}`);const msg=`Olá, ${name}! Tudo bem? Aqui é da CANOG. Identificamos parcelas que constam em aberto no nosso sistema:\n\n${lines.join('\n')}\n\nTotal registrado: ${money(g.amount)}. Caso já tenha realizado o pagamento, por favor desconsidere esta mensagem e nos envie o comprovante para conferência. Podemos conversar sobre a regularização?`;window.open('https://wa.me/'+normalized+'?text='+encodeURIComponent(msg),'_blank','noopener,noreferrer')}
  const channelNames={whatsapp:'WhatsApp',phone:'Ligação',other:'Outro'};
  const outcomeNames={no_reply:'Sem resposta',promise:'Promessa de pagamento',negotiation:'Negociação',payment_reported:'Pagamento informado',contacted:'Contato realizado',other:'Outro'};
  function beginCollectionRecord(g){setHistoryCustomer(g.key);setHistoryForm({channel:'whatsapp',outcome:'no_reply',contract_id:[...g.contracts][0]||'',notes:'',follow_up_date:''});setError('');setMessage('')}
  async function saveCollectionRecord(e){e.preventDefault();if(!historyCustomer)return;setHistorySaving(true);setError('');setMessage('');try{await req('/collections/history',{method:'POST',body:{customer_id:historyCustomer,contract_id:historyForm.contract_id||null,channel:historyForm.channel,outcome:historyForm.outcome,notes:historyForm.notes,follow_up_date:historyForm.follow_up_date||null}});setCollectionHistory(await req('/collections/history'));setHistoryCustomer('');setMessage('Cobrança registrada no histórico.')}catch(err){setError(err.message)}finally{setHistorySaving(false)}}
 function openDashboardCard(kind){setError('');setMessage('');if(kind==='active'||kind==='draft'){setContractStatusFilter(kind);setPage('Contratos')}else{setFinanceSearch('');setFinanceMonth('');setFinanceStatus(kind==='overdue'?'overdue':'review');setFinanceProofOnly(kind==='proofs');setPage('Financeiro')}setMenu(false)}

if(portal)return <div className="auth-bg"><div className="auth-card"><ThemeToggle/><div className="brand-lockup portal-brand"><img src="/canog-logo.png" alt="CANOG"/><span>PORTAL DO CLIENTE</span></div><h1>Área do cliente</h1><p>Seu contrato e suas parcelas em um só lugar.</p><button className="secondary" onClick={()=>setPortal(false)}>Voltar ao painel</button>{!portalToken?<form onSubmit={signPortal}><label>Código da loja<input required value={portalLogin.tenant_id} onChange={e=>setPortalLogin({...portalLogin,tenant_id:e.target.value})}/></label><label>CPF<input required value={portalLogin.cpf} onChange={e=>setPortalLogin({...portalLogin,cpf:e.target.value})}/></label><label>Senha<input type="password" required value={portalLogin.password} onChange={e=>setPortalLogin({...portalLogin,password:e.target.value})}/></label><button className="primary">Entrar</button></form>:<><h2>Olá, {me?.name}</h2><p>Chave PIX: {me?.pix_key||'Não configurada'}</p><button className="secondary" onClick={()=>navigator.clipboard.writeText(me?.pix_key||'')}>Copiar chave PIX</button><button className="secondary" onClick={()=>downloadPortalQr()}>Visualizar QR cadastrado</button><h3>Parcelas</h3>{me?.installments?.map(p=><div className="record" key={p.id}><b>Parcela {p.number} — {money(p.amount_cents)}</b><span>{statusPt(p.status)} · {p.due_at.slice(0,10)}</span>{p.status==='review'&&<small>Comprovante aguardando conferência.</small>}{p.status==='pending'&&<label>Enviar comprovante<input type="file" accept="image/*,.pdf" onChange={e=>sendPortalProof(p.id,e.target.files?.[0])}/></label>}</div>)}<button className="secondary" onClick={()=>{sessionStorage.removeItem('canog_portal');setPortalToken('');setMe(null)}}>Sair</button></>}{error&&<p className="error">{error}</p>}</div></div>;
if(!token)return <LoginScreen login={login} setLogin={setLogin} onSubmit={signIn} error={error} onPortal={()=>{setPortal(true);setError('')}}/>;
if(!profile)return <LoginScreen loading error={error} onRetry={refresh} onLogout={logout}/>;
if(location.pathname==='/pdv')return profile.role==='admin'||profile.permissions.includes('pdv')?<PDV req={req} profile={profile} logout={logout} themeToggle={<ThemeToggle/>}/>:<div className="auth-card"><ThemeToggle/>Acesso ao caixa não autorizado.<button onClick={logout}>Sair</button></div>;
return <div className="app"><aside className={'sidebar '+(menu?'show':'')}><div className="brand-lockup"><img src="/canog-logo.png" alt="CANOG"/><span>GESTÃO</span></div><small className="side-note">CONTROLE OPERACIONAL</small><nav>{nav.filter(([n])=>allowed(n)).map(([n,I])=><button className={page===n?'active':''} key={n} onClick={()=>{setOpFilter('all');setPage(n);setMenu(false);setError('');setMessage('')}}><I size={18}/>{n}</button>)}</nav><div className="sidebar-bottom">{(profile.role==='admin'||profile.permissions.includes('pdv'))&&<a className="secondary" href="/pdv" target="_blank" rel="noopener">Abrir caixa PDV</a>}<button onClick={logout}><LogOut size={17}/> Sair</button><small>CANOG GESTÃO · PLATAFORMA</small></div></aside><main className="main"><header className="topbar"><button className="menu-button" onClick={()=>setMenu(!menu)}><Menu/></button><span>CANOG Gestão / <b>{page}</b></span><div className="theme-actions"><ThemeToggle/><span className="account">{profile.role==='admin'?'Administrador':'Funcionário'}</span></div></header><div className="content"><div className="page-heading"><div><small>PAINEL CANOG</small><h1>{page}</h1></div><button className="secondary" onClick={refresh}>Atualizar dados</button></div>{error&&<div className="error">{error}</div>}{message&&<div className="success">{message}</div>}{!allowed(page)?<p>{page==='Sem acesso'?(allowed('Caixa PDV')?'Seu acesso está limitado ao caixa. Use Abrir caixa PDV no menu lateral.':'Nenhum módulo autorizado. Procure o administrador da loja.'):'Selecione um módulo autorizado.'}</p>:<>{page==='Configurações'&&profile.role==='admin'&&<StaffManager req={req}/>} {['Peças e Acessórios','Manutenção','Financeiro','Relatórios'].includes(page)&&<Operations key={page} req={req} page={page} customers={customers} initialFilter={opFilter} showSummary={profile.role==='admin'||profile.permissions.some(k=>['dashboard','finance','reports'].includes(k))} canPDV={allowed('Caixa PDV')} onInventoryChange={async()=>{if(allowed('Aparelhos')||allowed('Contratos'))setDevices(await req('/devices'));}}/>}
{page==='Dashboard'&&<><Overview req={req} refreshKey={overviewRefresh} canGo={allowed} go={(target,filter)=>{setOpFilter(filter||'all');if(target==='Aparelhos')setDeviceFilters({...initialDeviceFilters,status:filter==='sold'?'sold':'all'});if(target==='Financeiro')setFinanceProofOnly(false);setPage(target);setMenu(false)}}> <h2 style={{marginTop:24}}>Locações — posição consolidada</h2><div className="stats dashboard-stats">{[['Contratos ativos',dash.active_contracts,'active'],['Rascunhos',dash.draft_contracts,'draft'],['Recebido',money(dash.received_cents),null],['A receber',money(dash.outstanding_cents),null],['Parcelas vencidas',dash.overdue_count,'overdue'],['Comprovantes para conferir',dash.pending_proofs,'proofs']].map(([k,v,target])=>target&&allowed(['active','draft'].includes(target)?'Contratos':'Financeiro')?<button type="button" className="stat" key={k} onClick={()=>openDashboardCard(target)} title={`Abrir ${k.toLowerCase()}`} style={{cursor:'pointer',textAlign:'left',font:'inherit',color:'inherit',width:'100%',transition:'transform .15s,border-color .15s',border:'1px solid var(--chart-border)'}} onMouseEnter={e=>{e.currentTarget.style.transform='translateY(-3px)';e.currentTarget.style.borderColor='#29d3b1'}} onMouseLeave={e=>{e.currentTarget.style.transform='';e.currentTarget.style.borderColor='var(--chart-border)'}}><small>{k} ↗</small><strong style={{color:k==='Parcelas vencidas'?'var(--danger-text)':k==='Recebido'?'var(--success-text)':undefined}}>{v??0}</strong></button>:<div className="stat" key={k}><small>{k}</small><strong style={{color:k==='Parcelas vencidas'?'var(--danger-text)':k==='Recebido'?'var(--success-text)':undefined}}>{v??0}</strong></div>)}</div>
<div style={chartGridStyle}>
<section className="panel" style={{minWidth:0}}><h2>Parcelas a receber por vencimento</h2><p>Valores nominais das parcelas ainda não quitadas, por mês.</p><MiniBars items={dueByMonth.slice(-12)}/></section>
<section className="panel" style={{minWidth:0}}><h2>Recebido x a receber</h2><p>Distribuição dos valores financeiros consolidados no sistema.</p><div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:24,flexWrap:'wrap',padding:'18px 0'}}><div style={{position:'relative',width:168,height:168,flexShrink:0}}><svg viewBox="0 0 120 120" width="168" height="168" role="img" aria-label={`Recebido ${receivedPercent.toFixed(1)}% do total`}><circle cx="60" cy="60" r="46" fill="none" stroke="var(--chart-track)" strokeWidth="15"/><circle cx="60" cy="60" r="46" fill="none" stroke="#29d3b1" strokeWidth="15" strokeDasharray={`${receivedPercent/100*289.027} 289.027`} transform="rotate(-90 60 60)"/></svg><div style={{position:'absolute',inset:0,display:'flex',alignItems:'center',justifyContent:'center',flexDirection:'column'}}><strong style={{fontSize:25}}>{receivedPercent.toLocaleString('pt-BR',{maximumFractionDigits:1})}%</strong><small>recebido</small></div></div><div style={{display:'grid',gap:12}}><div><span style={{color:'#29d3b1'}}>●</span> Recebido<br/><strong>{money(receivedAmount)}</strong></div><div><span style={{color:'#7894b3'}}>●</span> A receber<br/><strong>{money(outstandingAmount)}</strong></div></div></div></section>
<section className="panel" style={{minWidth:0}}><h2>Situação das parcelas</h2><p>Quantidade de parcelas por situação atual.</p><div style={{display:'grid',gap:16,padding:'18px 0'}}>{installmentGroups.map(g=><div key={g.label}><div style={{display:'flex',justifyContent:'space-between',gap:12,marginBottom:6}}><span>{g.label}</span><strong>{g.count}</strong></div><div style={{height:13,borderRadius:8,background:'var(--chart-track)',overflow:'hidden'}}><div style={{height:'100%',width:`${installments.length?g.count/installments.length*100:0}%`,background:g.color,borderRadius:8}}/></div></div>)}</div><small>Total de parcelas: {installments.length}</small></section>
<section className="panel" style={{minWidth:0}}><h2>Recebimentos registrados por mês</h2><p>Parcelas quitadas com data de pagamento registrada. Valores históricos sem data individual não aparecem aqui.</p><MiniBars items={paidByMonth.slice(-12)} empty="Ainda não há pagamentos quitados com data individual registrada."/></section>
</div><section className="panel"><h2>Visão da operação</h2><p>Indicadores calculados a partir dos registros persistidos. Valores financeiros consolidados e parcelas podem seguir critérios distintos; confira os lançamentos históricos quando necessário.</p></section></Overview></>}

{page==='Clientes e fiadores'&&<>{documentPerson&&<PersonDocuments key={documentPerson.id} person={documentPerson} req={req} download={download} onClose={()=>setDocumentPerson(null)}/>}<section id="canog-customer-editor" className="panel" style={{scrollMarginTop:20}}><h2>{editingCustomerId?'Editar cliente ou fiador':'Novo cadastro'}</h2><form className="form-grid" onSubmit={submitCustomer}>{field('Nome completo','name')}{field('CPF (11 dígitos)','cpf')}{field('Telefone','phone')}{field('E-mail','email','email')}{field('Endereço','address')}<label>Classificação<select required value={form.classification||''} onChange={e=>setForm({...form,classification:e.target.value})}><option value=''>Selecione</option><option value='client'>Cliente</option><option value='guarantor'>Fiador</option><option value='both'>Cliente e fiador</option></select></label><button className="primary">{editingCustomerId?'Salvar alterações':'Cadastrar pessoa'}</button>{editingCustomerId&&<button type="button" className="secondary" onClick={()=>{setEditingCustomerId('');setForm({});setMessage('')}}>Cancelar edição</button>}</form></section><section className="panel"><h2>Pessoas cadastradas ({visiblePeople.length})</h2><div className="form-grid"><label>Filtrar<select value={personFilter} onChange={e=>setPersonFilter(e.target.value)}><option value="all">Todos</option><option value="client">Clientes</option><option value="guarantor">Fiadores</option><option value="none">Sem classificação</option></select></label><label>Buscar nome ou CPF<input value={personSearch} onChange={e=>setPersonSearch(e.target.value)}/></label></div><div className="table-scroll"><table><thead><tr><th>Nome</th><th>Classificação</th><th>CPF</th><th>Contato</th><th>Ações</th></tr></thead><tbody>{visiblePeople.map(c=><tr key={c.id}><td>{c.name}</td><td>{c.roles?.length===2?'Cliente e fiador':c.roles?.includes('client')?'Cliente':c.roles?.includes('guarantor')?'Fiador':'Sem classificação'}</td><td>{c.cpf}</td><td>{c.phone}</td><td><div className="actions"><button type="button" className="secondary" onClick={()=>editCustomer(c)}>Editar</button><button type="button" className="secondary" onClick={()=>{setDocumentPerson(c);window.requestAnimationFrame(()=>document.getElementById("person-documents")?.scrollIntoView({behavior:"smooth"}))}}>Documentos</button>{allowed('Contratos')&&(activeContractsByCustomer.get(c.id)||[]).length===1?<button type="button" className="primary" onClick={()=>openContract(activeContractsByCustomer.get(c.id)[0].id)}>Contrato</button>:allowed('Contratos')&&(activeContractsByCustomer.get(c.id)||[]).length>1?<details><summary>Contratos ({activeContractsByCustomer.get(c.id).length})</summary>{activeContractsByCustomer.get(c.id).map(k=><button key={k.id} type="button" className="secondary" onClick={()=>openContract(k.id)}>Contrato {k.id.slice(0,8)}</button>)}</details>:null}</div></td></tr>)}</tbody></table></div></section></>}
{page==='Aparelhos'&&<><section className="panel"><h2>Importar estoque da planilha</h2><p>Selecione a planilha CANOG (.xlsx), confira a prévia e confirme. IMEIs existentes não serão alterados.</p><input type="file" accept=".xlsx" onChange={e=>{setInventoryFile(e.target.files?.[0]||null);setInventoryPreview(null)}}/><div className="actions"><button type="button" className="secondary" disabled={!inventoryFile||inventoryBusy} onClick={()=>inventoryImport('preview')}>{inventoryBusy?'Aguarde...':'Conferir planilha'}</button>{inventoryPreview&&<button type="button" className="primary" disabled={inventoryBusy||inventoryPreview.ready===0} onClick={()=>{if(window.confirm('Importar '+inventoryPreview.ready+' aparelhos? Os registros existentes serão preservados.'))inventoryImport('confirm')}}>Confirmar importação ({inventoryPreview.ready})</button>}</div>{inventoryPreview&&<><p>Linhas: {inventoryPreview.total} · Prontas: {inventoryPreview.ready} · Ignoradas: {inventoryPreview.skipped}</p><div className="table-scroll"><table><thead><tr><th>Linha</th><th>Modelo</th><th>IMEI</th><th>Custo</th><th>Situação</th><th>Validação</th></tr></thead><tbody>{inventoryPreview.rows.map(r=><tr key={r.line}><td>{r.line}</td><td>{r.model} {r.capacity}</td><td>{r.imei}</td><td>{money(r.cost_cents)}</td><td>{statusPt(r.status)}</td><td>{r.errors.length?r.errors.join('; '):'Pronto'}</td></tr>)}</tbody></table></div></>}</section><section className="panel"><h2>Cadastrar aparelho</h2><form className="form-grid" onSubmit={submitDevice}>{field('Modelo','model')}{field('IMEI (15 dígitos)','imei')}{field('Custo em R$','cost','number')}<label>Valor de venda (R$)<input type="number" min={0} max={21474836.47} step="0.01" value={form.sale_price??''} onChange={e=>setForm({...form,sale_price:e.target.value})}/></label>{field('Capacidade','capacity')}{field('Cor','color')}<label>Status<select value={form.device_status||'available'} onChange={e=>setForm({...form,device_status:e.target.value})}>{deviceStatusOptions.map(k=><option key={k} value={k}>{statusPt(k)}</option>)}</select></label><label>Número de série (opcional)<input maxLength={120} value={form.serial_number??''} onChange={e=>setForm({...form,serial_number:e.target.value})}/></label><label>Saúde da bateria (%)<input type="number" min={0} max={100} step={1} value={form.battery_health??''} onChange={e=>setForm({...form,battery_health:e.target.value})}/></label><button className="primary">Salvar aparelho</button></form></section><section className="panel"><h2>Aparelhos ({devices.length})</h2><DeviceFilters devices={devices} filters={deviceFilters} setFilters={setDeviceFilters} statusPt={statusPt}/>{deviceSale&&<DeviceSaleForm key={deviceSale.id} device={deviceSale} req={req} onClose={()=>setDeviceSale(null)} onSaved={async()=>{setDeviceSale(null);setDeviceView(null);setDeviceEdit(null);setError('');setMessage('Venda registrada. Aparelho vendido com sucesso.');await refresh()}}/>}{deviceView&&<section className="panel" aria-label="Detalhes do aparelho"><h3>Detalhes — {deviceView.model}</h3><div className="form-grid">{[['Modelo',deviceView.model],['IMEI',deviceView.imei],['Capacidade',deviceView.capacity],['Cor',deviceView.color],['Número de série',deviceView.serial_number],['Bateria',deviceView.battery_health==null?'—':deviceView.battery_health+'%'],['Custo',money(deviceView.cost_cents)],['Valor de venda',optionalMoney(deviceView.sale_price_cents)],['Status',statusPt(deviceView.status)]].map(([label,value])=><div key={label}><strong>{label}</strong><p>{value||'—'}</p></div>)}</div><button type="button" className="secondary" onClick={()=>setDeviceView(null)}>Fechar</button></section>}{deviceEdit&&<form className="form-grid" onSubmit={async e=>{e.preventDefault();const body={sale_price_cents:priceToCents(deviceEdit.sale_price),serial_number:deviceEdit.serial_number.trim()||null,battery_health:deviceEdit.battery_health===''?null:Number(deviceEdit.battery_health)};if(deviceEdit.can_edit_full)Object.assign(body,{model:deviceEdit.model,imei:deviceEdit.imei.replace(/\s+/g,''),cost_cents:Math.round(Number(deviceEdit.cost)*100),color:deviceEdit.color,capacity:deviceEdit.capacity});const saved=await act(()=>req('/devices/'+deviceEdit.id,{method:'PATCH',body}));if(saved)setDeviceEdit(null)}}><h3>Editar aparelho — {deviceEdit.model}</h3>{!deviceEdit.can_edit_full&&<p>Dados contratuais protegidos. É possível corrigir número de série, bateria e valor de venda para consulta do estoque.</p>}{deviceEdit.can_edit_full&&[['Modelo','model'],['IMEI','imei'],['Custo em R$','cost'],['Capacidade','capacity'],['Cor','color']].map(([label,key])=><label key={key}>{label}<input required={['model','imei','cost'].includes(key)} type={key==='cost'?'number':'text'} min={key==='cost'?0:undefined} step={key==='cost'?'0.01':undefined} value={deviceEdit[key]} onChange={e=>setDeviceEdit({...deviceEdit,[key]:e.target.value})}/></label>)}<label>Valor de venda (R$)<input type="number" min={0} max={21474836.47} step="0.01" value={deviceEdit.sale_price} onChange={e=>setDeviceEdit({...deviceEdit,sale_price:e.target.value})}/></label><label>Número de série<input maxLength={120} value={deviceEdit.serial_number} onChange={e=>setDeviceEdit({...deviceEdit,serial_number:e.target.value})}/></label><label>Saúde da bateria (%)<input type="number" min={0} max={100} step={1} value={deviceEdit.battery_health} onChange={e=>setDeviceEdit({...deviceEdit,battery_health:e.target.value})}/></label><button className="primary">Salvar alterações</button><button type="button" className="secondary" onClick={()=>setDeviceEdit(null)}>Cancelar</button></form>}<div className="table-scroll"><table><thead><tr><th>Modelo</th><th>Cor</th><th>Bateria</th><th>Custo</th><th>Valor de venda</th><th>Status</th><th>Ações</th></tr></thead><tbody>{filterDevices(devices,deviceFilters).length===0&&<tr><td colSpan={7}>Nenhum aparelho corresponde aos filtros.</td></tr>}{filterDevices(devices,deviceFilters).map(d=><tr key={d.id}><td>{d.model} {d.capacity}</td><td>{d.color||"—"}</td><td>{d.battery_health==null?"—":d.battery_health+"%"}</td><td>{money(d.cost_cents)}</td><td>{optionalMoney(d.sale_price_cents)}</td><td>{d.can_toggle?<select aria-label={'Status de '+d.model} value={d.status} onChange={async e=>{const status=e.target.value;if(status!==d.status&&window.confirm('Alterar status de '+d.model+' para '+statusPt(status)+'?')){const done=await act(()=>req('/devices/'+d.id,{method:'PATCH',body:{status}}));if(done){setDeviceEdit(null);setDeviceView(null)}}}}>{deviceStatusOptions.map(k=><option key={k} value={k}>{statusPt(k)}</option>)}</select>:<span>{statusPt(d.status)}{d.status_source==='repair'&&<small style={{display:'block'}}>O.S. aberta</small>}{d.status_source==='contract'&&<small style={{display:'block'}}>Contrato vinculado</small>}</span>}</td><td><div style={{display:'flex',gap:6,alignItems:'center',flexWrap:'nowrap'}}>{d.status==='available'&&<button type="button" className="secondary canog-sale-small" style={{color:'var(--success-text,#059669)'}} onClick={()=>{setDeviceEdit(null);setDeviceView(null);setDeviceSale(d)}}>Vender</button>}<DeviceAction label="Visualizar aparelho" icon={Eye} color="#64748b" onClick={()=>{setDeviceEdit(null);setDeviceView(d)}}/><DeviceAction label="Editar aparelho" icon={Pencil} color="#2563eb" onClick={()=>{setDeviceView(null);setDeviceEdit({...d,cost:d.cost_cents/100,sale_price:d.sale_price_cents==null?'':d.sale_price_cents/100,color:d.color||'',capacity:d.capacity||'',serial_number:d.serial_number||'',battery_health:d.battery_health??''})}}/><DeviceAction label={d.can_delete?'Excluir aparelho':'Exclusão bloqueada'} icon={Trash2} color="#dc2626" disabled={!d.can_delete} onClick={async()=>{if(window.confirm('Excluir definitivamente '+d.model+'?')){const done=await act(()=>req('/devices/'+d.id,{method:'DELETE'}));if(done){setDeviceEdit(null);setDeviceView(null)}}}}/></div></td></tr>)}</tbody></table></div></section><DeviceSaleHistory req={req} refreshKey={overviewRefresh} onChanged={refresh}/></>}

{page === 'Simulador' && (() => {
  const modalidade = sim.mode === 'negotiated' ? 'tabelada' : 'negociada';
  const entrada = Number(sim.entry_cents || 0) / 100;
  const venda = Number(sim.price_cents || 0) / 100;
  const custo = Number(sim.cost_cents || 0) / 100;
  const troca = Number(sim.trade_in_cents || 0) / 100;
  const n = Math.max(1, Number(sim.count) || 1);
  const taxa = Number(sim.rate_pct) || 0;
  const parcelaFixa = Number(sim.negotiated_installment_cents || 0) / 100;
  const entradaTotal = entrada + troca;
   const parcelaDesejada = Math.max(0, Number(sim.parcela_desejada_cents || 0) / 100);
   const saldoParaSugestao = Math.max(0, venda - Math.min(venda, entradaTotal));
   const sugestao = (() => {
     if (modalidade !== 'negociada' || parcelaDesejada <= 0 || saldoParaSugestao <= 0) return null;
     const candidatos = [];
     for (let quantidade = 1; quantidade <= 18; quantidade++) {
       const taxaCalculada = (parcelaDesejada * quantidade / saldoParaSugestao - 1) * 100 / quantidade;
       if (taxaCalculada >= 0 && taxaCalculada <= 20) {
         const taxaArredondada = Math.round(taxaCalculada * 100) / 100;
         const parcelaResultante = saldoParaSugestao * (1 + taxaArredondada * quantidade / 100) / quantidade;
         candidatos.push({quantidade, taxa:taxaArredondada, parcela:parcelaResultante, distancia:Math.abs(taxaArredondada - taxa) + Math.abs(quantidade - n) * 0.15});
       }
     }
     candidatos.sort((a,b) => a.distancia - b.distancia);
     return candidatos[0] || null;
   })();

  const calculo = calcularNegociacao({
    custo,
    venda,
    entrada: entradaTotal,
    parcelas: n,
    juros: taxa,
    modalidade,
    parcelaFixa
  });

  const reais = valor => Number(valor || 0).toLocaleString(
    'pt-BR',
    {style: 'currency', currency: 'BRL'}
  );

  const atualizar = (campo, valor) => {
    setSim(anterior => ({...anterior, [campo]: valor}));
  };
  const limitar = (valor, min, max) => Math.min(max, Math.max(min, Number(valor) || 0));
  const definirEntradaPercentual = percentual => {
    const alvoCentavos = Math.round(Math.max(0, Number(sim.price_cents) || 0) * limitar(percentual, 0, 100) / 100);
    atualizar('entry_cents', Math.max(0, alvoCentavos - Math.max(0, Number(sim.trade_in_cents) || 0)));
  };
  const controle = (titulo, valor, min, max, passo, onChange, texto, desabilitado=false) => (
    <input className="sim-range" type="range" aria-label={titulo} aria-valuetext={texto}
      min={min} max={max} step={passo} value={limitar(valor,min,max)}
      disabled={desabilitado} onChange={e=>onChange(Number(e.target.value))}
      style={{'--sim-range-fill':((limitar(valor,min,max)-min)/(max-min)*100)+'%'}}/>
  );
  const atalhos = (valores, atual, onChange, sufixo, titulo) => (
    <div className="actions sim-shortcuts" aria-label={titulo}>
      {valores.map(v=><button type="button" key={v}
        className={Math.abs(atual-v)<0.01?'primary':'secondary'} aria-pressed={Math.abs(atual-v)<0.01}
        onClick={()=>onChange(v)}>{v}{sufixo}</button>)}
    </div>
  );

  const campoDinheiro = (titulo, campo) => (
    <label>
      {titulo}
      <input
        type="number"
        min="0"
        step="0.01"
        value={(Number(sim[campo]) || 0) / 100}
        onChange={e => atualizar(
          campo,
          Math.max(0,Math.round((Number(e.target.value)||0) * 100))
        )}
      />
    </label>
  );

  const indicador = (titulo, valor) => (
    <div className="stat" key={titulo}>
      <small>{titulo}</small>
      <strong>{valor}</strong>
    </div>
  );

  const percentualEntrada = venda > 0
    ? entradaTotal / venda * 100
    : 0;

  const entradaInvalida = entradaTotal > venda;
  const periodo = sim.periodo || 'Mensal';
  const unidadePeriodo = periodo === 'Mensal' ? 'meses' : periodo === 'Semanal' ? 'semanas' : 'dias';
  const rotuloJuros = periodo === 'Mensal' ? 'Juros mensais (%)' : periodo === 'Semanal' ? 'Juros semanais (%)' : 'Juros diários (%)';
  const diluicao = sim.diluicao || 1;
  const fluxoEntrada = calcularFluxoEntrada({custo, entradaDinheiro:entrada, troca,
    diluicao, parcelas:n, valorParcela:calculo.valorParcela});

     const transferirParaContrato = () => {
     if(entradaInvalida)return;
     const dinheiroCent = Math.round(Math.max(0, entrada) * 100);
     const trocaCent = Math.round(Math.max(0, troca) * 100);
     const parcelaCent = Math.round(Math.max(0, calculo.valorParcela) * 100);
     const qtd = Math.max(1, Math.min(18, Math.round(n)));
     setForm(anterior => ({...anterior,
       count: String(qtd), installment: (parcelaCent / 100).toFixed(2),
       entry: (dinheiroCent / 100).toFixed(2), trade: (trocaCent / 100).toFixed(2)
     }));
     setSimContractDraft({diluicao: Number(diluicao), periodo, modalidade,
       count:qtd, installment_cents:parcelaCent, entry_cents:dinheiroCent,
       trade_in_cents:trocaCent});
     setContractStatusFilter('todos');
     setError('');setMessage('Dados da simulação transferidos. Selecione cliente, fiador, aparelho e primeiro vencimento; confira os valores antes de salvar.');
     setPage('Contratos');setMenu(false);
   };

  return (
    <div className="canog-simulator">
      <section className="panel sim-overview">
        <div className="sim-overview-text">
          <h2>Simulador de Negociação</h2>
          <span>{sim.produto || 'Informe o produto'}</span>
        </div>
        <div className="sim-overview-values">
          <div><small>Parcela {periodo.toLowerCase()}</small><strong>{reais(calculo.valorParcela)}</strong></div>
          <div><small>Total previsto</small><strong>{reais(calculo.totalRecebido)}</strong></div>
        </div>
        <div className="actions sim-overview-actions">
          {allowed('Contratos')&&<button type="button" className="primary" disabled={entradaInvalida} onClick={transferirParaContrato}>Criar contrato</button>}
          <ProposalFolder disabled={entradaInvalida} proposal={{product:sim.produto,priceCents:sim.price_cents,cashEntryCents:sim.entry_cents,tradeInCents:sim.trade_in_cents,installmentCents:Math.round(calculo.valorParcela*100),count:n,period:periodo,entryParts:diluicao}}/>
        </div>
      </section>
      {entradaInvalida&&<p className="error" role="alert">A entrada em dinheiro e o aparelho de troca não podem superar o valor de venda. Corrija a entrada antes de gerar contrato ou proposta.</p>}
      <div className="sim-layout">
        <section className="panel sim-parameters">
          <h2><Calculator size={19}/> Parâmetros</h2>
          <div className="sim-section">
            <label>Tipo de venda</label>
            <div className="actions sim-choice">
              <button type="button" className={modalidade==='negociada'?'primary':'secondary'} aria-pressed={modalidade==='negociada'} onClick={()=>atualizar('mode','price')}>Negociada</button>
              <button type="button" className={modalidade==='tabelada'?'primary':'secondary'} aria-pressed={modalidade==='tabelada'} onClick={()=>atualizar('mode','negotiated')}>Tabelada</button>
            </div>
            <p className="sim-hint">{modalidade==='negociada'?'Ajuste o prazo e a taxa para negociar a parcela.':'Informe diretamente o valor fixo da parcela.'}</p>
            <label>Periodicidade</label>
            <div className="actions sim-choice">
              {['Mensal','Semanal','Diária'].map(v=><button key={v} type="button" className={periodo===v?'primary':'secondary'} aria-pressed={periodo===v} onClick={()=>atualizar('periodo',v)}>{v}</button>)}
            </div>
          </div>
          <div className="sim-section">
            <label>Nome do produto<input placeholder="Ex.: iPhone 13 128GB" value={sim.produto||''} onChange={e=>atualizar('produto',e.target.value)}/></label>
            <div className="sim-input-pair">
              {campoDinheiro('Custo (R$)','cost_cents')}
              {campoDinheiro('Venda (R$)','price_cents')}
            </div>
            {campoDinheiro('Aparelho recebido na troca (R$)','trade_in_cents')}
          </div>
          <div className="sim-section">
            <div className="sim-control-heading"><h3>Entrada total</h3><strong>{percentualEntrada.toFixed(1).replace('.',',')}%</strong></div>
            {controle('Percentual da entrada total',percentualEntrada,0,100,1,definirEntradaPercentual,percentualEntrada.toFixed(1)+'%',venda<=0||troca>venda)}
            <div className="sim-range-labels"><span>0%</span><span>35% sugerido</span><span>100%</span></div>
            {atalhos([20,35,50,70],percentualEntrada,definirEntradaPercentual,'%','Percentuais de entrada')}
            {campoDinheiro('Entrada em dinheiro (R$)','entry_cents')}
            <div className="sim-entry-summary"><span>Entrada total</span><b>{reais(entradaTotal)}</b></div>
            {troca>0&&<p className="sim-hint">A barra considera o valor da troca e ajusta apenas a entrada em dinheiro.</p>}
            <label>Entrada diluída</label>
            {atalhos([1,2,3],diluicao,v=>atualizar('diluicao',v),'x','Entrada diluída')}
          </div>
          <div className="sim-section">
            <div className="sim-control-heading"><h3>Parcelas</h3><strong>{n}x</strong></div>
            {controle('Quantidade de parcelas',n,1,18,1,v=>atualizar('count',v),n+' parcelas')}
            <div className="sim-range-labels"><span>1x</span><span>18x</span></div>
            {atalhos([1,3,6,9,12,15,18],n,v=>atualizar('count',v),'x','Quantidade de parcelas')}
            <label>Quantidade de parcelas<input type="number" min="1" max="18" step="1" value={n} onChange={e=>atualizar('count',Math.round(limitar(e.target.value,1,18)))}/></label>
            {modalidade==='negociada'&&<div className="sim-suggestion">
              {campoDinheiro('Valor da parcela desejado (R$)','parcela_desejada_cents')}
              <button type="button" className="primary" disabled={!sugestao||entradaInvalida} onClick={()=>{if(sugestao)setSim(anterior=>({...anterior,count:sugestao.quantidade,rate_pct:sugestao.taxa}))}}>Aplicar sugestão</button>
              {sugestao&&!entradaInvalida?<p role="status">Sugestão: <b>{sugestao.quantidade}x de {reais(sugestao.parcela)}</b> a {sugestao.taxa.toFixed(2)}% por período.</p>:parcelaDesejada>0?<p role="status">Nenhuma combinação de 1 a 18 parcelas com juros de 0% a 20% encontrada. Revise os valores.</p>:null}
            </div>}
          </div>
          <div className="sim-section">
            {modalidade==='negociada'?<>
              <div className="sim-control-heading"><h3>{rotuloJuros.replace(' (%)','')}</h3><strong>{taxa.toLocaleString('pt-BR',{maximumFractionDigits:2})}%</strong></div>
              {controle(rotuloJuros,taxa,0,20,0.1,v=>atualizar('rate_pct',v),taxa+'%')}
              <div className="sim-range-labels"><span>0%</span><span>20%</span></div>
              {atalhos([3,5,8,10,12],taxa,v=>atualizar('rate_pct',v),'%','Taxas rápidas')}
              <label>{rotuloJuros}<input type="number" min="0" max="100" step="0.01" value={sim.rate_pct} onChange={e=>atualizar('rate_pct',limitar(e.target.value,0,100))}/></label>
              <p className="sim-hint">Ajuste rápido de 0% a 20%. Para outras taxas (até 100%), use o campo numérico. A taxa é por período, sem conversão automática.</p>
            </>:campoDinheiro('Valor fixo da parcela (R$)','negotiated_installment_cents')}
          </div>
        </section>

        <div className="sim-results">
          <div className="sim-key-metrics">
            {indicador('Capital a recuperar após o ato',reais(fluxoEntrada.capitalInicial))}
            {indicador('Lucro bruto projetado',reais(calculo.lucroBruto))}
            {indicador('Payback estimado',fluxoEntrada.payback===null?'Não recuperado':fluxoEntrada.payback.toFixed(1).replace('.',',')+' '+unidadePeriodo)}
          </div>
          <section className="panel">
            <h2>Detalhes da operação</h2>
            <div className="sim-result-parcel"><div><small>Valor da parcela</small><strong>{reais(calculo.valorParcela)}</strong></div><div>{n}x · {periodo}</div></div>
            <div className="sim-details-grid">
              {indicador('Saldo financiado',reais(calculo.saldo))}
              {indicador('Total de juros',reais(calculo.totalJuros))}
              {indicador('Margem bruta',calculo.margem.toFixed(1).replace('.',',')+'%')}
              {indicador('ROI projetado',fluxoEntrada.capitalInicial>0?(calculo.lucroBruto/fluxoEntrada.capitalInicial*100).toFixed(1).replace('.',',')+'%':'N/A')}
            </div>
            {modalidade==='tabelada'&&<p>Taxa implícita por período: <b>{calculo.jurosImplicitos.toFixed(2)}%</b></p>}
            <h3>Recuperação do capital</h3>
            <p className="sim-hint">{fluxoEntrada.payback===null?'O custo não é recuperado dentro do cronograma simulado.':fluxoEntrada.payback===0?'Custo recuperado no ato da negociação.':`Recuperação estimada no período ${Math.ceil(fluxoEntrada.payback)} (${fluxoEntrada.payback.toFixed(1)} ${unidadePeriodo}).`}</p>
            <div className="sim-recovery-chart" aria-label="Recuperação acumulada do custo por período">
              {fluxoEntrada.fluxo.map(item=><div className="sim-recovery-column" key={item.periodo} title={`Período ${item.periodo}: ${reais(item.recuperado)} do custo recuperados`}>
                <div className={'sim-recovery-bar'+(item.acumulado>=custo?' recovered':'')} style={{height:`${custo>0? Math.max(2,item.recuperado/custo*118):118}px`}}/>
                <small>{item.periodo}</small>
              </div>)}
            </div>
            <div className="sim-chart-legend"><span><i/> Capital em recuperação</span><span><i className="recovered"/> Custo recuperado</span></div>
          </section>

          <section className="panel">
            <details className="sim-schedule">
              <summary>Cronograma de recebimentos</summary>
              <p>O aparelho recebido na troca é considerado no ato pelo valor informado. A entrada em dinheiro é dividida em {diluicao}x: a primeira parte no ato e as demais nos primeiros vencimentos.</p>
              <div className="table-scroll"><table><thead><tr><th>Momento</th><th>Entrada em dinheiro</th><th>Parcela normal</th><th>Recebimento econômico acumulado</th></tr></thead><tbody>
                <tr><td>No ato</td><td>{reais(fluxoEntrada.entradas[0])}</td><td>—</td><td>{reais(fluxoEntrada.recebimentoInicial)}</td></tr>
                {fluxoEntrada.fluxo.map(item=><tr key={item.periodo}><td>Período {item.periodo}</td><td>{reais(item.entrada)}</td><td>{reais(item.parcela)}</td><td>{reais(item.acumulado)}</td></tr>)}
              </tbody></table></div>
            </details>
            <p className="sim-hint">Simulação ilustrativa de juros simples. A diluição altera o momento dos recebimentos, não o valor total da entrada, os juros ou as parcelas normais. O ROI utiliza o capital a recuperar após o ato; o aparelho de troca é tratado como valor econômico, não como dinheiro em caixa. Não considera inadimplência, despesas, impostos ou desvalorização. O cronograma não é automaticamente transferido para contratos.</p>
          </section>
        </div>
      </div>
    </div>
  );
})()}
{page==='Contratos'&&<><section className="panel"><h2>Nova negociação / rascunho</h2>{simContractDraft&&<div role="status" style={{padding:12,border:'1px solid var(--chart-border)',borderRadius:8,marginBottom:12}}><b>Dados importados do simulador</b><p>{simContractDraft.count}x de {money(simContractDraft.installment_cents)} · Entrada em dinheiro {money(simContractDraft.entry_cents)} · Troca {money(simContractDraft.trade_in_cents)} · Entrada diluída {simContractDraft.diluicao}x · Periodicidade {simContractDraft.periodo}.</p>{simContractDraft.diluicao>1?<p className="error">Atenção: o cadastro atual ainda não registra os vencimentos da entrada diluída. O salvamento fica bloqueado para 2x e 3x até a integração do backend, evitando cobranças duplicadas ou antecipadas.</p>:simContractDraft.periodo!=='Mensal'?<p>Confira a periodicidade: o cadastro de contratos atual não recebe esse parâmetro da simulação.</p>:<p>Confira cliente, fiador, aparelho e data do primeiro vencimento antes de salvar.</p>}<button type="button" className="secondary" onClick={()=>{setSimContractDraft(null);setMessage('');setError('')}}>Desvincular simulação</button></div>}<form className="form-grid" onSubmit={submitContract}>{sel('Cliente','customer_id',clientOptions)}{sel('Fiador','guarantor_id',guarantorOptions.filter(c=>c.id!==form.customer_id&&!c.guarantor_busy))}{sel('Aparelho','device_id',devices.filter(d=>d.status==='available'))}{field('Quantidade de parcelas','count','number')}{field('Valor da parcela (R$)','installment','number')}{field('Entrada em dinheiro (R$)','entry','number')}{field('Entrada em aparelho (R$)','trade','number')}{field('Valor residual (R$)','residual','number')}{field('Primeiro vencimento','due','date')}<button className="primary">Salvar rascunho</button></form></section><section className="panel"><h2>Contratos ({contracts.filter(c=>contractStatusFilter==='todos'||c.status===contractStatusFilter).length})</h2><div className="actions" style={{alignItems:'center',flexWrap:'wrap'}}><label>Situação <select value={contractStatusFilter} onChange={e=>setContractStatusFilter(e.target.value)}><option value="todos">Todos os contratos</option><option value="active">Ativos</option><option value="draft">Rascunhos</option><option value="closed">Encerrados</option><option value="cancelled">Cancelados</option></select></label><button type="button" className="secondary" onClick={()=>setContractStatusFilter('todos')}>Limpar filtro</button>{allowed('Dashboard')&&<button type="button" className="secondary" onClick={()=>setPage('Dashboard')}>← Voltar ao Dashboard</button>}</div>{legalStatus&&<div className="error" role="status"><b>Diagnóstico contratual {legalStatus.id.slice(0,8)}</b><p>Revisão jurídica obrigatória. Este diagnóstico não autoriza assinatura.</p><p>Campos obrigatórios ausentes: {legalStatus.missing_contract_data?.join(', ')||'nenhum'}</p><p>Marcadores não resolvidos: {legalStatus.unresolved_tokens?.join(', ')||'nenhum'}</p><p>Campos genéricos no modelo: {legalStatus.legacy_placeholders?.length||0}</p></div>}{legalContract&&<section className="panel"><h3>Dados complementares do contrato {legalContract.slice(0,8)}</h3><p>Preencha somente com informações conferidas. O documento gerado exige revisão jurídica antes da assinatura.</p><form className="form-grid" onSubmit={e=>{e.preventDefault();act(async()=>{const saved=await req('/contracts/'+legalContract+'/legal-details',{method:'PUT',body:{...legalForm,activation_fee_cents:Math.round(Number(legalForm.activation_fee||0)*100)}});setLegalContract('');setLegalForm({});return saved})}}>{[['CEP do cliente','customer_postal_code','text'],['Estado civil do cliente','customer_marital_status','text'],['Profissão do cliente','customer_occupation','text'],['CEP do fiador','guarantor_postal_code','text'],['Instagram do cliente (opcional)','customer_instagram','text'],['Instagram do fiador (opcional)','guarantor_instagram','text'],['Estado civil do fiador (opcional)','guarantor_marital_status','text'],['Condição do aparelho (opcional: Novo ou Seminovo)','device_condition','text'],['Forma de pagamento da entrada (opcional)','entry_payment_method','text'],['Taxa de ativação (R$)','activation_fee','number'],['Data do contrato','contract_date','date'],['Data de término','contract_end_date','date'],['Data da vistoria','inspection_date','date']].map(([label,key,type])=><label key={key}>{label}<input required={!['customer_instagram','guarantor_instagram','guarantor_marital_status','device_condition','entry_payment_method'].includes(key)} type={type} min={type==='number'?'0':undefined} step={type==='number'?'0.01':undefined} value={legalForm[key]||''} onChange={e=>setLegalForm({...legalForm,[key]:e.target.value})}/></label>)}<button className="primary">Salvar dados jurídicos</button><button type="button" className="secondary" onClick={()=>setLegalContract('')}>Cancelar</button></form></section>}{inspectionContract&&<section className="panel"><h3>Vistoria digital — contrato {inspectionContract.slice(0,8)}</h3><p>Registre o estado real do aparelho. Este registro não substitui as assinaturas exigidas no Anexo I.</p><form onSubmit={e=>{e.preventDefault();act(async()=>{await req('/contracts/'+inspectionContract+'/inspection',{method:'PUT',body:{checks:inspection.checks,observations:inspection.observations,accessories:inspection.accessories}});setInspectionContract('')})}}><div className="form-grid">{inspectionFields.map(([key,label])=><label key={key}>{label}<select required value={inspection.checks?.[key]||''} onChange={e=>setInspection({...inspection,checks:{...inspection.checks,[key]:e.target.value}})}><option value="">Selecione</option><option value="ok">Conforme</option><option value="issue">Com problema</option><option value="not_tested">Não testado</option></select></label>)}</div><label>Acessórios entregues<input maxLength={500} value={inspection.accessories||''} onChange={e=>setInspection({...inspection,accessories:e.target.value})}/></label><label>Observações e problemas<textarea maxLength={4000} value={inspection.observations||''} onChange={e=>setInspection({...inspection,observations:e.target.value})}/></label><div className="actions"><button className="primary">Salvar vistoria</button><button type="button" className="secondary" onClick={()=>setInspectionContract('')}>Cancelar</button></div></form></section>}{contracts.filter(c=>contractStatusFilter==='todos'||c.status===contractStatusFilter).map(c=><div className="record" key={c.id}><button type="button" className="secondary" style={{display:'block',width:'100%',textAlign:'left',padding:12,marginBottom:10}} onClick={()=>openEditableContract(c.id)}><b>Contrato {c.id.slice(0,8)} ↗</b><span style={{display:'block',marginTop:5}}>{customers.find(x=>x.id===c.customer_id)?.name||'Cliente'} · {statusPt(c.status)} · {c.installments_count}x {money(c.installment_cents)}</span></button><div className="actions"><button className="secondary" onClick={async()=>{setLegalStatus(null);try{const x=await req('/contracts/'+c.id+'/legal-readiness');setLegalStatus({id:c.id,...x})}catch(e){setError(e.message)}}}>Verificar contrato</button><button className="secondary" onClick={()=>download('/contracts/'+c.id+'/pdf','contrato-canog-'+c.id+'.pdf')}>Gerar contrato</button><button className="secondary" onClick={()=>openInspection(c.id)}>Vistoria digital</button>{allowed('Documentos')&&<ContractDocumentButton issues={c.document_issues} categories={kinds} onOpen={()=>{setDocumentSearch('');getDocs(c.id);setPage('Documentos')}}/>}</div></div>)}</section></>}
{page==='Cobranças'&&<section className="panel"><h2>Central de Cobranças</h2><p>Parcelas vencidas de contratos ativos, agrupadas por cliente. Confira o histórico antes de entrar em contato. Nenhuma mensagem é enviada automaticamente.</p><div className="stats"><div className="stat"><small>Clientes com atraso</small><strong>{collectionRows.length}</strong></div><div className="stat"><small>Valor registrado em atraso</small><strong>{money(collectionAmount)}</strong></div></div><div className="form-grid"><label>Buscar cliente, telefone ou contrato<input value={collectionSearch} onChange={e=>setCollectionSearch(e.target.value)} placeholder="Nome, telefone ou contrato"/></label><label>Ordenar por<select value={collectionOrder} onChange={e=>setCollectionOrder(e.target.value)}><option value="dias">Maior atraso</option><option value="valor">Maior valor</option><option value="nome">Nome do cliente</option></select></label><button type="button" className="secondary" onClick={()=>{setCollectionSearch('');setCollectionOrder('dias')}}>Limpar filtros</button></div>{collectionRows.length===0?<p>Nenhuma cobrança encontrada para os filtros atuais.</p>:collectionRows.map(g=><div className="record" key={g.key} style={{alignItems:'flex-start',gap:16}}><div style={{flex:'1 1 280px',minWidth:0}}><b>{g.customer?.name||'Cliente não identificado'}</b><span>Telefone: {g.customer?.phone||'Não cadastrado'} · {g.items.length} parcela(s) vencida(s) · {g.days} dia(s) de atraso</span><span>Valor registrado em aberto: <b>{money(g.amount)}</b></span><div style={{marginTop:8}}>{g.items.slice().sort((a,b)=>String(a.due_at).localeCompare(String(b.due_at))).map(p=><small key={p.id} style={{display:'block',marginBottom:5}}>Contrato {p.contract_id.slice(0,8)} · Parcela {p.number} · {dateOnly(p.due_at).split('-').reverse().join('/')} · {money(p.open_cents??p.remaining_cents??p.balance_cents??p.amount_cents)}</small>)}</div></div><div className="actions" style={{flexWrap:'wrap'}}><button type="button" className="primary" onClick={()=>collectionWhatsapp(g)}>Cobrar pelo WhatsApp</button><button type="button" className="secondary" onClick={()=>beginCollectionRecord(g)}>Registrar cobrança</button>{allowed('Contratos')&&[...g.contracts].map(id=><button type="button" className="secondary" key={id} onClick={()=>openContract(id)}>Contrato {id.slice(0,8)}</button>)}</div></div>)}<div style={{marginTop:22}}><h2>Histórico de cobranças</h2><p>Registros salvos no sistema. Abrir o WhatsApp não registra automaticamente um envio.</p>{collectionHistory.length===0?<p>Nenhuma cobrança registrada até o momento.</p>:<div className="table-scroll"><table><thead><tr><th>Data</th><th>Cliente</th><th>Contrato</th><th>Canal</th><th>Resultado</th><th>Próximo retorno</th><th>Observações</th></tr></thead><tbody>{collectionHistory.filter(h=>!collectionSearch.trim()||[customersById.get(h.customer_id)?.name,h.contract_id].some(v=>String(v||'').toLocaleLowerCase('pt-BR').includes(collectionSearch.trim().toLocaleLowerCase('pt-BR')))).map(h=><tr key={h.id}><td>{new Date(h.created_at).toLocaleString('pt-BR')}</td><td>{customersById.get(h.customer_id)?.name||'Cliente'}</td><td>{h.contract_id?(allowed('Contratos')?<button type="button" className="secondary" onClick={()=>openContract(h.contract_id)}>{h.contract_id.slice(0,8)}</button>:h.contract_id.slice(0,8)):'—'}</td><td>{channelNames[h.channel]||h.channel}</td><td>{outcomeNames[h.outcome]||h.outcome}</td><td>{h.follow_up_date?dateOnly(h.follow_up_date).split('-').reverse().join('/'):'—'}</td><td style={{whiteSpace:'pre-wrap',minWidth:160}}>{h.notes||'—'}</td></tr>)}</tbody></table></div>}</div>{historyCustomer&&<section className="panel" style={{marginTop:20}}><h3>Registrar cobrança — {customersById.get(historyCustomer)?.name||'Cliente'}</h3><form onSubmit={saveCollectionRecord}><div className="form-grid"><label>Contrato<select value={historyForm.contract_id} onChange={e=>setHistoryForm({...historyForm,contract_id:e.target.value})}><option value="">Sem contrato específico</option>{contracts.filter(c=>c.customer_id===historyCustomer).map(c=><option key={c.id} value={c.id}>{c.id.slice(0,8)}</option>)}</select></label><label>Canal<select value={historyForm.channel} onChange={e=>setHistoryForm({...historyForm,channel:e.target.value})}><option value="whatsapp">WhatsApp</option><option value="phone">Ligação</option><option value="other">Outro</option></select></label><label>Resultado<select value={historyForm.outcome} onChange={e=>setHistoryForm({...historyForm,outcome:e.target.value})}><option value="no_reply">Sem resposta</option><option value="promise">Promessa de pagamento</option><option value="negotiation">Negociação</option><option value="payment_reported">Pagamento informado</option><option value="contacted">Contato realizado</option><option value="other">Outro</option></select></label><label>Próximo retorno (opcional)<input type="date" value={historyForm.follow_up_date} onChange={e=>setHistoryForm({...historyForm,follow_up_date:e.target.value})}/></label></div><label>Observações<textarea maxLength={2000} value={historyForm.notes} onChange={e=>setHistoryForm({...historyForm,notes:e.target.value})} placeholder="Registre o que aconteceu no contato"/></label><div className="actions"><button type="submit" className="primary" disabled={historySaving}>{historySaving?'Salvando...':'Salvar no histórico'}</button><button type="button" className="secondary" onClick={()=>setHistoryCustomer('')}>Cancelar</button></div></form></section>}</section>}
{page==='Financeiro'&&<><section className="panel"><h2>Parcelas</h2><div className="actions">{allowed('Dashboard')&&<button type="button" className="secondary" onClick={()=>setPage('Dashboard')}>← Voltar ao Dashboard</button>}</div>{financeProofOnly&&<p>Exibindo somente comprovantes enviados e aguardando conferência.</p>}<div className="form-grid"><label>Buscar cliente ou contrato<input value={financeSearch} onChange={e=>setFinanceSearch(e.target.value)} placeholder="Nome, contrato ou parcela"/></label><label>Situação<select value={financeStatus} onChange={e=>{setFinanceStatus(e.target.value);setFinanceProofOnly(false)}}><option value="todos">Todas</option><option value="pending">Pendente</option><option value="overdue">Em atraso</option><option value="paid">Pago</option><option value="review">Em análise</option><option value="partial">Parcialmente pago</option></select></label><label>Mês de vencimento<input type="month" value={financeMonth} onChange={e=>setFinanceMonth(e.target.value)}/></label><button type="button" className="secondary" onClick={()=>{setFinanceSearch('');setFinanceStatus('todos');setFinanceMonth('');setFinanceProofOnly(false)}}>Limpar filtros</button></div><p><b>{financeRows.length}</b> parcelas encontradas · Total nominal filtrado: <b>{money(financeTotal)}</b></p><div className="table-scroll"><table><thead><tr><th>Contrato</th><th>Parcela</th><th>Vencimento</th><th>Valor</th><th>Situação</th><th>Ação</th></tr></thead><tbody>{financeRows.map(p=><tr key={p.id}><td>{allowed('Contratos')?<button type="button" className="secondary" title="Abrir detalhes do contrato" onClick={()=>openContract(p.contract_id)}>{p.contract_id.slice(0,8)}</button>:<span>{p.contract_id.slice(0,8)}</span>}<small style={{display:"block"}}>{contractCustomer(p)}</small></td><td>{p.number}</td><td>{p.due_at.slice(0,10)}</td><td>{money(p.amount_cents)}</td><td>{statusPt(currentStatus(p))}{p.proof_id&&<button className="secondary" onClick={()=>download('/documents/'+p.proof_id+'/download','comprovante')}>Ver comprovante</button>}</td><td>{p.status==='pending'&&<button className="primary" onClick={()=>{if(window.confirm('Você verificou o crédito na conta bancária? Confirmar baixa manual sem comprovante?'))act(()=>req('/installments/'+p.id+'/confirm',{method:'POST'}))}}>Confirmar recebimento manual</button>}{p.status==='review'&&<><button className="primary" onClick={()=>{if(window.confirm('Você conferiu o comprovante E confirmou o crédito na conta bancária?'))act(()=>req('/installments/'+p.id+'/approve-proof',{method:'POST'}))}}>Aprovar comprovante e quitar</button><button className="secondary" onClick={()=>{const reason=window.prompt('Motivo da rejeição do comprovante:');if(reason?.length>=8)act(()=>req('/installments/'+p.id+'/reject-proof',{method:'POST',body:{reason}}))}}>Rejeitar comprovante</button></>}{p.status==='paid'&&<button className="secondary" onClick={()=>{const reason=window.prompt('Motivo do estorno (mínimo 8 caracteres):');if(reason?.length>=8)act(()=>req('/installments/'+p.id+'/reverse',{method:'POST',body:{reason}}))}}>Estornar baixa</button>}</td></tr>)}</tbody></table></div></section>{!financeProofOnly&&<DeviceSaleFinance req={req} refreshKey={overviewRefresh} onChanged={refresh}/>}</>}
{page==='Detalhes do contrato'&&<section className="panel"><div className="actions"><button type="button" className="secondary" onClick={()=>setPage(detailReturnPage)}>← Voltar</button></div>{!selectedContract?<p>Contrato não encontrado.</p>:<><h2>Contrato {selectedContract.id.slice(0,8)}</h2><p>Situação: <b>{statusPt(selectedContract.status)}</b></p>{selectedContract.status==='draft'&&<div className="actions"><button type="button" className="secondary" onClick={async()=>{if(!window.confirm('Cancelar somente se esta negociação não foi concluída e o aparelho está de volta à loja. O histórico será preservado. Continuar?'))return;const reason=window.prompt('Motivo do cancelamento (mínimo 8 caracteres):');if(!reason||reason.trim().length<8)return;const result=await act(()=>req('/contracts/'+selectedContract.id+'/cancel-draft',{method:'POST',body:{reason:reason.trim()}}));if(result)setEditContractForm(null)}}>Cancelar rascunho</button></div>}{!['draft','active'].includes(selectedContract.status)&&<p>Contrato encerrado: disponível para consulta.</p>}{editContractForm&&<form onSubmit={saveEditableContract}><h3>Cliente, fiador e aparelho</h3><div className="form-grid">{[['Cliente','customer_id',clientOptions],['Fiador','guarantor_id',guarantorOptions.filter(c=>c.id!==editContractForm.customer_id&&(!c.guarantor_busy||c.id===selectedContract.guarantor_id))],['Aparelho','device_id',devices.filter(d=>d.id===selectedContract.device_id||d.status==='available')]].map(([label,key,options])=><label key={key}>{label}<select disabled={!['draft','active'].includes(selectedContract.status)} value={editContractForm[key]||''} onChange={e=>setEditContractForm({...editContractForm,[key]:e.target.value})}><option value="">Selecione</option>{options.map(o=><option key={o.id} value={o.id}>{o.name||`${o.model} — ${o.imei}`}</option>)}</select></label>)}</div><p>Para corrigir nome, CPF, telefone ou endereço, utilize o cadastro em Clientes e fiadores. Essas alterações são compartilhadas com outros contratos.</p><h3>Condições do contrato</h3><div className="form-grid">{[['Parcelas','installments_count','number'],['Valor da parcela (R$)','installment','number'],['Entrada em dinheiro (R$)','entry','number'],['Entrada em aparelho (R$)','trade','number'],['Valor residual (R$)','residual','number'],['Primeiro vencimento','first_due','date']].map(([label,key,type])=><label key={key}>{label}<input disabled={!['draft','active'].includes(selectedContract.status)} type={type} min={type==='number'?'0':undefined} step={type==='number'?'0.01':undefined} value={editContractForm[key]||''} onChange={e=>setEditContractForm({...editContractForm,[key]:e.target.value})}/></label>)}</div><h3>Informações jurídicas</h3>{editLegalForm?<div className="form-grid">{[['CEP do cliente','customer_postal_code','text'],['Estado civil do cliente','customer_marital_status','text'],['Profissão do cliente','customer_occupation','text'],['CEP do fiador','guarantor_postal_code','text'],['Instagram do cliente (opcional)','customer_instagram','text'],['Instagram do fiador (opcional)','guarantor_instagram','text'],['Estado civil do fiador (opcional)','guarantor_marital_status','text'],['Condição do aparelho (opcional: Novo ou Seminovo)','device_condition','text'],['Forma de pagamento da entrada (opcional)','entry_payment_method','text'],['Taxa de ativação (R$)','activation_fee','number'],['Data do contrato','contract_date','date'],['Data de término','contract_end_date','date'],['Data da vistoria','inspection_date','date']].map(([label,key,type])=><label key={key}>{label}<input disabled={!['draft','active'].includes(selectedContract.status)} type={type} min={type==='number'?'0':undefined} step={type==='number'?'0.01':undefined} value={editLegalForm[key]||''} onChange={e=>setEditLegalForm({...editLegalForm,[key]:e.target.value})}/></label>)}</div>:<p>Dados jurídicos não carregados. Atualize a página e tente novamente.</p>}{['draft','active'].includes(selectedContract.status)&&<div className="actions"><button className="primary" type="submit">Salvar alterações</button></div>}</form>}<h3>Parcelas vinculadas</h3><div className="table-scroll"><table><thead><tr><th>Nº</th><th>Vencimento</th><th>Valor</th><th>Situação</th></tr></thead><tbody>{installments.filter(p=>p.contract_id===selectedContract.id).sort((a,b)=>a.number-b.number).map(p=><tr key={p.id}><td>{p.number}</td><td>{dateOnly(p.due_at)}</td><td>{money(p.amount_cents)}</td><td>{statusPt(currentStatus(p))}</td></tr>)}</tbody></table></div></>}</section>}
{page==='Documentos'&&<section className="panel"><h2>Documentação contratual</h2>
<div className="form-grid">
 <label>Buscar pelo nome do cliente<input type="search" value={documentSearch} onChange={e=>changeDocumentSearch(e.target.value)} placeholder="Digite o nome do cliente" autoComplete="off"/></label>
 <label>Selecionar contrato<select value={selected} onChange={e=>getDocs(e.target.value)} disabled={!documentContracts.length}><option value=''>{documentContracts.length?'Selecione':'Nenhum contrato encontrado'}</option>{documentContracts.map(c=><option key={c.id} value={c.id}>{customerNameForContract(c)} — {c.id.slice(0,8)} ({statusPt(c.status)})</option>)}</select></label>
</div>
{documentSearch.trim()&&<p role="status" style={{margin:'8px 0 14px'}}>{documentContracts.length===0?'Nenhum contrato encontrado para esse nome.':documentContracts.length===1?'1 contrato encontrado. Selecione o contrato para exibir os documentos.':documentContracts.length+' contratos encontrados. Selecione o contrato para exibir os documentos.'}</p>}
{selected&&<><form key={selected} className="form-grid" onSubmit={upload}><label>Categoria<select name="kind" key={selected}>{kinds.filter(([k])=>k==='signed_contract'||contracts.find(c=>c.id===selected)?.status==='draft').map(([k,l])=><option key={k} value={k}>{l}{k==='signed_contract'?' (opcional)':''}</option>)}</select></label><label>Arquivo<input name="file" type="file" required accept="image/*,.pdf,video/mp4,video/quicktime"/></label><button className="primary">Enviar documento</button></form><DocumentWorkspace key={selected} documents={docs.filter(d=>d.kind!=='guarantor_video')} categories={kinds} optionalKinds={['signed_contract']} req={req} pathFor={d=>'/documents/'+d.id+'/download'} download={download} loading={docListLoading} revision={docRevision} onApprove={async d=>{const id=selected;setError('');setMessage('');await req('/documents/'+d.id+'/review',{method:'PATCH',body:{status:'approved'}});if(docRequest.current.id===id)await getDocs(id);setMessage('Documento aprovado.');await refresh()}}/></>}</section>}
{page==='Relatórios'&&<><section className="panel"><h2>Relatório financeiro — locações</h2><p>Recebimentos, valores a receber e parcelas em atraso são apurados no banco de dados. A margem líquida depende de despesas e conciliação.</p><div className="stats"><div className="stat"><small>Recebido</small><strong>{money(dash.received_cents)}</strong></div><div className="stat"><small>A receber</small><strong>{money(dash.outstanding_cents)}</strong></div><div className="stat"><small>Vencidas</small><strong>{dash.overdue_count||0}</strong></div></div><button className="secondary" onClick={async()=>{try{setDueAlerts(await req('/reports/upcoming-due?days=7'))}catch(e){setError(e.message)}}}>Consultar alertas dos próximos 7 dias</button>{dueAlerts&&<div><h3>Próximos vencimentos: {dueAlerts.upcoming.length} — {money(dueAlerts.upcoming_total_cents)}</h3><h3>Em atraso: {dueAlerts.overdue.length} — {money(dueAlerts.overdue_total_cents)}</h3><div className="table-scroll"><table><thead><tr><th>Contrato</th><th>Parcela</th><th>Vencimento</th><th>Valor</th><th>Grupo</th></tr></thead><tbody>{[...dueAlerts.overdue.map(x=>({...x,group:'Atrasada'})),...dueAlerts.upcoming.map(x=>({...x,group:'A vencer'}))].map(x=><tr key={x.installment_id}><td>{x.contract_id.slice(0,8)}</td><td>{x.number}</td><td>{x.due_date}</td><td>{money(x.amount_cents)}</td><td>{x.group}</td></tr>)}</tbody></table></div></div>}<button className="secondary" onClick={async()=>{try{const data=await req('/reports/financial');setMessage('Investido em aparelhos locados: '+money(data.invested_cents)+' | Em atraso: '+money(data.overdue_cents))}catch(e){setError(e.message)}}}>Consultar resumo detalhado</button></section><DeviceSalesReport req={req} refreshKey={overviewRefresh}/></>}{page==='Configurações'&&<TechnicalReset req={req}/>}{page==='Configurações'&&<section className="panel"><h2>PIX da loja</h2><form className="form-grid" onSubmit={e=>{e.preventDefault();act(()=>req('/settings',{method:'PUT',body:settings}))}}><label>Chave PIX<input value={settings.pix_key||''} onChange={e=>setSettings({...settings,pix_key:e.target.value})}/></label><label>Nome do recebedor<input value={settings.pix_name||''} onChange={e=>setSettings({...settings,pix_name:e.target.value})}/></label><label>Participação do sócio (%)<input type="number" value={settings.partner_share_pct??20} onChange={e=>setSettings({...settings,partner_share_pct:Number(e.target.value)})}/></label><button className="primary">Salvar configurações</button></form><h3>QR Code PIX</h3><input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{const fd=new FormData();fd.append('file',e.target.files[0]);act(()=>req('/settings/pix-qr',{method:'POST',body:fd,formData:true}))}}/><h3>Habilitar acesso ao portal do cliente</h3><form className="form-grid" onSubmit={e=>{e.preventDefault();act(()=>req('/portal/access',{method:'POST',body:{customer_id:form.portal_customer,password:form.portal_password}}))}}>{sel('Cliente','portal_customer',customers)}{field('Senha inicial (mínimo 10 caracteres)','portal_password','password')}<button className="primary">Criar / redefinir acesso</button></form><button className="secondary" onClick={()=>{setPortal(true);setError('')}}>Abrir portal do cliente</button></section>}
</>}
</div></main></div>}
createRoot(document.getElementById('root')).render(<App/>);
