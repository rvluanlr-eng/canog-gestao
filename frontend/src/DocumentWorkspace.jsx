import React,{useEffect,useRef,useState} from 'react';
import {FileText,Download,ExternalLink,Eye,Check,ChevronLeft,ChevronRight,Plus,Minus,X,RefreshCw} from 'lucide-react';
import pdfWorker from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?url';
import './DocumentWorkspace.css';

const safeTypes=new Set(['image/jpeg','image/png','image/webp','application/pdf','video/mp4','video/quicktime']);
const statusLabel=status=>status==='archived'?'Arquivado':status==='approved'?'Aprovado':status==='rejected'?'Rejeitado':'Pendente de aprovação';

function PdfPage({pdf,page,zoom=1,onError}){
 const host=useRef(null),canvas=useRef(null);
 const [width,setWidth]=useState(0);
 useEffect(()=>{
  const element=host.current;
  if(!element)return;
  const measure=()=>setWidth(Math.max(1,Math.floor(element.clientWidth)));
  measure();
  if(typeof ResizeObserver==='undefined'){window.addEventListener('resize',measure);return()=>window.removeEventListener('resize',measure)}
  const observer=new ResizeObserver(measure);observer.observe(element);return()=>observer.disconnect();
 },[]);
 useEffect(()=>{
  if(!pdf||!width||!canvas.current)return;
  let alive=true,task=null;
  const element=canvas.current;
  (async()=>{
   try{
    const p=await pdf.getPage(page);
    if(!alive)return;
    const base=p.getViewport({scale:1});
    const ratio=Math.min(window.devicePixelRatio||1,2);
    const scale=Math.min(width*zoom*ratio/base.width,2600/Math.max(base.width,base.height));
    const viewport=p.getViewport({scale});
    element.width=Math.max(1,Math.ceil(viewport.width));element.height=Math.max(1,Math.ceil(viewport.height));
    task=p.render({canvasContext:element.getContext('2d'),viewport});
    await task.promise;
   }catch(e){if(alive&&e?.name!=='RenderingCancelledException')onError?.()}
  })();
  return()=>{alive=false;try{task?.cancel()}catch{}};
 },[pdf,page,width,zoom]);
 return <div className="canog-doc-pdf-host" ref={host}><canvas ref={canvas} aria-label={'Página '+page+' do PDF'} style={{width:zoom*100+'%',height:'auto'}}/></div>;
}

function ExpandedViewer({document,preview,pdf,pdfError,error,onRetry,onClose,onDownload,onApprove,approving,approvalError}){
 const dialog=useRef(null);
 const [page,setPage]=useState(1),[zoom,setZoom]=useState(1),[renderError,setRenderError]=useState(false);
 useEffect(()=>{
  const el=dialog.current;
  if(!el)return;
  el.showModal();
  return()=>{if(el.open)el.close()};
 },[]);
 useEffect(()=>{setRenderError(false);setPage(1);setZoom(1)},[preview]);
 const mime=preview?.mime||document.mime||'';
 return <dialog ref={dialog} className="canog-doc-expanded" aria-label={'Visualização de '+document.filename} onCancel={e=>{e.preventDefault();onClose()}} onClick={e=>{if(e.target===e.currentTarget)onClose()}}>
  <header className="canog-doc-expanded-head">
   <div className="canog-doc-expanded-name"><strong>{document.filename}</strong>{document.status&&<small className={'canog-doc-status '+document.status}>{statusLabel(document.status)}</small>}</div>
   <button type="button" className="secondary canog-doc-icon" onClick={onClose} aria-label="Fechar visualização" title="Fechar"><X size={20}/></button>
  </header>
  <div className="canog-doc-expanded-controls">
   {mime==='application/pdf'&&pdf&&<div className="canog-doc-pagination"><button type="button" className="secondary canog-doc-icon" disabled={page<=1} onClick={()=>setPage(p=>p-1)} aria-label="Página anterior"><ChevronLeft size={18}/></button><span>{page} / {pdf.numPages}</span><button type="button" className="secondary canog-doc-icon" disabled={page>=pdf.numPages} onClick={()=>setPage(p=>p+1)} aria-label="Próxima página"><ChevronRight size={18}/></button></div>}
   {preview&&(mime==='application/pdf'||mime.startsWith('image/'))&&<div className="canog-doc-pagination"><button type="button" className="secondary canog-doc-icon" disabled={zoom<=1} onClick={()=>setZoom(z=>Math.max(1,z-.5))} aria-label="Diminuir zoom"><Minus size={18}/></button><span>{Math.round(zoom*100)}%</span><button type="button" className="secondary canog-doc-icon" disabled={zoom>=3} onClick={()=>setZoom(z=>Math.min(3,z+.5))} aria-label="Aumentar zoom"><Plus size={18}/></button></div>}
   {preview&&<a className="secondary canog-doc-icon" href={preview.url} target="_blank" rel="noopener noreferrer" aria-label="Abrir em nova aba" title="Abrir em nova aba"><ExternalLink size={17}/></a>}
   <button type="button" className="secondary canog-doc-action" onClick={onDownload}><Download size={15}/> Baixar</button>
   {onApprove&&document.status&&document.status!=='approved'&&<button type="button" className="primary canog-doc-action" disabled={approving} onClick={onApprove}><Check size={15}/> {approving?'Aprovando…':'Aprovar'}</button>}
  </div>
  {approvalError&&<p className="canog-doc-alert" role="alert">{approvalError}</p>}
  <div className="canog-doc-expanded-body">
   {!preview?<div className="canog-doc-placeholder"><FileText size={30}/><strong>{error?'Prévia indisponível':'Carregando documento…'}</strong>{error&&<><span>{error}</span><button type="button" className="secondary canog-doc-action" onClick={onRetry}><RefreshCw size={15}/> Tentar novamente</button></>}</div>:renderError||pdfError?<div className="canog-doc-placeholder"><FileText size={30}/><strong>Não foi possível exibir a prévia.</strong><span>Abra o arquivo em outra aba ou use a opção de baixar.</span></div>:mime.startsWith('image/')?<div className="canog-doc-zoom-image"><img alt={document.filename} src={preview.url} style={{width:zoom*100+'%'}} onError={()=>setRenderError(true)}/></div>:mime.startsWith('video/')?<video src={preview.url} controls playsInline preload="metadata" onError={()=>setRenderError(true)}/>:mime==='application/pdf'&&pdf?<PdfPage pdf={pdf} page={page} zoom={zoom} onError={()=>setRenderError(true)}/>:<div className="canog-doc-placeholder"><FileText size={30}/> Carregando PDF…</div>}
  </div>
 </dialog>;
}

export default function DocumentWorkspace({documents=[],categories,optionalKinds=[],req,pathFor,download,onApprove,revision=0,loading=false}){
 const [selected,setSelected]=useState(''),[preview,setPreview]=useState(null),[error,setError]=useState(''),[retry,setRetry]=useState(0),[pdf,setPdf]=useState(null),[pdfError,setPdfError]=useState(false),[approving,setApproving]=useState(false),[approvalError,setApprovalError]=useState('');
 const doc=documents.find(d=>d.id===selected);
 const filePath=doc?pathFor(doc):'';
 const labels=Object.fromEntries(categories);
 useEffect(()=>{
  let live=true,url='';
  setPreview(null);setError('');setPdf(null);setPdfError(false);
  if(!doc)return;
  async function load(){
   try{
    const blob=await req(filePath);
    if(!live)return;
    if(!(blob instanceof Blob))throw Error('Não foi possível abrir o arquivo.');
    const mime=(doc.mime||blob.type||'').split(';')[0].trim().toLowerCase();
    if(!safeTypes.has(mime))throw Error('Este tipo de arquivo não possui prévia. Use a opção de baixar.');
    const fileBlob=blob.type===mime?blob:new Blob([blob],{type:mime});
    url=URL.createObjectURL(fileBlob);
    setPreview({id:doc.id,revision,url,mime,blob:fileBlob});
   }catch(e){if(live)setError(e.message||'Não foi possível abrir o documento.')}
  }
  load();
  return()=>{live=false;if(url)URL.revokeObjectURL(url)};
 },[filePath,revision,retry]);
 const currentPreview=preview?.id===doc?.id&&preview?.revision===revision?preview:null;
 useEffect(()=>{
  if(!currentPreview||currentPreview.mime!=='application/pdf')return;
  let live=true,task=null;
  setPdf(null);setPdfError(false);
  async function loadPdf(){
   try{
    const [{getDocument,GlobalWorkerOptions},buffer]=await Promise.all([import('pdfjs-dist/legacy/build/pdf.mjs'),currentPreview.blob.arrayBuffer()]);
    if(!live)return;
    GlobalWorkerOptions.workerSrc=pdfWorker;
    task=getDocument({data:new Uint8Array(buffer),isEvalSupported:false,useSystemFonts:true});
    const result=await task.promise;
    if(live)setPdf(result);
   }catch{if(live)setPdfError(true)}
  }
  loadPdf();
  return()=>{live=false;if(task)task.destroy().catch(()=>{})};
 },[currentPreview]);
 const groups=categories.map(([kind,label])=>({kind,label,files:documents.filter(d=>d.kind===kind)}));
 const other=documents.filter(d=>!Object.prototype.hasOwnProperty.call(labels,d.kind));
 if(other.length)groups.push({kind:'other',label:'Outros arquivos',files:other});
 function open(d){setApprovalError('');setSelected(d.id)}
 async function approve(){
  if(!doc||!onApprove||approving)return;
  setApproving(true);setApprovalError('');
  try{await onApprove(doc)}catch(e){setApprovalError(e.message||'Não foi possível aprovar o documento.')}finally{setApproving(false)}
 }
 return <section className="canog-doc-list" aria-label="Arquivos">
  <h3>Arquivos</h3>
  {loading&&documents.length===0?<p className="canog-doc-list-empty">Carregando documentos…</p>:groups.map(group=>group.files.length?group.files.map(d=><div className="canog-doc-row" key={d.id}>
    <div className="canog-doc-info"><strong>{group.label}</strong>{group.files.length>1&&<small>{d.filename}</small>}</div>
    <span className={'canog-doc-status '+(d.status||'')}>{d.status?statusLabel(d.status):'Enviado'}</span>
    <div className="canog-doc-actions">
      <button type="button" className="secondary canog-doc-action" onClick={()=>open(d)} aria-label={'Visualizar '+group.label+' — '+d.filename}><Eye size={15}/> Visualizar</button>
      <button type="button" className="secondary canog-doc-action" onClick={()=>download(pathFor(d),d.filename)} aria-label={'Baixar '+group.label+' — '+d.filename}><Download size={15}/> Baixar</button>
    </div>
   </div>):<div className="canog-doc-row canog-doc-row-empty" key={'missing-'+group.kind}><div className="canog-doc-info"><strong>{group.label}</strong></div><span className="canog-doc-status">{optionalKinds.includes(group.kind)?'Opcional — não enviado':'Não enviado'}</span><span className="canog-doc-actions" aria-hidden="true"/></div>)}
   {doc&&<ExpandedViewer key={doc.id} document={doc} preview={currentPreview} pdf={pdf} pdfError={pdfError} error={error} onRetry={()=>setRetry(n=>n+1)} onClose={()=>setSelected('')} onDownload={()=>download(filePath,doc.filename)} onApprove={onApprove&&!optionalKinds.includes(doc.kind)?approve:null} approving={approving} approvalError={approvalError}/>}
 </section>;
}
