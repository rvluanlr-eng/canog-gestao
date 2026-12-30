import React,{useEffect,useId,useLayoutEffect,useRef,useState} from 'react';
import{createPortal}from'react-dom';
import './ContractDocumentButton.css';

const sections=[['missing','Não enviados'],['pending','Aguardando aprovação'],['rejected','Rejeitados']];

export default function ContractDocumentButton({issues,categories,onOpen}){
 const labels=Object.fromEntries(categories);
 const current=Array.isArray(issues)?issues.filter(i=>i&&Object.prototype.hasOwnProperty.call(labels,i.kind)&&sections.some(([key])=>key===i.status)):[];
 const ordered=categories.flatMap(([kind,label])=>current.filter(i=>i.kind===kind).map(i=>({...i,label})));
 const count=ordered.length;
 const [hovered,setHovered]=useState(false),[focused,setFocused]=useState(false),[pinned,setPinned]=useState(false);
 const wrapper=useRef(null),badge=useRef(null),tip=useRef(null);
 const tooltipId=useId();
 const visible=count>0&&(hovered||focused||pinned);
 const close=()=>{setHovered(false);setFocused(false);setPinned(false)};
 useEffect(()=>{if(!count)close()},[count]);
 useLayoutEffect(()=>{
  if(!visible)return;
  function place(){
   const anchor=badge.current||wrapper.current,el=tip.current;
   if(!anchor||!el)return;
   const r=anchor.getBoundingClientRect(),vw=document.documentElement.clientWidth,vh=window.innerHeight,margin=10,gap=8;
   const width=el.offsetWidth,height=el.offsetHeight;
   const above=r.top-gap-height;
   const below=r.bottom+gap;
   const y=below+height<=vh-margin?below:above>=margin?above:Math.max(margin,Math.min(below,vh-height-margin));
   const x=Math.max(margin,Math.min(r.right-width,vw-width-margin));
   el.style.left=x+'px';el.style.top=y+'px';el.style.visibility='visible';
   const offscreen=r.bottom<0||r.top>vh;
   if(offscreen)el.style.visibility='hidden';
  }
  place();
  window.addEventListener('resize',place);
  window.addEventListener('scroll',place,true);
  const observer=typeof ResizeObserver==='undefined'?null:new ResizeObserver(place);
  if(observer&&tip.current)observer.observe(tip.current);
  return()=>{window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);observer?.disconnect()};
 },[visible,count]);
 useEffect(()=>{
  if(!visible)return;
  const outside=e=>{if(!wrapper.current?.contains(e.target)&&!tip.current?.contains(e.target))close()};
  const escape=e=>{if(e.key==='Escape')close()};
  document.addEventListener('pointerdown',outside);
  document.addEventListener('keydown',escape);
  return()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)};
 },[visible]);
 return <div className={'canog-contract-doc-button'+(count?' has-issues':'')} ref={wrapper}
  onPointerEnter={e=>{if(e.pointerType==='mouse'||e.pointerType==='pen')setHovered(true)}}
  onPointerLeave={()=>setHovered(false)}
  onFocus={e=>{if(e.target.matches(':focus-visible'))setFocused(true)}}
  onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setFocused(false)}}>
  <button type="button" className="secondary canog-contract-doc-main" onClick={()=>{close();onOpen()}} aria-describedby={visible?tooltipId:undefined}>Documentos</button>
  {count>0&&<button ref={badge} type="button" className="canog-contract-doc-indicator" aria-label={count+' pendência'+(count===1?'':'s')+' de documentação. Mostrar detalhes.'} aria-expanded={visible} aria-controls={visible?tooltipId:undefined} onClick={()=>{if(pinned)close();else setPinned(true)}}><b aria-hidden="true">!</b></button>}
  {visible&&createPortal(<div id={tooltipId} ref={tip} className={'canog-contract-doc-tooltip'+(pinned?' pinned':'')} role="tooltip">
   <strong className="canog-contract-doc-tooltip-title">Pendências de documentação</strong>
   {sections.map(([key,title])=>{const items=ordered.filter(i=>i.status===key);return items.length>0&&<div className="canog-contract-doc-tooltip-group" key={key}><strong>{title}</strong><ul>{items.map(i=><li key={i.kind}>{i.label}</li>)}</ul></div>})}
  </div>,document.body)}
 </div>;
}
