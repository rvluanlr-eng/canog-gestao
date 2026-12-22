import React,{useEffect,useRef,useState} from 'react';
import {ExternalLink,Download,Share2,X} from 'lucide-react';
import {normalizeProposal,createProposalImage} from './proposalFolder.js';
import './ProposalFolder.css';

export default function ProposalFolder({disabled,proposal}){
  const [snapshot,setSnapshot]=useState(null);
  const [asset,setAsset]=useState(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const dialog=useRef(null);

  function open(){
    setError('');setNotice('');setAsset(null);
    try{setSnapshot(normalizeProposal(proposal));}
    catch(e){setError(e.message);}
  }
  function close(){setSnapshot(null);setAsset(null);setNotice('');setError('');}
  useEffect(()=>{
    if(snapshot&&dialog.current&&!dialog.current.open)dialog.current.showModal();
  },[snapshot]);
  useEffect(()=>{
    if(!snapshot)return;
    let live=true,url=null;
    setAsset(null);setError('');setNotice('');
    createProposalImage(snapshot).then(file=>{
      if(!live)return;
      url=URL.createObjectURL(file);setAsset({file,url});
    }).catch(e=>{if(live)setError(e.message||'Não foi possível criar o folder.');});
    return()=>{live=false;if(url)URL.revokeObjectURL(url);};
  },[snapshot]);

  const ready=Boolean(asset);
  let canShare=false;
  try{canShare=ready&&typeof navigator.share==='function'&&typeof navigator.canShare==='function'&&navigator.canShare({files:[asset.file]});}catch{}
  function download(){
    if(!asset)return;
    const a=document.createElement('a');a.href=asset.url;a.download=asset.file.name;
    document.body.appendChild(a);a.click();a.remove();
    setNotice('Folder enviado para download. No WhatsApp, anexe a imagem PNG.');
  }
  async function share(){
    if(!asset||busy)return;
    if(!canShare){download();return;}
    setBusy(true);setError('');
    try{await navigator.share({files:[asset.file],title:'Proposta CANOG'});setNotice('Imagem compartilhada pelo dispositivo. Confirme se ela foi enviada na conversa desejada.');}
    catch(e){if(e.name!=='AbortError')setError('Não foi possível compartilhar diretamente. Baixe o folder e anexe no WhatsApp.');}
    finally{setBusy(false);}
  }
  function whatsapp(){
    window.open('https://wa.me/?text='+encodeURIComponent('Olá! Segue a proposta CANOG.'),'_blank','noopener,noreferrer');
  }
  return <>
    <button type="button" className="secondary" disabled={disabled} onClick={open}>Enviar proposta <ExternalLink size={14}/></button>
    {!snapshot&&error&&<span className="proposal-inline-error" role="alert">{error}</span>}
    {snapshot&&<dialog ref={dialog} className="canog-proposal-dialog" aria-labelledby="canog-proposal-title" onCancel={e=>{e.preventDefault();if(!busy)close()}}>
      <div className="proposal-dialog-header">
        <div><h2 id="canog-proposal-title">Folder da proposta</h2><p>Confira a imagem antes de enviar ao cliente.</p></div>
        <button className="secondary proposal-close" type="button" aria-label="Fechar proposta" disabled={busy} onClick={close}><X size={19}/></button>
      </div>
      <div className="proposal-dialog-content">
        <div className="proposal-preview">
          {asset?<img src={asset.url} alt="Folder CANOG com aparelho, entrada, parcelas e validade de 24 horas"/>:error?<p>Prévia indisponível.</p>:<p role="status">Gerando o folder…</p>}
        </div>
        <div className="proposal-controls">
          {canShare?<><button type="button" className="primary" disabled={!ready||busy} onClick={share}><Share2 size={16}/> Compartilhar folder</button><p className="proposal-help">Escolha o WhatsApp no menu de compartilhamento do dispositivo.</p></>:<p className="proposal-help">Para enviar pelo WhatsApp Web, baixe a imagem e anexe o arquivo na conversa.</p>}
          <button type="button" className={canShare?'secondary':'primary'} disabled={!ready||busy} onClick={download}><Download size={16}/> Baixar folder (PNG)</button>
          <button type="button" className="secondary" disabled={!ready||busy} onClick={whatsapp}><ExternalLink size={16}/> Abrir WhatsApp</button>
          {error&&<p className="error" role="alert">{error}</p>}
          {notice&&<p className="proposal-help" role="status">{notice}</p>}
          <p className="proposal-help">A imagem contém apenas os dados comerciais da proposta. Nenhum custo ou indicador interno é compartilhado.</p>
        </div>
      </div>
    </dialog>}
  </>;
}
