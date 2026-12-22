import React,{useState} from 'react';
import {Mail,LockKeyhole,Eye,EyeOff,ArrowRight,RefreshCw,ShieldCheck,UserRound} from 'lucide-react';
import './LoginScreen.css';

export default function LoginScreen({login,setLogin,onSubmit,error,onPortal,loading=false,onRetry,onLogout}){
 const [showPassword,setShowPassword]=useState(false);
 const [pending,setPending]=useState(false);
 async function submit(event){
  event.preventDefault();
  if(pending)return;
  setPending(true);
  try{await onSubmit(event)}finally{setPending(false)}
 }
 return <main className="canog-login staff-login">
  <section className="canog-login-main">
   <header className="canog-login-brand">
    <img src="/canog-logo.png" alt="CANOG"/>
    <span>GESTÃO</span>
   </header>
   <div className="canog-login-content">
    {loading?<div className="canog-login-form">
      <h1>Preparando seu acesso</h1>
      <p className="canog-login-intro" role="status">{error||'Aguarde enquanto carregamos o sistema.'}</p>
      <button className="canog-login-submit" type="button" onClick={onRetry}>Tentar novamente <RefreshCw size={17}/></button>
      <button className="canog-login-portal" type="button" onClick={onLogout}>Voltar ao login</button>
    </div>:<form className="canog-login-form" onSubmit={submit}>
      <h1>Acesse sua conta</h1>
      <p className="canog-login-intro">Informe suas credenciais para entrar no sistema.</p>
      <label className="canog-login-label" htmlFor="canog-email">E-mail</label>
      <div className="canog-login-input"><Mail size={19} aria-hidden="true"/><input id="canog-email" type="email" placeholder="Digite seu e-mail" autoComplete="username" required value={login.email} onChange={e=>setLogin({...login,email:e.target.value})}/></div>
      <label className="canog-login-label" htmlFor="canog-password">Senha</label>
      <div className="canog-login-input"><LockKeyhole size={19} aria-hidden="true"/><input id="canog-password" type={showPassword?'text':'password'} placeholder="Digite sua senha" autoComplete="current-password" required value={login.password} onChange={e=>setLogin({...login,password:e.target.value})}/><button type="button" className="canog-login-password" aria-label={showPassword?'Ocultar senha':'Mostrar senha'} aria-pressed={showPassword} onClick={()=>setShowPassword(v=>!v)}>{showPassword?<EyeOff size={19}/>:<Eye size={19}/>}</button></div>
      {error&&<p className="canog-login-error" role="alert">{error}</p>}
      <button className="canog-login-submit" type="submit" disabled={pending}>{pending?'Entrando…':'Entrar no sistema'}{pending?<RefreshCw className="canog-login-spin" size={19}/>:<ArrowRight size={20}/>}</button>
      <div className="canog-login-divider"></div>
      <button className="canog-login-portal" type="button" onClick={onPortal}><UserRound size={18}/> Acessar portal do cliente <ArrowRight size={16} className="canog-login-portal-arrow"/></button>
    </form>}
   </div>
   <footer className="canog-login-footer"><ShieldCheck size={16} aria-hidden="true"/> CANOG Gestão · Acesso ao sistema</footer>
  </section>
  <div className="canog-login-visual" aria-hidden="true">
   <div className="canog-login-photo"></div>
   <div className="canog-login-frame"><i></i><i></i><i></i><i></i></div>
   <div className="canog-login-visual-title"><span></span><strong>Aparelhos, contratos<br/>e financeiro.</strong></div>
  </div>
 </main>;
}
